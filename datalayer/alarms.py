"""Alarms of the plant: which value is watched, where its limits are, and what state it is in.

Plain Python, no OPC UA here. AlarmMonitor.check() is called once per plant second and returns the
alarms whose state has just changed; the server (alarm_server.py) turns each change into an event.

    limit alarm       one limit:   Normal -> Alarm
    two-stage alarm   two limits:  Normal -> Warning -> Alarm
"""
from plant import process as pm

NORMAL, WARNING, ALARM = "Normal", "Warning", "Alarm"
SEVERITY = {NORMAL: 100, WARNING: 500, ALARM: 800}        # OPC UA severity: 1 (information) to 1000 (stop at once)

# name, where the value is, direction, limits (warning, alarm; None = no such stage), deadband, unit, text
RULES = (
    dict(name="VibrationHigh", equipment="HU-01", group="Process", tag="VibrationRms", high=True,
         warning=pm.PUMP_RMS_WARN, alarm=pm.PUMP_RMS_ALARM, deadband=0.03, unit="g", text="bearing vibration"),
    dict(name="OilTemperatureHigh", equipment="HU-01", group="Process", tag="OilTemperature", high=True,
         warning=None, alarm=50.0, deadband=1.0, unit="degC", text="oil temperature"),
    *(dict(name="MoldTemperatureLow", equipment=m, group="Process", tag="MoldTemperature", high=False,
           warning=None, alarm=56.0, deadband=2.0, unit="degC", text="mold temperature")
      for m in ("IMM-01", "IMM-02", "IMM-03")),
)


def stage(rule, value, now):
    """The state this value belongs to. The deadband keeps an alarm from switching on and off near its limit."""
    sign = 1.0 if rule["high"] else -1.0                       # a low alarm is a high alarm of the negative value
    order = (NORMAL, WARNING, ALARM)
    result = NORMAL
    for state in (WARNING, ALARM):
        limit = rule[state.lower()]
        if limit is None:
            continue
        held = order.index(now) >= order.index(state)          # already in this stage: leave it only past the deadband
        if sign * value >= sign * limit - (rule["deadband"] if held else 0.0):
            result = state
    return result


class AlarmMonitor:
    """Keeps the state of every alarm. read(equipment, group, tag) returns the current value of a tag."""

    def __init__(self, rules=RULES):
        self.rules = rules
        self.state = {(r["equipment"], r["name"]): NORMAL for r in rules}

    def check(self, read):
        """Returns one dictionary for each alarm that changed its state since the last call."""
        changes = []
        for rule in self.rules:
            key = (rule["equipment"], rule["name"])
            value = read(rule["equipment"], rule["group"], rule["tag"])
            if value is None:
                continue
            new = stage(rule, value, self.state[key])
            if new != self.state[key]:
                limit = rule[(new if new != NORMAL else self.state[key]).lower()]
                word = "above" if rule["high"] else "below"
                message = (f"{rule['text']} back to normal: {value:.2f} {rule['unit']}" if new == NORMAL else
                           f"{rule['text']} {word} {limit:g} {rule['unit']}: {value:.2f} {rule['unit']}")
                changes.append(dict(equipment=rule["equipment"], name=rule["name"], state=new, before=self.state[key],
                                    severity=SEVERITY[new], value=float(value), limit=float(limit), message=message))
                self.state[key] = new
        return changes
