"""Episode 7 - The paint booth: the line is complete.

Run:  ~/isaacsim/python.sh factory/step07_paint_booth.py --speed 5
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory import hydraulic, inspection, paint  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import LinePanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the whole plant: injection line, inspection, hydraulic unit and the paint booth
plant = Plant()

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False)
                 for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
inspection_view = inspection.InspectionView(kit, labels)
paint_view = paint.PaintBoothView(kit, labels)
VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(hydraulic.views())
VIEWS.update(inspection.views())
VIEWS.update(paint.views())
VIEWS["line"] = ((-3.0, -11.5, 6.5), (-3.0, 2.5, 1.0))
VIEWS["belt"] = ((3.5, -5.0, 3.2), (-1.0, 0.3, 0.8))
fa.set_camera(*VIEWS["overview"])
panel = None
if not args.headless:
    panel = LinePanel(plant, args)
    fa.hide_editor_windows(panel.window)


def tick(dt):
    events = plant.step(dt)
    for event in events:
        if event["type"] == "inspection":
            print(f"{event['time']:%H:%M:%S}  inspection {event['inspect_no']:>3}  {event['machine_id']}  "
                  f"{event['result']:<4}  {event['defect_type']}", flush=True)
        elif event["type"] == "paint":
            print(f"{event['time']:%H:%M:%S}  paint panel {event['panel_no']:>3}  film {event['film_thickness_um']:.1f} um  "
                  f"humidity {event['booth_humidity_pct']:.0f} %  ->  {event['defect']}", flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    paint_view.update(plant, events, dt)
    if panel:
        panel.update()


fa.run(tick, args, VIEWS)
app.close()
