"""Episode 8 - OPC UA and our first server: the machine of episode 4, and its values on the network.

Run:  ./scripts/plant step 8          then, in a second terminal:  ./scripts/plant browse
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from datalayer.first_server import ENDPOINT, FirstServer  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import DEFECT_TEXT, InjectionPanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the plant of episode 4: one machine
plant = Plant(machines=1, conveyor=False, inspection=False, paint=False, hydraulic=False)
machine = plant.machines[0]

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
view = InjectionMachineView(kit, machine.id, layout.MACHINE_X[machine.id], labels)
VIEWS.update(views(view.x))
fa.set_camera(*VIEWS["machine"])
panel = None
if not args.headless:
    panel = InjectionPanel(machine, args, views=views(view.x), set_view=lambda name: fa.set_camera(*VIEWS[name]))
    fa.hide_editor_windows(panel.window)

# new in this step: an OPC UA server next to the simulation
server = FirstServer(machine)
server.start()
print(f"OPC UA server at {ENDPOINT}", flush=True)


def tick(dt):
    for event in plant.step(dt):
        if event["type"] == "shot":
            print(f"{event['time']:%H:%M:%S}  {event['machine_id']}  shot {event['shot_no']:>3}  "
                  f"cycle {event['cycle_time_s']:.1f} s  ->  {DEFECT_TEXT[event['defect']]}", flush=True)
    view.update(machine)
    if panel:
        panel.update()
    server.update(machine)                 # the only new line in the loop


try:
    fa.run(tick, args, VIEWS)
finally:
    server.stop()
app.close()
