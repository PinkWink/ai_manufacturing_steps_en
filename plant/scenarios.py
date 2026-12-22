"""Trouble that happens on the shop floor during a shift.

A disturbance moves what a machine actually does (offset) or what the operator asked for
(setpoint) for a while. The same eight-hour pattern repeats, so any stretch of plant time
contains good hours and bad hours.
"""
from dataclasses import dataclass

from . import process as pm

SHIFT_S = 8 * 3600.0


@dataclass
class Disturbance:
    name: str
    machine_id: str
    start_h: float           # hours into the shift
    end_h: float
    key: str                 # which molding condition
    change: float            # how far it moves at its worst
    kind: str = "offset"     # "offset": the machine drifts.  "setpoint": somebody turned the knob.
    ramp_h: float = 0.25     # an offset grows this long before it reaches its worst

    def amount(self, shift_h):
        if not self.start_h <= shift_h < self.end_h:
            return 0.0
        if self.kind == "setpoint":
            return self.change
        return self.change * min((shift_h - self.start_h) / self.ramp_h, 1.0)


DAY_SHIFT = (
    Disturbance("cooling water valve sticks", "IMM-02", 1.2, 2.0, "mold_temp_c", -6.5),
    Disturbance("operator shortens cooling to catch up", "IMM-03", 2.6, 3.3, "cooling_time_s", -4.5, kind="setpoint"),
    Disturbance("holding pressure sags", "IMM-01", 4.6, 5.3, "hold_pressure_mpa", -5.5),
    Disturbance("cold material after a hopper refill", "IMM-02", 6.1, 6.6, "melt_temp_c", -9.0, ramp_h=0.1),
    Disturbance("injection pressure low", "IMM-02", 6.1, 6.6, "inj_pressure_mpa", -8.0, ramp_h=0.1),
)


class Scenario:
    def __init__(self, disturbances=DAY_SHIFT):
        self.disturbances = disturbances

    def apply(self, plant):
        shift_h = (plant.t % SHIFT_S) / 3600.0
        for m in plant.machines:
            m.offset = {}
        for d in self.disturbances:
            if d.machine_id not in [m.id for m in plant.machines]:
                continue
            m, amount = plant.machine(d.machine_id), d.amount(shift_h)
            if d.kind == "offset":
                m.offset[d.key] = m.offset.get(d.key, 0.0) + amount
            else:                                                # a setpoint change is visible to everyone
                m.setpoint[d.key] = pm.INJ_NOMINAL[d.key] + amount
