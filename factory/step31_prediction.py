"""Episode 31 - Using the prediction in the factory: the line of episode 12 shows the risk of every shot.

Run:  ./scripts/plant up mqtt
      ./scripts/plant step 31          then, in a second terminal:  ./scripts/plant gateway &   and   ./scripts/plant predict

The model does not run in here. The predictor is a program of its own (ml/predict.py): it reads the shots from MQTT
and publishes the risk. This step only subscribes to that value and shows it: in the panel and above each machine.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from datalayer.control_server import ControlServer  # noqa: E402
from factory import hydraulic, inspection  # noqa: E402
from factory.app import abgr  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import LinePanel  # noqa: E402
from factory.risk import RiskFeed  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the line of episode 6: three machines, the conveyor, the hydraulic unit, the inspection station
plant = Plant(machines=3, conveyor=True, inspection=True, paint=False, hydraulic=True)

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False)
                 for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
inspection_view = inspection.InspectionView(kit, labels)
VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(hydraulic.views())
VIEWS.update(inspection.views())
VIEWS["line"] = ((-2.5, -17.5, 8.0), (-2.5, 1.2, 0.8))
VIEWS["belt"] = ((3.5, -5.0, 3.2), (-1.0, 0.3, 0.8))
fa.set_camera(*VIEWS["line"])

# new in this step: the predictions of the defect model, as they arrive over MQTT
risk = RiskFeed()
RED, GREEN = abgr((1.0, 0.25, 0.25)), abgr((0.3, 0.9, 0.4))
for m in plant.machines:
    labels.add("risk/" + m.id, "", (layout.MACHINE_X[m.id], 4.2, 3.5), 24)        # below the name of the machine
panel = None
if not args.headless:
    buttons = ("line", "inspection", "part", "reject")
    panel = LinePanel(plant, args, buttons, lambda name: fa.set_camera(*VIEWS[name]), inspection=inspection_view, compact=True, pump_try=True, risk=risk)
    fa.hide_editor_windows(panel.window)


server = ControlServer(plant)
server.start()
print(f"OPC UA server at {server.endpoint}", flush=True)


def tick(dt):
    events = plant.step(dt)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    for m in plant.machines:               # the last prediction floats above its machine
        p = risk.latest(m.id, m.last_shot.shot_no if m.last_shot else 0)
        labels.set("risk/" + m.id, f"risk {p['value']:.2f}" + ("  ALARM" if p["alarm"] else "") if p else "")
        if p:
            labels.items["risk/" + m.id].color = RED if p["alarm"] else GREEN
    if panel:
        panel.update()
    server.publish(events)                 # values, results, and the alarms that changed: the gateway passes them on


try:
    fa.run(tick, args, VIEWS)
finally:
    risk.close()
    server.stop()
app.close()
