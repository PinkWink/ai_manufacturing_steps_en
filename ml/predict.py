"""Episode 31 - the model at work: for every finished shot, the risk that the part is bad.

    python -m ml.predict            ./scripts/plant predict

The predictor is one more client of the data layer. It needs nothing from the plant but MQTT:

    reads    plant/<area>/<machine>/events/shot              the six conditions of a shot
    writes   plant/<area>/<machine>/Prediction/DefectRisk    {"time", "value": risk 0..1, "shot_no", "alarm"}
    reads    plant/<area>/<station>/events/inspection        the verdict, one belt ride later: was the prediction right?

The model is the file that notebook 30 (or ./scripts/plant train) saved: data/defect_model.joblib
"""
import json
import os
import time
from datetime import datetime

import paho.mqtt.client as mqtt

from plant import layout

from . import examples

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
RISK_TOPIC = "plant/{area}/{machine}/Prediction/DefectRisk"


class Predictor:
    """Turns shots into predictions, and checks them against the inspection. No MQTT in here."""

    def __init__(self, model, features, threshold):
        self.model, self.features, self.threshold = model, features, threshold
        self.waiting = {}                        # machine -> predictions whose part is still on the belt
        self.score = dict(alarm_bad=0, alarm_good=0, quiet_bad=0, quiet_good=0)

    def on_shot(self, shot):
        """shot: the fields of the event ShotFinished. Returns the prediction."""
        import pandas as pd
        row = pd.DataFrame([[float(shot[name]) for name in self.features]], columns=self.features)
        risk = float(self.model.predict_proba(row)[0, 1])            # column 1: the class "bad"
        prediction = dict(time=shot["time"], machine_id=shot["machine_id"], shot_no=int(shot["shot_no"]),
                          risk=risk, alarm=risk >= self.threshold)
        self.waiting.setdefault(shot["machine_id"], []).append(prediction)
        return prediction

    def on_inspection(self, inspection):
        """inspection: the fields of the event PartInspected. Returns (prediction, bad, lead_s), or None if the
        part was made before the predictor started."""
        machine = inspection["machine_id"]
        seen = datetime.fromisoformat(inspection["time"])
        ride = layout.travel_time_s(machine)
        for prediction in list(self.waiting.get(machine, [])):
            late = (seen - datetime.fromisoformat(prediction["time"])).total_seconds() - ride
            if late > examples.MATCH_S:                              # its part has passed long ago: forget it
                self.waiting[machine].remove(prediction)
            elif abs(late) <= examples.MATCH_S:
                self.waiting[machine].remove(prediction)
                bad = inspection["result"] == "fail"
                self.score[("alarm_" if prediction["alarm"] else "quiet_") + ("bad" if bad else "good")] += 1
                return prediction, bad, ride
        return None

    def summary(self):
        s = self.score
        return (f"alarms: {s['alarm_bad'] + s['alarm_good']}  ({s['alarm_bad']} bad parts found, {s['alarm_good']} false alarms)\n"
                f"no alarm: {s['quiet_bad'] + s['quiet_good']}  ({s['quiet_bad']} bad parts missed)")


def clock(stamp):
    return datetime.fromisoformat(stamp).strftime("%H:%M:%S")


def main():
    if not os.path.exists(examples.MODEL_FILE):
        print(f"no model yet: {examples.MODEL_FILE} is missing. Run notebook 30, or ./scripts/plant train")
        return
    import joblib
    saved = joblib.load(examples.MODEL_FILE)                          # our own file: joblib runs what it loads
    predictor = Predictor(saved["model"], saved["features"], saved["threshold"])

    def on_message(client, userdata, message):
        _, area, equipment, _, kind = message.topic.split("/")
        event = json.loads(message.payload)
        if kind == "shot":
            event.setdefault("machine_id", equipment)
            p = predictor.on_shot(event)
            client.publish(RISK_TOPIC.format(area=area, machine=p["machine_id"]), qos=1, payload=json.dumps(
                dict(time=p["time"], value=round(p["risk"], 3), shot_no=p["shot_no"], alarm=p["alarm"])))
            print(f"{clock(p['time'])}  {p['machine_id']}  shot {p['shot_no']:>4}   risk {p['risk']:.2f}"
                  + ("   ALARM" if p["alarm"] else ""), flush=True)
        else:
            found = predictor.on_inspection(event)
            if found and (found[0]["alarm"] or found[1]):             # stay quiet about good parts without an alarm
                p, bad, lead_s = found
                verdict = "FAIL " + event["defect_type"] if bad else "PASS"
                said = f"alarm {lead_s:.0f} s earlier" if p["alarm"] else "NO alarm: missed"
                print(f"{clock(event['time'])}  {equipment}   {p['machine_id']} shot {p['shot_no']:>4}   {verdict:<16} <- {said}", flush=True)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="defect-predictor")
    client.on_connect = lambda c, *_: c.subscribe([("plant/+/+/events/shot", 1), ("plant/+/+/events/inspection", 1)])
    client.on_message = on_message
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        return
    print(f"predictor: {len(saved['model'].estimators_)} trees, alarm at risk >= {saved['threshold']}   "
          f"waiting for shots on mqtt://{MQTT_HOST}:{MQTT_PORT}   Ctrl+C stops", flush=True)
    client.loop_start()
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    client.loop_stop()
    print("\n" + predictor.summary())


if __name__ == "__main__":
    main()
