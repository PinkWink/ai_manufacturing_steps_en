"""Gateway: subscribe to the plant's OPC UA server and pass everything on over MQTT.

    python -m datalayer.gateway

Topics
    plant/<area>/<equipment>/<group>/<tag>     live value      {"time": ..., "value": ...}
    plant/<area>/<equipment>/events/<kind>     one event       {"time": ..., <fields>}
An event (a finished shot, an inspection result, a painted panel) is put together here: the
equipment updates a group of tags and then its counter, and the gateway reads the group when
the counter changes.
"""
import asyncio
import json

import paho.mqtt.client as mqtt
from asyncua import Client, ua

from plant import layout
from . import tags

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
LIVE_GROUPS = ("Status", "Process", "Setpoints")
# equipment -> (group, counter tag, event kind, {tag: field name in the event})
EVENTS = {
    **{m: ("LastShot", "ShotNo", "shot", {"ShotNo": "shot_no", **{t: k for t, (k, _) in tags.INJ_LAST_SHOT.items()}})
       for m in layout.MACHINE_IDS},
    tags.INSPECTION_ID: ("LastInspection", "InspectNo", "inspection",
                         dict(InspectNo="inspect_no", MachineId="machine_id", Result="result", DefectType="defect_type")),
    tags.PAINT_ID: ("LastPanel", "PanelNo", "paint_panel",
                    {"PanelNo": "panel_no", **{t: k for t, (k, _) in tags.PAINT_SETPOINTS.items()},
                     "Result": "result", "DefectType": "defect_type"}),
}


class Gateway:
    def __init__(self):
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="plant-gateway")
        self.pending = asyncio.Queue()
        self.sent = dict(live=0, events=0)

    # called by asyncua for every value change
    def datachange_notification(self, node, value, data):
        self.pending.put_nowait((node.nodeid.Identifier, value, data.monitored_item.Value.SourceTimestamp))

    async def run(self):
        self.mqtt.connect(MQTT_HOST, MQTT_PORT)
        self.mqtt.loop_start()
        async with Client(tags.ENDPOINT) as client:
            ns = await client.get_namespace_index(tags.NAMESPACE)
            self.client, self.ns = client, ns
            nodes = await self._find_variables(client.get_node(ua.NodeId(ua.ObjectIds.ObjectsFolder)))
            subscription = await client.create_subscription(200, self)
            await subscription.subscribe_data_change_many(nodes, queuesize=1000)
            print(f"gateway: {len(nodes)} tags  {tags.ENDPOINT} -> mqtt://{MQTT_HOST}:{MQTT_PORT}", flush=True)
            shown = asyncio.get_running_loop().time()
            while True:
                await self._forward(*await self.pending.get())
                now = asyncio.get_running_loop().time()
                if now - shown > 30:
                    shown = now
                    print(f"gateway: {self.sent['live']} live values, {self.sent['events']} events sent", flush=True)

    async def _find_variables(self, node):
        """Walk the address space and collect every variable of our namespace."""
        found = []
        for child in await node.get_children():
            if child.nodeid.NamespaceIndex == self.ns and await child.read_node_class() == ua.NodeClass.Variable:
                if "." in str(child.nodeid.Identifier):
                    found.append(child)
            elif child.nodeid.NamespaceIndex == self.ns:
                found += await self._find_variables(child)
        return found

    async def _forward(self, identifier, value, stamp):
        equipment, group, tag = identifier.split(".")
        base = f"plant/{tags.AREA[equipment]}/{equipment}"
        if group in LIVE_GROUPS:
            self.mqtt.publish(f"{base}/{group}/{tag}", json.dumps(dict(time=stamp.isoformat(), value=value)), qos=1)
            self.sent["live"] += 1
            return
        event_group, counter, kind, fields = EVENTS[equipment]
        if group == event_group and tag == counter and value:
            names = list(fields)
            nodes = [self.client.get_node(ua.NodeId(tags.node_id(equipment, group, t), self.ns)) for t in names]
            values = await self.client.read_values(nodes)
            if values[names.index(counter)] != value:
                print(f"gateway: {equipment} moved on before {kind} {value} could be read", flush=True)
            event = dict(time=stamp.isoformat(), equipment=equipment, **{fields[t]: v for t, v in zip(names, values)})
            event[fields[counter]] = value
            self.mqtt.publish(f"{base}/events/{kind}", json.dumps(event), qos=1)
            self.sent["events"] += 1


if __name__ == "__main__":
    try:
        asyncio.run(Gateway().run())
    except KeyboardInterrupt:
        pass
