from plant.faults import SensorFault, SensorFaults


def test_three_kinds_of_sensor_faults():
    faults = SensorFaults([SensorFault("a", "IMM-01", "MeltTemperature", "stuck", 1.0, 2.0),
                           SensorFault("b", "IMM-03", "MoldTemperature", "out_of_range", 1.0, 2.0),
                           SensorFault("c", "HU-01", "Pressure", "unit", 1.0, factor=10.0)])
    hour = 3600
    assert faults.report("IMM-01", "MeltTemperature", 230.0, 0.5 * hour) == 230.0          # before: the truth
    assert faults.report("IMM-01", "MeltTemperature", 231.0, 1.0 * hour) == 231.0          # it freezes at this value
    assert faults.report("IMM-01", "MeltTemperature", 228.0, 1.5 * hour) == 231.0
    assert faults.report("IMM-01", "MeltTemperature", 229.0, 2.0 * hour) == 229.0          # and moves again
    assert faults.report("IMM-01", "MeltTemperature", 227.0, 1.2 * hour) == 227.0          # a new freeze holds a new value
    assert faults.report("IMM-03", "MoldTemperature", 60.0, 1.5 * hour) == 3276.7
    assert faults.report("IMM-02", "MoldTemperature", 60.0, 1.5 * hour) == 60.0            # another machine: untouched
    assert faults.report("HU-01", "Pressure", 14.2, 0.9 * hour) == 14.2
    assert faults.report("HU-01", "Pressure", 14.2, 5.0 * hour) == 142.0                   # bar, and it stays


def test_the_server_sends_the_faulty_value_and_the_plant_keeps_the_true_one():
    import asyncio

    from datalayer.fault_server import FaultServer
    from plant.sim import Plant

    plant = Plant(paint=False)
    faults = SensorFaults([SensorFault("b", "IMM-03", "MoldTemperature", "out_of_range", 0.0)])
    server = FaultServer.__new__(FaultServer)             # only _collect is tried: no network
    seen = {}

    def collect(self, events):
        changes = [(("IMM-03", "Process", "MoldTemperature"), plant.machine("IMM-03").live["mold_temp_c"]),
                   (("IMM-03", "Setpoints", "MoldTemperature"), 60.0), (("IMM-02", "Process", "MoldTemperature"), 61.0)]
        happened = [("ShotFinished", {"MachineId": "IMM-03", "ShotNo": 1, "MoldTemperature": 59.5, "MeltTemperature": 230.0})]
        return changes, happened, plant.now

    FaultServer.__mro__[1]._collect, original = collect, FaultServer.__mro__[1]._collect
    try:
        server.plant, server.faults = plant, faults
        plant.step(1.0)
        changes, happened, _ = FaultServer._collect(server, [])
    finally:
        FaultServer.__mro__[1]._collect = original
    values = dict(changes)
    assert values[("IMM-03", "Process", "MoldTemperature")] == 3276.7
    assert values[("IMM-03", "Setpoints", "MoldTemperature")] == 60.0 and values[("IMM-02", "Process", "MoldTemperature")] == 61.0
    assert happened[0][1]["MoldTemperature"] == 3276.7 and happened[0][1]["MeltTemperature"] == 230.0 and happened[0][1]["ShotNo"] == 1
    assert plant.machine("IMM-03").live["mold_temp_c"] < 100


def test_a_bad_link_loses_duplicates_and_shifts():
    import datetime as dt
    import json

    from datalayer.gateway_faults import BadLink, LinkFault

    class Broker:
        def __init__(self):
            self.got = []

        def publish(self, topic, payload=None, qos=0, retain=False):
            self.got.append((topic, payload))
            return "sent"

    broker = Broker()
    link = BadLink(broker, [LinkFault("a", "outage", 1.0, 2.0), LinkFault("b", "duplicate", 3.0, 4.0),
                            LinkFault("c", "clock", 5.0, equipment="VI-01", shift_s=-75.0)])
    start = dt.datetime(2026, 1, 1, 8, 0, tzinfo=dt.timezone.utc)

    def send(hours, topic, **data):
        stamp = start + dt.timedelta(hours=hours)
        before = len(broker.got)
        link.publish(topic, json.dumps(dict(time=stamp.isoformat(), **data)), qos=1)
        return [json.loads(p) for _, p in broker.got[before:]]

    live, shot, inspection = "plant/InjectionLine/IMM-01/Process/Pressure", "plant/InjectionLine/IMM-01/events/shot", "plant/InjectionLine/VI-01/events/inspection"
    assert len(send(0.0, live, value=1.0)) == 1
    assert send(1.5, live, value=1.0) == [] and send(1.5, shot, shot_no=7) == []          # the link is down: lost
    assert len(send(2.0, shot, shot_no=8)) == 1
    assert len(send(3.5, shot, shot_no=9)) == 2 and len(send(3.5, live, value=1.0)) == 1     # only events are sent twice
    late = send(5.5, inspection, inspect_no=3)
    assert dt.datetime.fromisoformat(late[0]["time"]) == start + dt.timedelta(hours=5.5, seconds=-75)
    assert dt.datetime.fromisoformat(send(5.5, shot, shot_no=10)[0]["time"]) == start + dt.timedelta(hours=5.5)
    link.publish("plant/gateway/status", "online", qos=1, retain=True)                     # no JSON: straight through
    assert broker.got[-1] == ("plant/gateway/status", "online")
    assert link.count == dict(lost=2, duplicated=1, shifted=1)


def test_a_shift_with_stops():
    from plant.scenarios import ShiftWithStops
    from plant.sim import Plant

    plant = Plant(paint=False)
    plant.scenario = ShiftWithStops()
    running = {}
    for minute in range(8 * 60):
        for _ in range(60):
            plant.step(1.0)
        running[minute] = {m.id: m.running for m in plant.machines}
    assert running[100] == {"IMM-01": False, "IMM-02": True, "IMM-03": True}             # the jam, 1.6 h to 2.0 h
    assert not any(running[250].values()) and all(running[280].values())               # the break, 4.0 h to 4.5 h
    shots = {m.id: m.cycle_count for m in plant.machines}
    assert shots["IMM-01"] < shots["IMM-02"] and 400 < shots["IMM-01"] < 460           # about 505 without stops
