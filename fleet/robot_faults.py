"""Episode 25 - faults of the mobile robot.

Three things that happen to a robot on a shop floor, put into the robot of episode 19:

    blocked       something stands on the path: the robot stops on its edge until the way is free
    closed_edge   the map of the robot has lost an edge: orders that use it are rejected
    connection    the robot loses its connection to the broker for a while, and drives on

    faults = RobotFaults(transport, client)
    faults.step(plant.t)                      # every frame, before transport.step()
"""
from dataclasses import dataclass

from plant import layout
from .robot import OrderedTransport
from .robot_client import RobotClient


@dataclass
class RobotFault:
    name: str
    kind: str                   # blocked / closed_edge / connection
    start_s: float              # plant seconds after the start
    duration_s: float
    edge: tuple = None          # closed_edge: which edge

    def active(self, t_s):
        return self.start_s <= t_s < self.start_s + self.duration_s


ROBOT_FAULTS = (
    RobotFault("a pallet stands on the path", "blocked", 420.0, 90.0),
    RobotFault("the edge N3 -> N4 is missing in the map of the robot", "closed_edge", 900.0, 420.0, edge=("N3", "N4")),
    RobotFault("no radio in a corner of the hall", "connection", 1700.0, 120.0),
)


class FaultyTransport(OrderedTransport):
    """The transport model of episode 19 that can be held where it is."""
    blocked = False

    def step(self, plant, dt):
        if self.blocked and self.state == "driving":
            self._count_good_parts(plant)                 # the line runs on, only the robot stands
            return []
        return super().step(plant, dt)


class FaultyClient(RobotClient):
    """The MQTT client of the robot that can lose its connection without saying goodbye."""
    offline = False

    def drop(self):
        self.offline = True
        self.mqtt.loop_stop()
        self.mqtt.socket().close()                        # no DISCONNECT: the broker publishes the last will

    def restore(self):
        self.mqtt.reconnect()
        self.mqtt.loop_start()
        self.offline = False
        self._say("ONLINE")
        self._last = None                                 # a state message at once

    def update(self):
        if not self.offline:
            return super().update()
        self.robot.step()                                 # the robot keeps its order and drives on


class RobotFaults:
    def __init__(self, transport, client=None, faults=ROBOT_FAULTS, log=print):
        self.transport, self.client, self.faults, self.log = transport, client, list(faults), log
        self._on = set()

    def step(self, t_s):
        """Switch faults on and off at plant time t_s. Returns the names of the faults that are active."""
        for i, fault in enumerate(self.faults):
            wanted = fault.active(t_s)
            if wanted and fault.kind == "blocked" and i not in self._on and self.transport.state != "driving":
                continue                                  # the pallet is put down when the robot comes along
            if wanted and fault.kind == "closed_edge" and i not in self._on and (
                    self.transport.tasks or self.transport.state != "idle" or self.transport.node != layout.PARK_NODE):
                continue                                  # the map changes while the robot rests at Park, not under way
            if wanted != (i in self._on):
                (self._on.add if wanted else self._on.discard)(i)
                self.log(f"fault {'on ' if wanted else 'off'}: {fault.name}")
                self._switch(fault, wanted)
        return [self.faults[i].name for i in sorted(self._on)]

    def _switch(self, fault, on):
        if fault.kind == "blocked":
            self.transport.blocked = on
        elif fault.kind == "closed_edge":
            a, b = fault.edge
            ways = self.transport.graph.next[a]
            if on and b in ways:
                ways.remove(b)
            elif not on and b not in ways:
                ways.append(b)
        elif fault.kind == "connection" and self.client:
            self.client.drop() if on else self.client.restore()
