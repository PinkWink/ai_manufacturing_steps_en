"""A mobile robot that carries totes of good parts along a fixed path (episode 17).

Plain Python, no Isaac Sim. The path is a graph: nodes are places, edges say where the robot may drive.

    transport = Transport()
    events = transport.step(plant, dt)        # call it after plant.step(dt)

The robot does one job at a time: drive to Pick, load a tote, drive to Drop, unload, drive back to Park.
"""
import math
from collections import deque

from . import layout

LOAD_S = UNLOAD_S = 5.0        # seconds to take a tote on, and to put it down


class Graph:
    def __init__(self, nodes=layout.PATH_NODES, edges=layout.PATH_EDGES):
        self.xy = {name: (x, y) for name, (x, y, _) in nodes.items()}
        self.label = {name: what for name, (_, _, what) in nodes.items()}
        self.next = {name: [] for name in nodes}                  # node -> nodes an edge leads to
        for a, b in edges:
            self.next[a].append(b)

    def length(self, a, b):
        (x0, y0), (x1, y1) = self.xy[a], self.xy[b]
        return math.hypot(x1 - x0, y1 - y0)

    def route(self, start, goal):
        """The nodes from start to goal along the edges, fewest edges first. [] if there is no way."""
        came, todo = {start: None}, deque([start])
        while todo:
            node = todo.popleft()
            if node == goal:
                path = []
                while node is not None:
                    path.append(node)
                    node = came[node]
                return path[::-1]
            for after in self.next[node]:
                if after not in came:
                    came[after] = node
                    todo.append(after)
        return []


class Transport:
    """One robot, MR-01, and the totes at the end of the line."""

    def __init__(self, graph=None, robot_id="MR-01"):
        self.graph, self.id = graph or Graph(), robot_id
        self.node = layout.PARK_NODE              # the last node the robot reached
        self.target = None                        # the node it is driving to: with self.node, that is the edge
        self.along = 0.0                          # meters driven on that edge
        self.route = []                           # nodes still ahead
        self.tasks = []                           # what is left of the job
        self.state, self.wait = "idle", 0.0       # idle / driving / loading / unloading
        self.loaded = False
        self.tote_parts, self.full_totes = 0, 0   # good parts in the tote that is filling, full totes waiting at Pick
        self.delivered, self.distance = 0, 0.0
        self._seen = {}                           # parts on the belt, to notice the good ones that leave it

    # ---- where the robot is ---------------------------------------------------------
    @property
    def pose(self):
        """(x, y, yaw in degrees)"""
        x0, y0 = self.graph.xy[self.node]
        if self.target is None:
            return x0, y0, getattr(self, "_yaw", 0.0)
        x1, y1 = self.graph.xy[self.target]
        u = self.along / self.graph.length(self.node, self.target)
        self._yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, self._yaw

    @property
    def edge(self):
        return f"{self.node} -> {self.target}" if self.target else "-"

    # ---- one step -------------------------------------------------------------------
    def step(self, plant, dt):
        events = []
        self._count_good_parts(plant)
        if self.state == "idle" and self.full_totes and not self.tasks:
            self.call()
        left = dt
        while left > 1e-9 and (self.tasks or self.state != "idle"):
            left = self._work(left, plant, events)
        return events

    def call(self):
        """Start a job now (the panel can do that before a tote is full)."""
        if self.tasks or self.state != "idle":
            return False
        self.tasks = [("drive", layout.PICK_NODE), ("load", LOAD_S), ("drive", layout.DROP_NODE),
                      ("unload", UNLOAD_S), ("drive", layout.PARK_NODE)]
        return True

    def _count_good_parts(self, plant):
        now = {(p["machine_id"], p["shot_no"]): p for p in plant.parts}
        for key, part in self._seen.items():
            if key not in now and part["defect"] == "none" and part["x"] > layout.BELT_END_X - 0.5:
                self.tote_parts += 1                              # a good part dropped into the tote
                if self.tote_parts >= layout.TOTE_SIZE:
                    self.tote_parts, self.full_totes = 0, self.full_totes + 1
        self._seen = {key: dict(part) for key, part in now.items()}

    def _work(self, dt, plant, events):
        """Spend up to dt seconds on the current task. Returns the time that is left."""
        if self.state == "idle":
            kind, what = self.tasks[0]
            if kind == "drive":
                self.route = self.graph.route(self.node, what)[1:]
                self.state = "driving" if self.route else "idle"
                if not self.route:
                    self.tasks.pop(0)
            else:
                self.state, self.wait = ("loading" if kind == "load" else "unloading"), what
            return dt
        if self.state == "driving":
            if self.target is None:
                self.target, self.along = self.route.pop(0), 0.0
            length = self.graph.length(self.node, self.target)
            step = min(layout.ROBOT_SPEED * dt, length - self.along)
            self.along += step
            self.distance += step
            dt -= step / layout.ROBOT_SPEED
            if self.along >= length - 1e-9:                        # the node is reached
                self.pose                                         # keep the heading of this edge
                self.node, self.target = self.target, None
                if not self.route:
                    self.state = "idle"
                    self.tasks.pop(0)
            return dt
        used = min(dt, self.wait)                                 # loading or unloading
        self.wait -= used
        if self.wait <= 1e-9:
            if self.state == "loading":
                self.loaded = self.full_totes > 0 or self.tote_parts > 0
                parts = layout.TOTE_SIZE if self.full_totes else self.tote_parts
                if self.full_totes:
                    self.full_totes -= 1
                else:
                    self.tote_parts = 0                           # called early: it takes the tote as it is
                self.carried = parts
                events.append(dict(type="transport", time=plant.now, robot_id=self.id, what="picked", parts=parts))
            else:
                if self.loaded:
                    self.delivered += 1
                    events.append(dict(type="transport", time=plant.now, robot_id=self.id, what="delivered",
                                       parts=self.carried, tote_no=self.delivered))
                self.loaded = False
            self.state = "idle"
            self.tasks.pop(0)
        return dt - used
