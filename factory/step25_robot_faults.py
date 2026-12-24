"""Episode 25 - mobile robot faults: the line of episode 20, and three things that happen to the robot.

Run:  ./scripts/plant up mqtt
      ./scripts/plant step 25 --speed 10
      ./scripts/plant vda log &             (in a second terminal)
      ./scripts/plant fleet
"""
import math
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
from fleet.robot import OrderRobot  # noqa: E402
from fleet.robot_faults import FaultyClient, FaultyTransport, RobotFaults  # noqa: E402
from fleet.station_server import StationServer  # noqa: E402
from fleet.stations import PALLET_SIZE, Stations  # noqa: E402
from plant import layout  # noqa: E402
from plant.sim import Plant  # noqa: E402

# the robot of episode 19, and two stations that tell the fleet control what they need
plant = Plant(machines=3, conveyor=True, inspection=True, paint=False, hydraulic=True)
transport = FaultyTransport()                              # the robot of episode 19 that can be blocked
robot = OrderRobot(transport)                              # takes orders, reports their progress
stations = Stations(transport)                              # ToteReady at Pick, PalletFree at Drop
server = StationServer(plant, stations)                    # the server of episode 12, plus those two signals
server.start()
print(f"OPC UA server at {server.endpoint}", flush=True)
try:
    client = FaultyClient(transport, robot)                # its client can lose the connection
    print(f"VDA 5050 {vda.VERSION}: waiting for orders on {vda.topic(transport.id, 'order')}", flush=True)
except OSError:
    client = None
    print("no MQTT broker at 127.0.0.1:1883 - start it first: ./scripts/plant up mqtt", flush=True)
faults = RobotFaults(transport, client, log=lambda text: print(f"{plant.now:%H:%M:%S}  {text}", flush=True))

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
machine_views = [InjectionMachineView(kit, m.id, layout.MACHINE_X[m.id], labels, output_table=False)
                 for m in plant.machines]
conveyor = ConveyorView(kit)
pump_view = hydraulic.HydraulicUnitView(kit, labels)
inspection_view = inspection.InspectionView(kit, labels)
robot_view = vehicle.MobileRobotView(kit, labels, transport.graph)
obstacle = kit.group("/World/Transport/Obstacle")
kit.box("/World/Transport/Obstacle/Pallet", (0.5, 1.0, 0.14), (0, 0, 0.07), color=(0.55, 0.4, 0.25))
kit.box("/World/Transport/Obstacle/Crate", (0.45, 0.9, 0.5), (0, 0, 0.39), color=(0.75, 0.25, 0.2))
obstacle.show(False)
VIEWS.update(views(layout.MACHINE_X["IMM-02"]))
VIEWS.update(hydraulic.views())
VIEWS.update(inspection.views())
VIEWS.update(vehicle.views())
fa.set_camera(*VIEWS["path"])
panel = None
if not args.headless:
    buttons = ("path", "pick", "drop", "top")
    panel = TransportPanel(plant, transport, args, buttons, lambda name: fa.set_camera(*VIEWS[name]),
                           tries=[("Take the tote away", stations.take_tote), ("New pallet", stations.new_pallet)])
    fa.hide_editor_windows(panel.window)


def tick(dt):
    events = plant.step(dt)
    faults.step(plant.t)                                   # three faults, at fixed plant times
    if not stations.pallet_free:
        stations.new_pallet()                              # a forklift takes a full pallet away at once: today is about the robot
    for event in transport.step(plant, dt):
        print(f"{event['time']:%H:%M:%S}  {event['robot_id']}  {event['what']:<9}  tote with {event['parts']} parts"
              + (f"   (tote {event['tote_no']}, {stations.on_pallet} of {PALLET_SIZE} on the pallet)" if "tote_no" in event else ""), flush=True)
    for view, machine in zip(machine_views, plant.machines):
        view.update(machine)
    conveyor.update(plant, dt)
    pump_view.update(plant)
    inspection_view.update(plant, events, dt)
    robot_view.update(transport, dt, stations.on_pallet)
    x, y, yaw = transport.pose                             # the pallet on the path: shown in front of the robot
    obstacle.pos(x + 1.1 * math.cos(math.radians(yaw)), y + 1.1 * math.sin(math.radians(yaw)), 0.0)
    obstacle.show(transport.blocked)
    if client:
        client.update()                                    # orders in, the robot one step on, state out
    server.publish(events)                                 # the values of the plant and the two station signals
    if panel:
        panel.update()


try:
    fa.run(tick, args, VIEWS)
finally:
    server.stop()
if client:
    client.close()                                         # says OFFLINE
app.close()
