"""Write every VDA 5050 message of the broker into a file, one JSON object per line.

    python -m fleet.logbook                  appends to data/fleet_log.jsonl;  Ctrl+C stops
    ./scripts/plant vda log &

Each line is the message, plus two fields: "received" (the clock of this computer, UTC) and "topic" (state, order, ...).
"""
import datetime as dt
import json
from pathlib import Path

import paho.mqtt.client as mqtt

from . import vda5050 as vda

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
LOG = Path(__file__).resolve().parents[1] / "data" / "fleet_log.jsonl"


def main():
    LOG.parent.mkdir(exist_ok=True)
    out = LOG.open("a")

    def on_message(client, userdata, m):
        try:
            data = json.loads(m.payload)
        except ValueError:
            return
        if isinstance(data, dict):
            received = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")
            out.write(json.dumps(dict(received=received, topic=m.topic.rsplit("/", 1)[-1], **data)) + "\n")
            out.flush()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = lambda c, *_: c.subscribe(f"{vda.INTERFACE}/{vda.MAJOR}/#", qos=1)
    client.on_message = on_message
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        return
    print(f"logbook: vda5050/v3/# -> {LOG.relative_to(LOG.parents[1])}", flush=True)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        pass
    out.close()


if __name__ == "__main__":
    main()
