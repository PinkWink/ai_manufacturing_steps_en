"""Episode 6 - The visual inspection station: every part is judged, failed parts are pushed off the belt.

Run:  ~/isaacsim/python.sh factory/step06_inspection.py --speed 5
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory import hydraulic, inspection  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import DEFECT_TEXT, LinePanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the plant: three machines, the conveyor, the hydraulic unit and now the inspection station. No paint yet.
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
panel = None
if not args.headless:
    buttons = ("line", "inspection", "camera", "reject")
    panel = LinePanel(plant, args, buttons, lambda name: fa.set_camera(*VIEWS[name]), inspection=inspection_view, compact=True)
    fa.hide_editor_windows(panel.window)


def tick(dt):
    events = plant.step(dt)
    for event in events:
        if event["type"] == "shot":
            print(f"{event['time']:%H:%M:%S}  {event['machine_id']}  shot {event['shot_no']:>3}  "
                  f"cycle {event['cycle_time_s']:.1f} s  ->  {DEFECT_TEXT[event['defect']]}", flush=True)
        elif event["type"] == "inspection":
            print(f"{event['time']:%H:%M:%S}  VI-01   part {event['inspect_no']:>3}  from {event['machine_id']}  ->  "
                  f"{'pass' if event['result'] == 'pass' else 'FAIL  ' + event['defect_type']}", flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    if panel:
        panel.update()


fa.run(tick, args, VIEWS)
app.close()
