"""The OPC UA server of the plant.

The simulation (with or without Isaac Sim) calls publish() from its own loop. The server runs
in a background thread, so the caller never waits for the network.

    server = PlantServer(plant)
    server.start()
    ...
    events = plant.step(dt)
    server.publish(events)
"""
import asyncio
import datetime as dt
import threading
import time

from asyncua import Server, ua

from plant import process as pm
from . import tags


def _variant(value):
    """Python value -> OPC UA value with an explicit type (bool before int: True is an int in Python)."""
    if isinstance(value, bool):
        return ua.Variant(value, ua.VariantType.Boolean)
    if isinstance(value, int):
        return ua.Variant(value, ua.VariantType.Int32)
    if isinstance(value, float):
        return ua.Variant(value, ua.VariantType.Double)
    return ua.Variant(str(value), ua.VariantType.String)


def _report(job):
    """Print an error from the server thread instead of losing it."""
    if job.exception():
        print("[opcua]", repr(job.exception()), flush=True)


class PlantServer:
    LIVE_PERIOD_S = 1.0          # live values are refreshed once per plant second

    def __init__(self, plant, endpoint=tags.ENDPOINT):
        self.plant, self.endpoint = plant, endpoint
        self.nodes, self._written = {}, {}
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._next_live, self._next_sync = 0.0, 0.0
        self._incoming = []      # (apply function) for values a client wrote
        self._lock = threading.Lock()

    # ---- life cycle -----------------------------------------------------------------
    def start(self):
        """Start the server in its own thread (for a caller with its own main loop, like Isaac Sim)."""
        self._thread.start()
        asyncio.run_coroutine_threadsafe(self._build(), self._loop).result(timeout=30)

    async def start_async(self):
        """Start the server in the caller's asyncio loop."""
        await self._build()

    def stop(self):
        asyncio.run_coroutine_threadsafe(self.server.stop(), self._loop).result(timeout=10)
        self._loop.call_soon_threadsafe(self._loop.stop)

    # ---- address space --------------------------------------------------------------
    async def _build(self):
        self.server = Server()
        await self.server.init()
        self.server.set_endpoint(self.endpoint)
        self.server.set_server_name("Appliance Plant")
        self.ns = await self.server.register_namespace(tags.NAMESPACE)
        plant_obj = await self.server.nodes.objects.add_object(self.ns, "AppliancePlant")
        areas = {}
        for area in dict.fromkeys(tags.AREA.values()):
            areas[area] = await plant_obj.add_object(self.ns, area)
        plant = self.plant
        for m in plant.machines:
            eq = await areas[tags.AREA[m.id]].add_object(self.ns, m.id)
            await self._group(eq, m.id, "Status", dict(Running=True, Phase="idle", PhaseProgress=0.0),
                              writable=("Running",))
            await self._group(eq, m.id, "Process", {t: 0.0 for t in tags.INJ_PROCESS}, tags.INJ_PROCESS)
            await self._group(eq, m.id, "Setpoints", {t: m.setpoint[k] for t, (k, _) in tags.INJ_SETPOINTS.items()},
                              tags.INJ_SETPOINTS, writable=tuple(tags.INJ_SETPOINTS))
            await self._group(eq, m.id, "LastShot", dict(ShotNo=0, **{t: 0.0 for t in tags.INJ_LAST_SHOT}),
                              tags.INJ_LAST_SHOT)
        if plant.has_inspection:
            eq = await areas["InjectionLine"].add_object(self.ns, tags.INSPECTION_ID)
            await self._group(eq, tags.INSPECTION_ID, "LastInspection",
                              dict(InspectNo=0, MachineId="", Result="", DefectType=""))
        if plant.paint:
            eq = await areas["PaintLine"].add_object(self.ns, tags.PAINT_ID)
            sp = plant.paint["setpoint"]
            await self._group(eq, tags.PAINT_ID, "Setpoints", {t: sp[k] for t, (k, _) in tags.PAINT_SETPOINTS.items()},
                              tags.PAINT_SETPOINTS, writable=tuple(tags.PAINT_SETPOINTS))
            await self._group(eq, tags.PAINT_ID, "LastPanel",
                              dict(PanelNo=0, **{t: 0.0 for t in tags.PAINT_SETPOINTS}, Result="", DefectType=""),
                              tags.PAINT_SETPOINTS)
        if plant.pump:
            eq = await areas["Utilities"].add_object(self.ns, tags.PUMP_ID)
            await self._group(eq, tags.PUMP_ID, "Process", {t: 0.0 for t in tags.PUMP_PROCESS}, tags.PUMP_PROCESS)
        await self._stamp_start_values()
        self.generators = {}             # event types, and one generator for each: the plant object is where clients listen
        kinds = {str: ua.VariantType.String, int: ua.VariantType.Int32, float: ua.VariantType.Double}
        for name, fields in tags.EVENT_TYPES.items():
            etype = await self.server.create_custom_event_type(
                self.ns, name, ua.ObjectIds.BaseEventType, [(f, kinds[t]) for f, (_, t) in fields.items()])
            self.generators[name] = await self.server.get_event_generator(etype.nodeid, plant_obj.nodeid)
        await self.server.start()

    async def _group(self, equipment_node, equipment, group, values, units=None, writable=()):
        folder = await equipment_node.add_object(self.ns, group)
        for tag, value in values.items():
            nid = ua.NodeId(tags.node_id(equipment, group, tag), self.ns)
            node = await folder.add_variable(nid, ua.QualifiedName(tag, self.ns), _variant(value))
            if units and tag in units and units[tag][1]:
                await node.add_property(self.ns, "EngineeringUnit", units[tag][1])
            if tag in writable:
                await node.set_writable()
            self.nodes[(equipment, group, tag)] = node
            self._written[(equipment, group, tag)] = value

    # ---- called by the simulation ---------------------------------------------------
    def publish(self, events):
        """Send what changed. Call it after every plant.step(). Returns at once (the server thread does the work)."""
        changes, happened, stamp = self._collect(events)
        if changes or happened:
            job = asyncio.run_coroutine_threadsafe(self._write(changes, stamp, happened), self._loop)
            job.add_done_callback(_report)
        self._apply_incoming()

    async def publish_async(self, events):
        """The same for a caller that lives in the server's own asyncio loop (see run_plant.py)."""
        changes, happened, stamp = self._collect(events)
        if changes or happened:
            await self._write(changes, stamp, happened)
        self._apply_incoming()

    def _apply_incoming(self):
        with self._lock:
            incoming, self._incoming = self._incoming, []
        for apply in incoming:                                   # values written by OPC UA clients
            apply()

    def _collect(self, events):
        plant, changes = self.plant, []
        stamp = plant.now
        if plant.t >= self._next_live:
            self._next_live = plant.t + self.LIVE_PERIOD_S
            for m in plant.machines:
                changes += [((m.id, "Status", "Phase"), m.phase), ((m.id, "Status", "PhaseProgress"), round(m.phase_progress, 3))]
                changes += [((m.id, "Process", t), m.live[k]) for t, (k, _) in tags.INJ_PROCESS.items()]
            if plant.pump:
                changes += [((tags.PUMP_ID, "Process", t), plant.pump_live[k])
                            for t, (k, _) in tags.PUMP_PROCESS.items() if k in plant.pump_live]
            if time.monotonic() >= self._next_sync:              # writable tags: twice per real second is enough
                self._next_sync = time.monotonic() + 0.5
                self._sync_writable(changes)
        for e in events:
            if e["type"] == "shot":
                m = e["machine_id"]
                changes += [((m, "LastShot", t), e[k]) for t, (k, _) in tags.INJ_LAST_SHOT.items()]
                changes.append(((m, "LastShot", "ShotNo"), e["shot_no"]))          # the counter goes last
            elif e["type"] == "inspection":
                q = tags.INSPECTION_ID
                changes += [((q, "LastInspection", "MachineId"), e["machine_id"]),
                            ((q, "LastInspection", "Result"), e["result"]),
                            ((q, "LastInspection", "DefectType"), e["defect_type"]),
                            ((q, "LastInspection", "InspectNo"), e["inspect_no"])]
            elif e["type"] == "paint":
                q = tags.PAINT_ID
                changes += [((q, "LastPanel", t), e[k]) for t, (k, _) in tags.PAINT_SETPOINTS.items()]
                changes += [((q, "LastPanel", "Result"), "pass" if e["defect"] == "none" else "fail"),
                            ((q, "LastPanel", "DefectType"), e["defect"]),
                            ((q, "LastPanel", "PanelNo"), e["panel_no"])]
        happened = []
        for e in events:
            if e["type"] in tags.EVENT_OF:
                e = dict(e, station_id=tags.INSPECTION_ID)
                e.setdefault("result", "pass" if e.get("defect") == "none" else "fail")
                e.setdefault("defect_type", e.get("defect"))
                name = tags.EVENT_OF[e["type"]]
                happened.append((name, {f: t(e[k]) for f, (k, t) in tags.EVENT_TYPES[name].items()}))
        return changes, happened, stamp

    def _sync_writable(self, changes):
        """Plant -> server for writable tags (the panel may have moved a setpoint)."""
        plant = self.plant
        for m in plant.machines:
            changes.append(((m.id, "Status", "Running"), m.running))
            changes += [((m.id, "Setpoints", t), m.setpoint[k]) for t, (k, _) in tags.INJ_SETPOINTS.items()]
        if plant.paint:
            changes += [((tags.PAINT_ID, "Setpoints", t), plant.paint["setpoint"][k])
                        for t, (k, _) in tags.PAINT_SETPOINTS.items()]

    async def _write(self, changes, stamp, happened=()):
        stamp = stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp
        for name, fields in happened:
            generator = self.generators[name]
            for field, value in fields.items():
                setattr(generator.event, field, value)
            await generator.trigger(time_attr=stamp, message=name)
        for key, value in changes:
            node = self.nodes[key]
            if key[1] in ("Setpoints",) or key[2] == "Running":
                current = await node.read_value()
                if current != self._written[key]:                # a client wrote this tag: the plant follows
                    self._written[key] = current
                    self._queue_incoming(key, current)
                    continue
                if value == current:
                    continue
            elif self._written.get(key) == value and key[1] in ("Status",):
                continue                                         # unchanged status: nothing to send
            self._written[key] = value
            await node.write_value(ua.DataValue(_variant(value), SourceTimestamp=stamp, ServerTimestamp=stamp))

    def _queue_incoming(self, key, value):
        plant, (equipment, group, tag) = self.plant, key

        def apply():
            if equipment == tags.PAINT_ID:
                lo, hi = pm.PAINT_RANGE[tags.PAINT_SETPOINTS[tag][0]]
                plant.paint["setpoint"][tags.PAINT_SETPOINTS[tag][0]] = min(max(float(value), lo), hi)
            elif tag == "Running":
                plant.machine(equipment).running = bool(value)
            else:
                k = tags.INJ_SETPOINTS[tag][0]
                lo, hi = pm.INJ_RANGE[k]
                plant.machine(equipment).setpoint[k] = min(max(float(value), lo), hi)
        with self._lock:
            self._incoming.append(apply)

    async def _stamp_start_values(self):
        """The start values get the time of the plant too, so no tag shows the clock of the computer."""
        stamp = self.plant.now
        stamp = stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp
        for key, node in self.nodes.items():
            await node.write_value(ua.DataValue(_variant(self._written[key]), SourceTimestamp=stamp, ServerTimestamp=stamp))
