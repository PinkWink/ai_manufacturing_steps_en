"""Episode 11 - the plant server with alarms.

AlarmServer is PlantServer plus:
  - a group Alarms below each equipment that has alarms: one String tag per alarm, Normal / Warning / Alarm
  - an event type PlantAlarm: one event each time an alarm changes its state

    ./scripts/plant step 11          the line of episode 6 with this server
    ./scripts/plant events           a client that prints the events
"""
import asyncio
import datetime as dt

from asyncua import ua

from . import alarms, tags
from .opcua_server import PlantServer, _report, _variant

ALARM_FIELDS = (("Equipment", ua.VariantType.String), ("Alarm", ua.VariantType.String), ("State", ua.VariantType.String),
                ("Value", ua.VariantType.Double), ("Limit", ua.VariantType.Double))


class AlarmServer(PlantServer):
    def __init__(self, plant, endpoint=tags.ENDPOINT):
        super().__init__(plant, endpoint)
        self.monitor = alarms.AlarmMonitor([r for r in alarms.RULES if self._has(r["equipment"])])
        self._next_check = 0.0

    def _has(self, equipment):
        plant = self.plant
        return equipment in [m.id for m in plant.machines] or (equipment == tags.PUMP_ID and plant.pump is not None)

    async def _build(self):
        await super()._build()
        objects = self.server.nodes.objects
        for rule in self.monitor.rules:                                   # the state tags: <equipment>.Alarms.<name>
            eq = rule["equipment"]
            parent = await objects.get_child([f"{self.ns}:AppliancePlant", f"{self.ns}:{tags.AREA[eq]}", f"{self.ns}:{eq}"])
            try:
                group = await parent.get_child([f"{self.ns}:Alarms"])
            except ua.UaError:
                group = await parent.add_object(self.ns, "Alarms")
            nid = ua.NodeId(tags.node_id(eq, "Alarms", rule["name"]), self.ns)
            node = await group.add_variable(nid, ua.QualifiedName(rule["name"], self.ns), _variant(alarms.NORMAL))
            self.nodes[(eq, "Alarms", rule["name"])] = node
        etype = await self.server.create_custom_event_type(self.ns, "PlantAlarm", ua.ObjectIds.BaseEventType, list(ALARM_FIELDS))
        plant_obj = await objects.get_child([f"{self.ns}:AppliancePlant"])
        self.alarm_generator = await self.server.get_event_generator(etype.nodeid, plant_obj.nodeid)
        await self._write_alarms([dict(equipment=e, name=n, state=alarms.NORMAL) for e, n in self.monitor.state], self.plant.now, quiet=True)

    # ---- called by the simulation ---------------------------------------------------
    def publish(self, events):
        plant = self.plant
        if plant.t >= self._next_check:                                   # once per plant second, like the live values
            self._next_check = plant.t + self.LIVE_PERIOD_S
            changes = self.monitor.check(self._read)
            if changes:
                job = asyncio.run_coroutine_threadsafe(self._write_alarms(changes, plant.now), self._loop)
                job.add_done_callback(_report)
                for c in changes:
                    print(f"{plant.now:%H:%M:%S}  {c['equipment']}  {c['name']}: {c['before']} -> {c['state']}   {c['message']}", flush=True)
        super().publish(events)

    def _read(self, equipment, group, tag):
        """The value the plant has right now for this tag."""
        plant = self.plant
        if equipment == tags.PUMP_ID:
            return plant.pump_live.get(tags.PUMP_PROCESS[tag][0])
        return plant.machine(equipment).live.get(tags.INJ_PROCESS[tag][0])

    async def _write_alarms(self, changes, stamp, quiet=False):
        stamp = stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp
        for c in changes:
            node = self.nodes[(c["equipment"], "Alarms", c["name"])]
            await node.write_value(ua.DataValue(_variant(c["state"]), SourceTimestamp=stamp, ServerTimestamp=stamp))
            if quiet:
                continue
            event = self.alarm_generator.event
            event.Equipment, event.Alarm, event.State = c["equipment"], c["name"], c["state"]
            event.Value, event.Limit = c["value"], c["limit"]
            event.Severity = c["severity"]
            event.SourceName = c["equipment"]
            await self.alarm_generator.trigger(time_attr=stamp, message=c["message"])

    async def publish_async(self, events):
        """The same for a caller that lives in the server's own asyncio loop (run_plant.py)."""
        plant = self.plant
        if plant.t >= self._next_check:
            self._next_check = plant.t + self.LIVE_PERIOD_S
            changes = self.monitor.check(self._read)
            if changes:
                await self._write_alarms(changes, plant.now)
        await super().publish_async(events)
