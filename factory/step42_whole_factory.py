"""Episode 42 - the whole factory, end to end: every piece of the course in one run.

Run:  ./scripts/plant up mqtt
      ./scripts/plant step 42            then, in a second terminal:  ./scripts/plant helpers

In here, Isaac Sim: the injection line, the conveyor and its inspection, the hydraulic unit, the mobile robot,
the paint booth and the paint inspection cell, with one OPC UA server for all of it.
Outside (./scripts/plant helpers): the gateway, the defect predictor, the fleet control and the picture inspector.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments(speed=5.0)
app, stage = fa.start(headless=args.headless)

import numpy as np  # noqa: E402

from factory import hydraulic, inspection, paint, paint_inspection, vehicle  # noqa: E402
from factory.app import abgr  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.inspect_link import InspectionLink  # noqa: E402
from factory.risk import RiskFeed  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from fleet.robot import OrderedTransport, OrderRobot  # noqa: E402
from fleet.robot_client import RobotClient  # noqa: E402
from fleet.station_server import StationServer  # noqa: E402
from fleet.stations import Stations  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# ---- the plant: plain Python, as in every episode --------------------------------------------
plant = Plant()                                            # injection line, inspection, hydraulic unit, paint booth
transport = OrderedTransport()                             # the mobile robot of episode 19
robot = OrderRobot(transport)
stations = Stations(transport)
server = StationServer(plant, stations)                    # OPC UA: values, events, alarms, methods, station signals
server.start()
print(f"OPC UA server at {server.endpoint}", flush=True)
client = RobotClient(transport, robot)                     # MQTT, VDA 5050: orders in, state out
risk = RiskFeed()                                          # MQTT: the predictions of episode 31
link = InspectionLink()                                    # MQTT: pictures out, verdicts in (episode 38)

# ---- the 3D factory: Isaac Sim draws what the plant computes ---------------------------------
kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False) for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
inspection_view = inspection.InspectionView(kit, labels)
robot_view = vehicle.MobileRobotView(kit, labels, transport.graph)
booth = paint.PaintBoothView(kit, labels)
cell = paint_inspection.PaintInspectionCell(kit, labels)
for m in plant.machines:
    labels.add("risk/" + m.id, "", (layout.MACHINE_X[m.id], 4.2, 4.6), 26)
labels.add("VI-02/verdict", "", (paint_inspection.X, paint_inspection.Y - 1.2, paint_inspection.HEIGHT + 1.0), 22)
RED, GREEN = abgr((1.0, 0.3, 0.3)), abgr((0.3, 0.9, 0.4))
rng = np.random.default_rng(42)
made, waiting, scratch_next = {}, {}, [False]

VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(vehicle.views())
VIEWS.update(paint.views())
VIEWS.update(paint_inspection.views())
VIEWS["all"] = ((5.5, -33.0, 13.0), (5.5, 6.0, 3.0))        # from the drop station to the paint inspection cell
VIEWS["line"] = ((-2.5, -17.5, 8.0), (-2.5, 1.2, 0.8))
fa.set_camera(*VIEWS["all"])
panel = None
if not args.headless:
    from factory.factory_panel import FactoryPanel  # noqa: E402
    panel = FactoryPanel(plant, transport, risk, args, ("all", "line", "path", "paint", "cell"),
                         lambda name: fa.set_camera(*VIEWS[name]), scratch=lambda: scratch_next.__setitem__(0, True))
    fa.hide_editor_windows(panel.window)


def tick(dt):
    events = plant.step(dt)
    if not stations.pallet_free:
        stations.new_pallet()                              # a forklift takes a full pallet away
    transport.step(plant, dt)
    # ---- draw ----
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    robot_view.update(transport, dt, stations.on_pallet)
    for m in plant.machines:                               # episode 31: the risk above each machine
        p = risk.latest(m.id, m.last_shot.shot_no if m.last_shot else 0)
        labels.set("risk/" + m.id, f"risk {p['value']:.2f}" + ("  ALARM" if p["alarm"] else "") if p else "")
        if p:
            labels.items["risk/" + m.id].color = RED if p["alarm"] else GREEN
    # ---- the paint line: booth -> cell -> picture -> verdict (episode 38) ----
    for e in events:
        if e["type"] == "paint":
            made[e["panel_no"]] = e["defect"]
    for number in booth.update(plant, events, dt):
        kind = made.pop(number, "none")
        kind = "good" if kind == "none" else kind
        if scratch_next[0]:
            kind, scratch_next[0] = "scratch", False
        cell.new_panel(rng, kind)
        image = cell.capture()
        link.send(number, plant.now, image)
        waiting[number] = kind
        if panel:
            panel.show(number, kind, image)
    for v in link.verdicts():
        if waiting.pop(v["panel_no"], None) is None:
            continue
        labels.set("VI-02/verdict", f"panel {v['panel_no']}: " + ("ALARM  " + v["cnn"] if v["alarm"] else "ok"))
        labels.items["VI-02/verdict"].color = RED if v["alarm"] else GREEN
        if panel:
            panel.verdict(v)
    # ---- talk ----
    client.update()                                        # VDA 5050: orders in, state out
    server.publish(events)                                 # OPC UA: everything the plant did in this step
    if panel:
        panel.update(order_id=robot.order_id if transport.state != "idle" else None)


try:
    fa.run(tick, args, VIEWS)
finally:
    risk.close()
    link.close()
    server.stop()
    client.close()
app.close()
