"""Episode 9 - Designing tags for the whole line: the plant of episode 7, and every value of it on an OPC UA server.

Run:  ./scripts/plant step 9          then, in a second terminal:  ./scripts/plant browse --depth 3
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from datalayer.opcua_server import PlantServer  # noqa: E402
from factory import hydraulic, inspection, paint  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import PAINT_TEXT, PaintPanel  # noqa: E402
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
VIEWS["overview"] = ((3.0, -31.0, 12.0), (3.0, 1.5, 1.0))          # the whole line, from the hydraulic unit to the booth
fa.set_camera(*VIEWS["overview"])
panel = None
if not args.headless:
    buttons = ("overview", "paint", "guns", "exit")
    panel = PaintPanel(plant, args, buttons, lambda name: fa.set_camera(*VIEWS[name]), inspection=inspection_view)
    fa.hide_editor_windows(panel.window)

# new in this step: the OPC UA server of the whole plant (datalayer/tags.py is the tag list)
server = PlantServer(plant)
server.start()
print(f"OPC UA server at {server.endpoint}", flush=True)


def tick(dt):
    events = plant.step(dt)
    for event in events:
        if event["type"] == "paint":
            print(f"{event['time']:%H:%M:%S}  PB-01  panel {event['panel_no']:>3}  {event['booth_temp_c']:.1f} degC  "
                  f"{event['booth_humidity_pct']:.1f} %  visc {event['viscosity_s']:.1f} s  film {event['film_thickness_um']:.1f} um"
                  f"  ->  {PAINT_TEXT[event['defect']]}", flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    paint_view.update(plant, events, dt)
    if panel:
        panel.update(events)
    server.publish(events)                 # live values once per plant second, results when they happen


try:
    fa.run(tick, args, VIEWS)
finally:
    server.stop()
app.close()
