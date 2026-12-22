"""Gateway: subscribe to the plant's OPC UA server and pass everything on over MQTT.

    python -m datalayer.gateway

Topics
    plant/<area>/<equipment>/<group>/<tag>     live value      {"time": ..., "value": ...}
    plant/<area>/<equipment>/events/<kind>     one event       {"time": ..., <fields>}
Live values come from an OPC UA data change subscription. Things that happen (a finished shot,
an inspection result, a painted panel) come as OPC UA events, so all their fields arrive together.
"""
import asyncio
import json

import paho.mqtt.client as mqtt
from asyncua import Client, ua

from . import tags

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
LIVE_GROUPS = ("Status", "Process", "Setpoints")
# OPC UA event type -> (kind in the MQTT topic, field that names the equipment)
EVENT_KINDS = dict(ShotFinished=("shot", "MachineId"), PartInspected=("inspection", "StationId"),
                   PanelPainted=("paint_panel", "BoothId"))


class Gateway:
    def __init__(self):
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="plant-gateway")
        self.sent = dict(live=0, events=0)

    # ---- called by asyncua ----------------------------------------------------------
    def datachange_notification(self, node, value, data):
        equipment, group, tag = node.nodeid.Identifier.split(".")
        stamp = data.monitored_item.Value.SourceTimestamp
        self.mqtt.publish(f"plant/{tags.AREA[equipment]}/{equipment}/{group}/{tag}",
                          json.dumps(dict(time=stamp.isoformat(), value=value)), qos=1)
        self.sent["live"] += 1

    def event_notification(self, event):
        name = self.event_names[event.EventType]
        kind, id_field = EVENT_KINDS[name]
        equipment = getattr(event, id_field)
        row = dict(time=event.Time.isoformat())
        row.update({key: getattr(event, field) for field, (key, _) in tags.EVENT_TYPES[name].items()})
        self.mqtt.publish(f"plant/{tags.AREA[equipment]}/{equipment}/events/{kind}", json.dumps(row), qos=1)
        self.sent["events"] += 1

    # ---- main -----------------------------------------------------------------------
    async def run(self):
        self.mqtt.connect(MQTT_HOST, MQTT_PORT)
        self.mqtt.loop_start()
        async with Client(tags.ENDPOINT) as client:
            self.ns = await client.get_namespace_index(tags.NAMESPACE)
            plant = await client.nodes.objects.get_child_from_string(f"{self.ns}:AppliancePlant")
            live = [n for n in await self._find_variables(plant) if n.nodeid.Identifier.split(".")[1] in LIVE_GROUPS]
            types = {name: await client.nodes.base_event_type.get_child_from_string(f"{self.ns}:{name}")
                     for name in EVENT_KINDS}
            self.event_names = {node.nodeid: name for name, node in types.items()}
            subscription = await client.create_subscription(200, self)
            await subscription.subscribe_data_change_many(live, queuesize=1000)
            await subscription.subscribe_events(plant.nodeid, [n.nodeid for n in types.values()], queuesize=10000)
            print(f"gateway: {len(live)} tags and {len(types)} event types  "
                  f"{tags.ENDPOINT} -> mqtt://{MQTT_HOST}:{MQTT_PORT}", flush=True)
            while True:
                await asyncio.sleep(30)
                await client.check_connection()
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
    try:
        asyncio.run(Gateway().run())
    except KeyboardInterrupt:
        pass
