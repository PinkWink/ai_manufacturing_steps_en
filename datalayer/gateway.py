"""Gateway: subscribe to the plant's OPC UA server and pass everything on over MQTT.

    python -m datalayer.gateway

Topics
    plant/<area>/<equipment>/<group>/<tag>     one value       {"time": ..., "value": ...}
    plant/<area>/<equipment>/events/<kind>     one event       {"time": ..., <fields>}
    plant/gateway/status                       online / offline (retained, offline is the last will)

    values of Status and Process     QoS 0               the next value comes within a second
    values of Setpoints and Alarms   QoS 1, retained     a state: a new subscriber needs the current one
    events                           QoS 1               must not be lost; never retained

The gateway only passes data on. Orders to the plant (write, call) stay in OPC UA.
"""
import asyncio
import json
import logging
import sys

import paho.mqtt.client as mqtt
from asyncua import Client, ua

from . import tags

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
LIVE_GROUPS = ("Status", "Process")              # change all the time
STATE_GROUPS = ("Setpoints", "Alarms")           # change rarely: sent retained
STATUS_TOPIC = "plant/gateway/status"
# OPC UA event type -> (kind in the MQTT topic, field that names the equipment)
EVENT_KINDS = dict(ShotFinished=("shot", "MachineId"), PartInspected=("inspection", "StationId"),
                   PanelPainted=("paint_panel", "BoothId"), PlantAlarm=("alarm", "Equipment"))
ALARM_FIELDS = dict(Alarm="alarm", State="state", Value="value", Limit="limit")


class Gateway:
    def __init__(self):
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="plant-gateway")
        self.sent = dict(live=0, events=0)

    # ---- called by asyncua ----------------------------------------------------------
    def datachange_notification(self, node, value, data):
        equipment, group, tag = node.nodeid.Identifier.split(".")
        stamp = data.monitored_item.Value.SourceTimestamp
        state = group in STATE_GROUPS
        self.mqtt.publish(f"plant/{tags.AREA[equipment]}/{equipment}/{group}/{tag}",
                          json.dumps(dict(time=stamp.isoformat(), value=value)), qos=1 if state else 0, retain=state)
        self.sent["live"] += 1

    def event_notification(self, event):
        name = self.event_names[event.EventType]
        kind, id_field = EVENT_KINDS[name]
        equipment = getattr(event, id_field)
        row = dict(time=event.Time.isoformat())
        if name == "PlantAlarm":
            row.update({key: getattr(event, field) for field, key in ALARM_FIELDS.items()})
            row.update(severity=event.Severity, message=event.Message.Text)
        else:
            row.update({key: getattr(event, field) for field, (key, _) in tags.EVENT_TYPES[name].items()})
        self.mqtt.publish(f"plant/{tags.AREA[equipment]}/{equipment}/events/{kind}", json.dumps(row), qos=1)
        self.sent["events"] += 1

    # ---- main -----------------------------------------------------------------------
    async def run(self):
        self.mqtt.will_set(STATUS_TOPIC, "offline", qos=1, retain=True)    # the broker says it if the gateway dies
        self.mqtt.connect(MQTT_HOST, MQTT_PORT)
        self.mqtt.loop_start()
        async with Client(tags.ENDPOINT) as client:
            self.ns = await client.get_namespace_index(tags.NAMESPACE)
            plant = await client.nodes.objects.get_child(f"{self.ns}:AppliancePlant")
            live = [n for n in await self._find_variables(plant)
                    if n.nodeid.Identifier.split(".")[1] in LIVE_GROUPS + STATE_GROUPS]
            types = {}
            for name in EVENT_KINDS:                                       # a server of an earlier step has no PlantAlarm
                try:
                    types[name] = await client.nodes.base_event_type.get_child(f"{self.ns}:{name}")
                except ua.UaError:
                    pass
            self.event_names = {node.nodeid: name for name, node in types.items()}
            subscription = await client.create_subscription(200, self)
            await subscription.subscribe_data_change(live, queuesize=1000)
            await subscription.subscribe_events(plant.nodeid, [n.nodeid for n in types.values()], queuesize=10000)
            self.mqtt.publish(STATUS_TOPIC, "online", qos=1, retain=True)
            print(f"gateway: {len(live)} tags and {len(types)} event types  "
                  f"{tags.ENDPOINT} -> mqtt://{MQTT_HOST}:{MQTT_PORT}", flush=True)
            while True:
                await asyncio.sleep(30)
                await client.check_connection()
                if not sys.stdout.isatty():                                # a line for the log file; a terminal stays quiet
                    print(f"gateway: {self.sent['live']} live values, {self.sent['events']} events sent", flush=True)

    async def _find_variables(self, node):
        """Walk the address space below node and collect every tag (a variable with a dotted NodeId)."""
        found = []
        for child in await node.get_children():
            if child.nodeid.NamespaceIndex != self.ns:
                continue
            if await child.read_node_class() == ua.NodeClass.Variable:
                if "." in str(child.nodeid.Identifier):
                    found.append(child)
            else:
                found += await self._find_variables(child)
        return found


if __name__ == "__main__":
    logging.getLogger("asyncua").setLevel(logging.ERROR)
    try:
        asyncio.run(Gateway().run())
    except KeyboardInterrupt:
        pass
