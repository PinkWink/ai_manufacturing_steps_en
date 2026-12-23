"""A small MQTT client for the terminal: publish, subscribe, and a device with a last will.

    python -m datalayer.mqtt_tool sub "demo/#"                        print every message below demo/
    python -m datalayer.mqtt_tool pub demo/line/speed 5               publish one message
    python -m datalayer.mqtt_tool pub demo/line/speed 5 --retain      the broker keeps it for later subscribers
    python -m datalayer.mqtt_tool pub demo/line/speed 5 --qos 1       the broker confirms it
    python -m datalayer.mqtt_tool sub "demo/#" --id listener --qos 1  a subscriber the broker remembers
    python -m datalayer.mqtt_tool device press-1                      online now; the broker says "offline" if it dies
    python -m datalayer.mqtt_tool sub "plant/#" --raw                 JSON payloads as they are sent (default: one short line)
"""
import argparse
import json
import os
import shutil
import time

import paho.mqtt.client as mqtt

HOST, PORT = "127.0.0.1", 1883


def connect(client):
    try:
        client.connect(HOST, PORT, keepalive=client.keepalive_s)
    except OSError:
        print(f"no MQTT broker at {HOST}:{PORT} - start it first: ./scripts/plant up mqtt")
        raise SystemExit(1)


def new_client(client_id="", keep_session=False, keepalive_s=60):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=not keep_session)
    client.keepalive_s = keepalive_s
    return client


def short(topic, payload, retained):
    """One line for a JSON payload of the plant: the value or the fields, and the plant time. None if it is not JSON."""
    try:
        data = json.loads(payload)
        stamp = data.pop("time")[11:19]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if set(data) == {"value"}:
        v = data["value"]
        text, topic = (f"{v:.2f}" if isinstance(v, float) else str(v)), f"{topic:<54}"
    else:
        text = "  ".join(f"{k}={v}" for k, v in data.items() if k not in ("machine_id", "station_id", "booth_id") or "events" not in topic)
        topic += " "                                                       # an event: no column, more room for its fields
    line = f"{stamp}  {topic} {text}" + ("  [retained]" if retained else "")
    width = shutil.get_terminal_size((100, 24)).columns
    return line if len(line) <= width else line[:width - 1] + "…"


def sub(args):
    client = new_client(args.id, keep_session=bool(args.id))               # with a name the broker keeps the session

    def on_connect(client, userdata, flags, reason, properties):
        client.subscribe(args.topic, qos=args.qos)
        again = "   (the broker remembered this client)" if flags.session_present else ""
        print(f"subscribed to {args.topic}  qos {args.qos}{again}   Ctrl+C stops", flush=True)

    def on_message(client, userdata, message):
        line = None if args.raw else short(message.topic, message.payload, message.retain)
        if line:
            print(line, flush=True)
            return
        mark = "  [retained]" if message.retain else ""
        print(f"{time.strftime('%H:%M:%S')}  {message.topic:<28} {message.payload.decode(errors='replace')}   qos {message.qos}{mark}", flush=True)

    client.on_connect, client.on_message = on_connect, on_message
    connect(client)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        client.disconnect()


def pub(args):
    client = new_client()
    connect(client)
    client.loop_start()
    info = client.publish(args.topic, args.message, qos=args.qos, retain=args.retain)
    info.wait_for_publish(5)                                               # qos 1: wait for the broker's confirmation
    how = "confirmed by the broker" if args.qos else "sent, not confirmed"
    print(f"published {args.topic} = {args.message!r}   qos {args.qos}: {how}" + ("   retained" if args.retain else ""))
    client.loop_stop()
    client.disconnect()


def device(args):
    topic = f"demo/{args.name}/status"
    client = new_client(args.name, keepalive_s=5)
    client.will_set(topic, "offline", qos=1, retain=True)                  # the broker publishes this if the device vanishes
    connect(client)
    client.loop_start()
    client.publish(topic, "online", qos=1, retain=True)
    print(f"{args.name} is online (process {os.getpid()}), last will: {topic} = offline   Ctrl+C says goodbye properly", flush=True)
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        client.publish(topic, "offline (switched off)", qos=1, retain=True).wait_for_publish(5)
        client.disconnect()                                               # a proper goodbye: the broker drops the will
        print("disconnected")


def main():
    p = argparse.ArgumentParser()
    commands = p.add_subparsers(dest="command", required=True)
    s = commands.add_parser("sub")
    s.add_argument("topic")
    s.add_argument("--qos", type=int, default=0, choices=(0, 1, 2))
    s.add_argument("--raw", action="store_true", help="print JSON payloads as they are, not as one short line")
    s.add_argument("--id", default="", help="a client name: the broker then keeps the subscription while the client is away")
    q = commands.add_parser("pub")
    q.add_argument("topic")
    q.add_argument("message")
    q.add_argument("--qos", type=int, default=0, choices=(0, 1, 2))
    q.add_argument("--retain", action="store_true")
    d = commands.add_parser("device")
    d.add_argument("name")
    args = p.parse_args()
    dict(sub=sub, pub=pub, device=device)[args.command](args)


if __name__ == "__main__":
    main()
