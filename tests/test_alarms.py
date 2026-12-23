from datalayer import alarms


def monitor_with(values):
    monitor = alarms.AlarmMonitor()
    return monitor, lambda equipment, group, tag: values.get((equipment, tag))


def test_two_stages_and_back():
    values = {("HU-01", "VibrationRms"): 0.25}
    monitor, read = monitor_with(values)
    assert monitor.check(read) == []
    seen = []
    for rms in (0.40, 0.45, 0.70, 0.58, 0.40, 0.31, 0.29):
        values[("HU-01", "VibrationRms")] = rms
        seen += [(c["before"], c["state"], c["severity"]) for c in monitor.check(read)]
    assert seen == [("Normal", "Warning", 500), ("Warning", "Alarm", 800), ("Alarm", "Warning", 500), ("Warning", "Normal", 100)]


def test_deadband_keeps_the_alarm():
    values = {("IMM-02", "MoldTemperature"): 60.0}
    monitor, read = monitor_with(values)
    states = []
    for temp in (55.0, 56.5, 57.9, 55.5, 58.1):          # the limit is 56, the deadband 2: the alarm ends above 58
        values[("IMM-02", "MoldTemperature")] = temp
        monitor.check(read)
        states.append(monitor.state[("IMM-02", "MoldTemperatureLow")])
    assert states == ["Alarm", "Alarm", "Alarm", "Alarm", "Normal"]
