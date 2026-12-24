"""Episode 23 - the plant server with sensor faults.

FaultServer is ControlServer, but every measured value passes plant/faults.py on its way out:
the live values (Process), the record of a shot (LastShot) and the event ShotFinished.
Setpoints, results of the inspection and the plant itself are not touched.

    ./scripts/plant run --backfill 3 --faults equipment
"""
from .control_server import ControlServer

MEASURED = ("Process", "LastShot")


class FaultServer(ControlServer):
    def __init__(self, plant, faults, **kw):
        super().__init__(plant, **kw)
        self.faults = faults

    def _collect(self, events):
        changes, happened, stamp = super()._collect(events)
        t, report = self.plant.t, self.faults.report
        changes = [((eq, group, tag), report(eq, tag, value, t) if group in MEASURED and isinstance(value, float) else value)
                   for (eq, group, tag), value in changes]
        for name, fields in happened:
            if name == "ShotFinished":                    # the same sensors fill the record of the shot
                for tag, value in fields.items():
                    if isinstance(value, float):
                        fields[tag] = report(fields["MachineId"], tag, value, t)
        return changes, happened, stamp
