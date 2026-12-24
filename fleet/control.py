"""Episode 20 - a small fleet control program.

It reads two station signals from the OPC UA server of the plant, and talks VDA 5050 with the robot over MQTT:

    ST-PICK.Handshake.ToteReady, ST-DROP.Handshake.PalletFree   --OPC UA-->   fleet control
    fleet control   --order, instantActions-->   robot   --state, connection-->   fleet control

    ./scripts/plant fleet            Ctrl+C stops

The decisions are in dispatch.py; this file is the plumbing.
"""
import json
import logging
import time

import paho.mqtt.client as mqtt
from asyncua.sync import Client

from datalayer import tags
from . import vda5050 as vda
from .dispatch import Dispatcher
from .stations import DROP_ID, PICK_ID

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
ROBOT = "MR-01"


def log(text):
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


class Signals:
    """The handler of the OPC UA subscription: it keeps the last value of each signal."""

    def __init__(self):
        self.value = {}

    def datachange_notification(self, node, value, data):
        name = node.nodeid.Identifier
        if self.value.get(name) != value:
            self.value[name] = value
            log(f"{name.replace('.Handshake.', ' ')} {str(value).lower()}")


def main():
    logging.getLogger("asyncua").setLevel(logging.CRITICAL)          # we report a lost server ourselves
    # ---- OPC UA: the stations -----------------------------------------------------------
    opc = Client(tags.ENDPOINT)
    try:
        opc.connect()
    except OSError:
        print(f"no OPC UA server at {tags.ENDPOINT} - start the plant first: ./scripts/plant step 20")
        opc.tloop.stop()
        return
    print(f"fleet control: stations at {tags.ENDPOINT}, robot {ROBOT} at mqtt://{MQTT_HOST}:{MQTT_PORT}   Ctrl+C stops", flush=True)
    ns = opc.get_namespace_index(tags.NAMESPACE)
    tote, pallet = f"{PICK_ID}.Handshake.ToteReady", f"{DROP_ID}.Handshake.PalletFree"
    signals = Signals()
    opc.create_subscription(200, signals).subscribe_data_change([opc.get_node(f"ns={ns};s={name}") for name in (tote, pallet)])
    # ---- MQTT: the robot ----------------------------------------------------------------
    seen = dict(connection=None, state=None)

    def on_message(client, userdata, m):
        name = m.topic.rsplit("/", 1)[-1]
        data = json.loads(m.payload) if m.payload else {}
        if name == "connection" and data.get("connectionState") != seen["connection"]:
            seen["connection"] = data.get("connectionState")
            log(f"{ROBOT} is {seen['connection']}")
        elif name == "state":
            seen["state"] = data

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fleet-control")
    client.on_connect = lambda c, *_: c.subscribe([(vda.topic(ROBOT, "connection"), 1), (vda.topic(ROBOT, "state"), 0)])
    client.on_message = on_message
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        opc.disconnect()
        return
    client.loop_start()
    for _ in range(20):                               # the retained connection message arrives at once, if there is one
        if seen["connection"]:
            break
        time.sleep(0.1)
    headers, dispatcher = vda.Headers(ROBOT), Dispatcher(ROBOT, log=log)
    plant_alive, checked = True, time.monotonic()
    try:
        while True:
            if plant_alive and time.monotonic() - checked > 1.0:          # is the OPC UA server still there?
                checked = time.monotonic()
                try:
                    opc.get_node(f"ns={ns};s={tote}").read_value()
                except Exception:
                    plant_alive = False
                    signals.value.clear()
                    log("the OPC UA server of the plant is gone: no station signals, so no new orders")
            commands = dispatcher.decide(seen["connection"], seen["state"], signals.value.get(tote, False),
                                         signals.value.get(pallet, False), time.monotonic())
            for kind, order_id, *stops in commands:
                if kind == "order":
                    message = vda.order_message(headers.next("order"), order_id, stops[0])
                    client.publish(vda.topic(ROBOT, "order"), json.dumps(message), qos=0)
                else:
                    head = headers.next("instantActions")
                    message = vda.cancel_message(head, f"cancel-{head['headerId']}", order_id)
                    client.publish(vda.topic(ROBOT, "instantActions"), json.dumps(message), qos=0)
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    client.loop_stop()
    client.disconnect()
    try:
        opc.disconnect()
    except Exception:
        opc.tloop.stop()                              # the server is gone already


if __name__ == "__main__":
    main()
