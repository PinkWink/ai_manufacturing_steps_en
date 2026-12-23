"""Episode 18 - VDA 5050 in brief: the robot of episode 17 reports its connection and its state over MQTT.

Run:  ./scripts/plant up mqtt
      ./scripts/plant step 18 --speed 5
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory import hydraulic, inspection, vehicle  # noqa: E402
from factory.conveyor import ConveyorView  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.injection import InjectionMachineView, views  # noqa: E402
from factory.transport_panel import TransportPanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from fleet import vda5050 as vda  # noqa: E402
from fleet.robot_client import RobotClient  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402
from plant.transport import Transport  # noqa: E402

# the line and the robot of episode 17; new: the robot is an MQTT client that speaks VDA 5050
plant = Plant(machines=3, conveyor=True, inspection=True, paint=False, hydraulic=True)
transport = Transport()
try:
    client = RobotClient(transport)
    print(f"VDA 5050 {vda.VERSION}: {vda.topic(transport.id, 'state')}", flush=True)
except OSError:
    client = None
    print("no MQTT broker at 127.0.0.1:1883 - start it first: ./scripts/plant up mqtt", flush=True)

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False)
                 for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
inspection_view = inspection.InspectionView(kit, labels)
robot_view = vehicle.MobileRobotView(kit, labels, transport.graph)
VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(hydraulic.views())
VIEWS.update(inspection.views())
VIEWS.update(vehicle.views())
fa.set_camera(*VIEWS["path"])
panel = None
if not args.headless:
    buttons = ("path", "pick", "drop", "top")
    panel = TransportPanel(plant, transport, args, buttons, lambda name: fa.set_camera(*VIEWS[name]))
    fa.hide_editor_windows(panel.window)


def tick(dt):
    events = plant.step(dt)
    for event in transport.step(plant, dt):                # the robot looks at the plant and moves on
        print(f"{event['time']:%H:%M:%S}  {event['robot_id']}  {event['what']:<9}  tote with {event['parts']} parts"
              + (f"   (tote {event['tote_no']})" if "tote_no" in event else ""), flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    robot_view.update(transport, dt)
    if client:
        client.update()                                    # a state message when something changed
    if panel:
        panel.update()


fa.run(tick, args, VIEWS)
if client:
    client.close()                                         # says OFFLINE
app.close()
