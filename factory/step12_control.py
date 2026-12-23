"""Episode 12 - Control signals: the line of episode 11, and a server that takes orders: write, call, handshake.

Run:  ./scripts/plant step 12          then, in a second terminal:  ./scripts/plant write IMM-01.Setpoints.CoolingTime 22
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from datalayer.control_server import ControlServer  # noqa: E402
from factory import hydraulic, inspection  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.panels import LinePanel  # noqa: E402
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
panel = None
if not args.headless:
    buttons = ("line", "inspection", "part", "reject")
    panel = LinePanel(plant, args, buttons, lambda name: fa.set_camera(*VIEWS[name]), inspection=inspection_view, compact=True, pump_try=True)
    fa.hide_editor_windows(panel.window)


# new in this step: the server with methods and handshake signals. Setpoints were writable all along.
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
    if panel:
        panel.update()
    server.publish(events)                 # values, results, and the alarms that changed


try:
    fa.run(tick, args, VIEWS)
finally:
    server.stop()
app.close()
