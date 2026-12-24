"""Send one VDA 5050 message to the robot by hand: what a fleet control does, one message at a time.

    python -m fleet.send order T-001 N6 N2 N1:pick N2 N3 N4 N5:drop N6     an order along these nodes
    python -m fleet.send cancel                                             the instant action cancelOrder
    add --show to print the message as a short table instead of sending it, --json to print all of it
"""
import argparse
import json
from pathlib import Path

import paho.mqtt.client as mqtt

from . import vda5050 as vda

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
COUNTS = Path(__file__).resolve().parents[1] / "data" / "fleet_header_ids.json"      # headerId goes on from run to run


def header(serial, name, keep=True):
    counts = json.loads(COUNTS.read_text()) if COUNTS.exists() else {}
    headers = vda.Headers(serial)
    headers.count[name] = counts.get(name, -1)
    head = headers.next(name)
    if keep:
        COUNTS.parent.mkdir(exist_ok=True)
        COUNTS.write_text(json.dumps(dict(counts, **{name: head["headerId"]})))
    return head


def main():
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=("order", "cancel"))
    p.add_argument("args", nargs="*", help="order: an orderId, then the nodes, e.g. T-001 N6 N2 N1:pick")
    p.add_argument("--robot", default="MR-01")
    p.add_argument("--show", action="store_true", help="print the message as a short table, do not send it")
    p.add_argument("--json", action="store_true", help="print the whole message, do not send it")
    args = p.parse_args()
    sent = not (args.show or args.json)
    if args.what == "order":
        if len(args.args) < 2:
            p.error("order needs an orderId and at least one node")
        name, message = "order", vda.order_message(header(args.robot, "order", sent), args.args[0], args.args[1:])
    else:
        head = header(args.robot, "instantActions", sent)
        name, message = "instantActions", vda.cancel_message(head, f"cancel-{head['headerId']}", *args.args[:1])
    topic = vda.topic(args.robot, name)
    if args.json:
        print(topic)
        print(json.dumps(message, indent=2))
        return
    if args.show:
        print(topic)
        print("  " + "   ".join(f"{key} {json.dumps(message[key])}" for key in ("headerId", "version", "manufacturer", "serialNumber")))
        if name == "order":
            print(f"  orderId {json.dumps(message['orderId'])}   orderUpdateId {message['orderUpdateId']}")
            print("  sequenceId")
            for item in sorted(message["nodes"] + message["edges"], key=lambda i: i["sequenceId"]):
                kind, ident = ("node", item["nodeId"]) if "nodeId" in item else ("  edge", item["edgeId"])
                actions = "   actions: " + ", ".join(f"{a['actionType']} ({a['blockingType']})" for a in item["actions"]) if item["actions"] else ""
                print(f"  {item['sequenceId']:>4}  {kind} {ident:<8} released {str(item['released']).lower()}{actions}")
        else:
            for a in message["actions"]:
                print(f"  action {a['actionType']}   actionId {json.dumps(a['actionId'])}   blockingType {a['blockingType']}")
        return
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        return
    client.loop_start()
    client.publish(topic, json.dumps(message), qos=0).wait_for_publish(3)
    client.loop_stop()
    client.disconnect()
    print(f"sent to {topic}   headerId {message['headerId']}")


if __name__ == "__main__":
    main()
