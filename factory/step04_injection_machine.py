"""Episode 4 - The injection molding machine: one machine runs its cycle and makes parts.

Run:  ~/isaacsim/python.sh factory/step04_injection_machine.py
      --speed 5      five plant seconds per real second
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import DEFECT_TEXT, InjectionPanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the plant: one machine, nothing else yet
plant = Plant(machines=1, conveyor=False, inspection=False, paint=False, hydraulic=False)
machine = plant.machines[0]

# the 3D factory that shows it
kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
x = layout.MACHINE_X[machine.id]
view = InjectionMachineView(kit, machine.id, x, labels)
VIEWS.update(views(x))
fa.set_camera(*VIEWS["machine"])
panel = None
if not args.headless:
    panel = InjectionPanel(machine, args, views=views(x), set_view=lambda name: fa.set_camera(*VIEWS[name]))
    fa.hide_editor_windows(panel.window)


def tick(dt):
    for event in plant.step(dt):
        if event["type"] == "shot":
            print(f"{event['time']:%H:%M:%S} {event['machine_id']} #{event['shot_no']:<3} "
                  f"mold {event['mold_temp_c']:.1f}  melt {event['melt_temp_c']:.1f}  inj {event['inj_pressure_mpa']:.1f}  "
                  f"hold {event['hold_pressure_mpa']:.1f} x {event['hold_time_s']:.1f}s  cool {event['cooling_time_s']:.1f}s  "
                  f"cycle {event['cycle_time_s']:.1f}s  {DEFECT_TEXT[event['defect']]}", flush=True)
    view.update(machine)
    if panel:
        panel.update()


fa.run(tick, args, VIEWS)
app.close()
