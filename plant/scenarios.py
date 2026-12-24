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


# ---- episode 27: stops ------------------------------------------------------------------------
@dataclass
class Stop:
    name: str
    machine_id: str          # one machine, or "all"
    start_h: float           # hours into the shift
    end_h: float
    planned: bool = False    # a planned stop (a break) is not a loss of availability


DAY_STOPS = (
    Stop("ejector jammed", "IMM-01", 1.6, 2.0),
    Stop("lunch break", "all", 4.0, 4.5, planned=True),
    Stop("waiting for material", "IMM-03", 5.6, 5.8),
    Stop("mold cleaning", "IMM-02", 7.0, 7.25),
)


class ShiftWithStops(Scenario):
    """The disturbances of the day shift, and machines that stand still for a while."""

    def __init__(self, disturbances=DAY_SHIFT, stops=DAY_STOPS):
        super().__init__(disturbances)
        self.stops = stops

    def apply(self, plant):
        super().apply(plant)
        shift_h = (plant.t % SHIFT_S) / 3600.0
        for m in plant.machines:                 # a stopped machine finishes its cycle, then waits
            m.running = not any(s.start_h <= shift_h < s.end_h and s.machine_id in (m.id, "all") for s in self.stops)
