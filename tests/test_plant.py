import collections

from plant import layout, process as pm
from plant.sim import Plant


def run(plant, seconds, dt=0.1):
    events = []
    for _ in range(int(seconds / dt)):
        events += plant.step(dt)
    return events


def test_one_machine_cycle():
    plant = Plant(machines=1, conveyor=False, inspection=False, paint=False, hydraulic=False)
    seen, shots = [], []
    for _ in range(int(200 / 0.05)):
        shots += [e for e in plant.step(0.05) if e["type"] == "shot"]
        p = plant.machines[0].phase
        if not seen or seen[-1] != p:
            seen.append(p)
    assert seen[:7] == ["idle", *pm.PHASES]
    assert len(shots) == 3 and [s["shot_no"] for s in shots] == [1, 2, 3]
    assert 50 < shots[0]["cycle_time_s"] < 64
    gap = (shots[1]["time"] - shots[0]["time"]).total_seconds()
    assert abs(gap - shots[1]["cycle_time_s"]) < 0.11


def test_line_inspection_delay():
    plant = Plant()
    ev = run(plant, 3600)
    n = collections.Counter(e["type"] for e in ev)
    assert n["shot"] > 150 and n["paint"] == 75 and n["vibration"] == 360
    shots = {m: [e for e in ev if e["type"] == "shot" and e["machine_id"] == m] for m in layout.MACHINE_IDS}
    insp = {m: [e for e in ev if e["type"] == "inspection" and e["machine_id"] == m] for m in layout.MACHINE_IDS}
    for m in layout.MACHINE_IDS:
        for s, i in zip(shots[m], insp[m]):           # same order, fixed delay, same verdict
            assert abs((i["time"] - s["time"]).total_seconds() - layout.travel_time_s(m)) < 0.2
            assert i["defect_type"] == s["defect"]


def test_bad_setpoint_makes_defects():
    plant = Plant(machines=1, paint=False, hydraulic=False)
    plant.machines[0].setpoint["cooling_time_s"] = 22.0
    shots = [e for e in run(plant, 3600) if e["type"] == "shot"]
    assert sum(s["defect"] == "sink_mark" for s in shots) > 0.5 * len(shots)
