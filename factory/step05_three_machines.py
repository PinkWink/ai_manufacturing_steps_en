"""Episode 5 - Three machines, a hydraulic unit and a conveyor: parts flow down the line.

Run:  ~/isaacsim/python.sh factory/step05_three_machines.py --speed 5
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory import hydraulic  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import DEFECT_TEXT, LinePanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the plant: three machines, the conveyor and the hydraulic unit. No inspection, no paint yet.
plant = Plant(machines=3, conveyor=True, inspection=False, paint=False, hydraulic=True)

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False)
                 for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(hydraulic.views())
VIEWS["line"] = ((-3.2, -16.0, 7.5), (-3.2, 1.5, 0.8))
x2 = layout.MACHINE_X["IMM-02"]
VIEWS["machine"] = ((x2 + 1.8, -4.2, 4.2), (x2, 2.2, 1.0))      # past the take-out frames, onto IMM-02 and the belt
VIEWS["belt"] = ((3.5, -5.0, 3.2), (-1.0, 0.3, 0.8))
fa.set_camera(*VIEWS["line"])
panel = None
if not args.headless:
    buttons = ("line", "machine", "belt", "hydraulic")
    panel = LinePanel(plant, args, buttons, lambda name: fa.set_camera(*VIEWS[name]))
    fa.hide_editor_windows(panel.window)


def tick(dt):
    for event in plant.step(dt):
        if event["type"] == "shot":
            print(f"{event['time']:%H:%M:%S}  {event['machine_id']}  shot {event['shot_no']:>3}  "
                  f"cycle {event['cycle_time_s']:.1f} s  ->  {DEFECT_TEXT[event['defect']]}", flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    if panel:
        panel.update()


fa.run(tick, args, VIEWS)
app.close()
