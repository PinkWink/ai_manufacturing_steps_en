"""Faults of the equipment (episode 23): what a sensor reports is not always what happens.

The plant itself is not changed. A fault sits between the true value and the value that is sent:

    faults = SensorFaults()
    reported = faults.report("IMM-01", "MeltTemperature", true_value, plant.t)

Three kinds, as they are found on a shop floor:
    stuck          the value freezes: the signal is still there, but it does not move any more
    out_of_range   an impossible value, e.g. 3276.7: what a transmitter with a broken wire often shows
    unit           the right value in the wrong unit, e.g. bar instead of MPa after a transmitter was replaced
"""
from dataclasses import dataclass


@dataclass
class SensorFault:
    name: str
    equipment: str
    tag: str                    # the OPC UA tag name, e.g. MeltTemperature
    kind: str                   # stuck / out_of_range / unit
    start_h: float              # hours after the plant started
    end_h: float = None         # None: it stays
    value: float = 3276.7       # out_of_range: what is reported instead
    factor: float = 1.0         # unit: reported = true * factor + offset
    offset: float = 0.0

    def active(self, t_s):
        return t_s >= self.start_h * 3600 and (self.end_h is None or t_s < self.end_h * 3600)


EQUIPMENT_FAULTS = (
    SensorFault("signal frozen", "IMM-01", "MeltTemperature", "stuck", 0.5, 1.1),
    SensorFault("broken wire", "IMM-03", "MoldTemperature", "out_of_range", 1.5, 1.6),
    SensorFault("new transmitter, set to bar", "HU-01", "Pressure", "unit", 2.2, factor=10.0),
)


class SensorFaults:
    def __init__(self, faults=EQUIPMENT_FAULTS):
        self.faults = list(faults)
        self._held = {}                                   # stuck: the value at the moment it froze

    def report(self, equipment, tag, value, t_s):
        """The value the sensor reports at plant time t_s (seconds after the start)."""
        for i, f in enumerate(self.faults):
            if f.equipment != equipment or f.tag != tag:
                continue
            if not f.active(t_s):
                self._held.pop(i, None)
                continue
            if f.kind == "stuck":
                return self._held.setdefault(i, value)
            if f.kind == "out_of_range":
                return f.value
            if f.kind == "unit":
                return round(value * f.factor + f.offset, 3)
        return value
