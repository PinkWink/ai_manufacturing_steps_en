"""Episode 12 - the plant server that can be controlled.

ControlServer is AlarmServer plus:
  - methods Start and Stop on every machine
  - a group Handshake: the signals two stations use to hand a part over

Writing a setpoint already works in PlantServer: the tags of Setpoints and Status.Running are writable.

    ./scripts/plant step 12
    ./scripts/plant write IMM-01.Setpoints.CoolingTime 22
    ./scripts/plant call IMM-02 Stop
"""
import datetime as dt

from asyncua import ua, uamethod

from plant import layout
from . import tags
from .alarm_server import AlarmServer
from .opcua_server import _variant

CAMERA_ZONE_M = 0.20          # a part counts as "at the camera" this far before and after it

# equipment -> {signal: what it means}; every signal is a Boolean
HANDSHAKE = {
    **{m: {"PartReady": "the mold is open and the part can be taken"} for m in layout.MACHINE_IDS},
    tags.INSPECTION_ID: {"PartAtCamera": "a part is in front of the camera",
                         "RejectRequest": "a failed part is on its way to the pusher"},
}


class ControlServer(AlarmServer):
    def __init__(self, plant, endpoint=tags.ENDPOINT):
        super().__init__(plant, endpoint)
        self._signals = {}                                                # the last value of each handshake signal

    async def _build(self):
        await super()._build()
        objects = self.server.nodes.objects
        stamp = self.plant.now
        stamp = stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp
        for eq, signals in HANDSHAKE.items():
            if not (self._has(eq) or (eq == tags.INSPECTION_ID and self.plant.has_inspection)):
                continue
            parent = await objects.get_child([f"{self.ns}:AppliancePlant", f"{self.ns}:{tags.AREA[eq]}", f"{self.ns}:{eq}"])
            group = await parent.add_object(self.ns, "Handshake")
            for name in signals:
                nid = ua.NodeId(tags.node_id(eq, "Handshake", name), self.ns)
                node = await group.add_variable(nid, ua.QualifiedName(name, self.ns), _variant(False))
                await node.write_value(ua.DataValue(_variant(False), SourceTimestamp=stamp, ServerTimestamp=stamp))
                self.nodes[(eq, "Handshake", name)] = node
            if eq in layout.MACHINE_IDS:                                  # two methods on the machine object itself
                for name in ("Start", "Stop"):
                    await parent.add_method(ua.NodeId(f"{eq}.{name}", self.ns), ua.QualifiedName(name, self.ns),
                                            self._method(eq, name), [], [ua.VariantType.String])

    def _method(self, equipment, name):
        """The function the server runs when a client calls Start or Stop. It answers with one line of text."""
        @uamethod
        def call(parent):
            machine = self.plant.machine(equipment)
            if machine.running == (name == "Start"):
                return f"{equipment} is already {'running' if machine.running else 'stopped'}"
            with self._lock:                                              # the plant changes in its own thread, at the next step
                self._incoming.append(lambda: setattr(machine, "running", name == "Start"))
            return f"{equipment} will {'start' if name == 'Start' else 'stop after this cycle'}"
        return call

    def _collect(self, events):
        changes, happened, stamp = super()._collect(events)
        plant = self.plant
        for m in plant.machines:
            self._signal(changes, m.id, "PartReady", m.phase == "eject")
        if plant.has_inspection:
            at_camera = any(abs(p["x"] - layout.INSPECT_X) <= CAMERA_ZONE_M for p in plant.parts)
            failed = any(p["inspected"] and p["defect"] != "none" for p in plant.parts)
            self._signal(changes, tags.INSPECTION_ID, "PartAtCamera", at_camera)
            self._signal(changes, tags.INSPECTION_ID, "RejectRequest", failed)
        return changes, happened, stamp

    def _signal(self, changes, equipment, name, value):
        """A handshake signal is sent at the moment it changes, not once per second."""
        key = (equipment, "Handshake", name)
        if self._signals.get(key, False) != value:
            self._signals[key] = value
            changes.append((key, bool(value)))
