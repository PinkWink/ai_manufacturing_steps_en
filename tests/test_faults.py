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
