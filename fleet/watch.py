"""Watch the VDA 5050 topics of the broker.

    python -m fleet.watch                 one short line for each message
    python -m fleet.watch --json state    the next message of that topic in full, then stop
"""
import argparse
import json
import time

import paho.mqtt.client as mqtt

from . import vda5050 as vda

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883


def short(name, data):
    if name == "connection":
        return data["connectionState"]
    if name == "state":
        p = data.get("mobileRobotPosition", {})
        return (f"lastNodeId {data['lastNodeId']:<3} driving {str(data['driving']).lower():<5}  loads {len(data.get('loads', []))}"
                f"  x {p.get('x', 0):6.2f} y {p.get('y', 0):5.2f}  {data['powerSupply']['stateOfCharge']} %"
                + (f"  order {data['orderId']}" if data["orderId"] else ""))


def field(key, value, width=96):
    """One field as text. A long object is broken into two lines."""
    line = f"  {key:<22}{json.dumps(value)}"
    if len(line) <= width or not isinstance(value, dict):
        return line
    items = [f"{json.dumps(k)}: {json.dumps(v)}" for k, v in value.items()]
    half = (len(items) + 1) // 2
    return f"  {key:<22}{{" + ", ".join(items[:half]) + ",\n" + " " * 25 + ", ".join(items[half:]) + "}"
    if name == "order":
        return f"orderId {data['orderId']}  update {data['orderUpdateId']}  nodes {[n['nodeId'] for n in data['nodes']]}"
    if name == "instantActions":
        return "  ".join(a["actionType"] for a in data["actions"])
    return f"{len(json.dumps(data))} bytes"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--json", metavar="TOPIC", help="print the next message of this topic in full, e.g. state")
    args = p.parse_args()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    done = []

    def on_message(client, userdata, message):
        *_, serial, name = message.topic.split("/")
        data = json.loads(message.payload)
        if args.json:
            if name == args.json and not done:
                print(message.topic + ("   [retained]" if message.retain else ""))
                for key, value in data.items():                           # one line for each field
                    print(field(key, value))
                done.append(True)
            return
        mark = "  [retained]" if message.retain else ""
        print(f"{time.strftime('%H:%M:%S')}  {serial}/{name:<10} #{data.get('headerId', '?'):<3} {short(name, data)}{mark}", flush=True)

    client.on_connect = lambda c, *_: c.subscribe(f"{vda.INTERFACE}/{vda.MAJOR}/#", qos=1)
    client.on_message = on_message
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        return
    if not args.json:
        print(f"watching {vda.INTERFACE}/{vda.MAJOR}/#   Ctrl+C stops", flush=True)
    try:
        while not done:
            client.loop(0.2)
    except KeyboardInterrupt:
        pass
    client.disconnect()


if __name__ == "__main__":
    main()
