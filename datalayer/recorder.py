"""Recorder: subscribe to MQTT and store everything in TimescaleDB.

    python -m datalayer.recorder
"""
import json
import queue
import time

import paho.mqtt.client as mqtt
import psycopg

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
DATABASE = "postgresql://plant:plant@127.0.0.1:5432/plant"
SHOT = ("time", "machine_id", "shot_no", "mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa",
        "hold_time_s", "cooling_time_s", "cycle_time_s")
INSPECTION = ("time", "station_id", "inspect_no", "machine_id", "result", "defect_type")
PAINT = ("time", "booth_id", "panel_no", "booth_temp_c", "booth_humidity_pct", "viscosity_s", "film_thickness_um",
         "result", "defect_type")
ALARM = ("time", "equipment", "alarm", "state", "severity", "value", "alarm_limit", "message")
# event kind -> (table, columns, column that holds the equipment id)
EVENT_TABLES = dict(shot=("shots", SHOT, "machine_id"), inspection=("inspections", INSPECTION, "station_id"),
                    paint_panel=("paint_panels", PAINT, "booth_id"), alarm=("alarms", ALARM, "equipment"))
# a database made before episode 15 has no table for alarms yet
ALARMS_TABLE = """CREATE TABLE IF NOT EXISTS alarms (time timestamptz NOT NULL, equipment text NOT NULL, alarm text NOT NULL,
    state text NOT NULL, severity integer NOT NULL, value double precision, alarm_limit double precision, message text)"""


def insert_sql(table, columns):
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))})"


def main():
    inbox = queue.Queue()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="plant-recorder")
    client.on_connect = lambda c, *_: c.subscribe("plant/#", qos=1)
    client.on_message = lambda c, u, msg: inbox.put((msg.topic, msg.payload))
    client.connect(MQTT_HOST, MQTT_PORT)
    client.loop_start()
    stored, shown = dict(tag_values=0, events=0), time.time()
    with psycopg.connect(DATABASE, autocommit=False) as db:
        db.execute(ALARMS_TABLE)
        db.commit()
        print(f"recorder: mqtt://{MQTT_HOST}:{MQTT_PORT} plant/# -> {DATABASE.split('@')[1]}", flush=True)
        try:
            while True:
                rows = [inbox.get()]                               # wait for one message, then take what is there
                while not inbox.empty() and len(rows) < 2000:
                    rows.append(inbox.get_nowait())
                with db.cursor() as cur:
                    for topic, payload in rows:
                        levels = topic.split("/")
                        if len(levels) != 5 or (levels[3] == "events" and levels[4] not in EVENT_TABLES):
                            continue                                       # e.g. plant/gateway/status, or an event without a table
                        _, _, equipment, group, name = levels
                        data = json.loads(payload)
                        if group == "events":
                            table, columns, id_column = EVENT_TABLES[name]
                            data[id_column] = data.get(id_column) or equipment
                            if name == "alarm":
                                data["alarm_limit"] = data.pop("limit", None)      # limit is a reserved word in SQL
                            cur.execute(insert_sql(table, columns), [data[c] for c in columns])
                            stored["events"] += 1
                        else:
                            v = data["value"]
                            number = isinstance(v, (int, float)) and not isinstance(v, bool)
                            cur.execute(insert_sql("tag_values", ("time", "equipment", "tag", "value", "text_value")),
                                        (data["time"], equipment, f"{group}/{name}",
                                         float(v) if number else None, None if number else str(v)))
                            stored["tag_values"] += 1
                db.commit()
                if time.time() - shown > 30:
                    shown = time.time()
                    print(f"recorder: {stored['tag_values']} tag values, {stored['events']} events stored", flush=True)
        except KeyboardInterrupt:
            pass
    client.loop_stop()


if __name__ == "__main__":
    main()
