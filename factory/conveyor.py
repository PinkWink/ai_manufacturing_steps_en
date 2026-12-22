"""The conveyor that carries parts from the machines down the line, and the parts riding on it."""
import numpy as np

from plant import layout
from .injection import SET_DOWN_Z, Part

BELT_X0 = layout.MACHINE_X[layout.MACHINE_IDS[0]] - 1.6      # the belt starts a little before the first machine
BELT_X1 = layout.BELT_END_X + 0.3


class ConveyorView:
    """Draws the belt and every part in plant.parts."""

    def __init__(self, kit, pool=24):
        k, x0, x1 = kit, BELT_X0, BELT_X1
        steel = k.material((0.6, 0.62, 0.65), rough=0.28, metal=0.9)
        dark = k.material((0.06, 0.065, 0.07), rough=0.5)
        k.box("/World/Conveyor/Belt", (x1 - x0, 0.8, 0.06), ((x0 + x1) / 2, 0, SET_DOWN_Z - 0.06), mat=dark)
        for j, y in enumerate((-0.43, 0.43)):
            k.box(f"/World/Conveyor/Rail{j}", (x1 - x0, 0.06, 0.16), ((x0 + x1) / 2, y, SET_DOWN_Z - 0.07), mat=steel)
        for j, x in enumerate(np.arange(x0 + 0.3, x1, 1.9)):
            for s, y in enumerate((-0.4, 0.4)):
                k.box(f"/World/Conveyor/Leg{j}_{s}", (0.07, 0.07, 0.7), (x, y, 0.35), mat=steel)
        # thin stripes that move with the belt, so we can see it running
        self.stripes = [k.box(f"/World/Conveyor/Stripe{j}", (0.04, 0.74, 0.005), (x0, 0, SET_DOWN_Z - 0.028),
                              color=(0.22, 0.22, 0.24)) for j in range(24)]
        self.shift = 0.0
        # the box at the end of the line
        blue = k.material((0.1, 0.45, 0.8), rough=0.6)
        bx, sx, sy, sz = layout.BELT_END_X + 1.0, 1.3, 1.0, 0.6
        k.box("/World/GoodParts/Bottom", (sx, sy, 0.04), (bx, 0, 0.02), mat=blue)
        for j, (dx, dy, wx, wy) in enumerate(((0, -sy / 2, sx, 0.04), (0, sy / 2, sx, 0.04),
                                              (-sx / 2, 0, 0.04, sy), (sx / 2, 0, 0.04, sy))):
            k.box(f"/World/GoodParts/Wall{j}", (wx, wy, sz), (bx + dx, dy, sz / 2), mat=blue)
        # a pool of part models: parts come and go, prims are made once
        self.free = [Part(k, f"/World/Conveyor/Parts/Part{j:02d}") for j in range(pool)]
        self.shown = {}                                            # id of the part in the simulation -> Part

    def update(self, plant, dt):
        length = BELT_X1 - BELT_X0
        self.shift = (self.shift + layout.BELT_SPEED * dt) % (length / len(self.stripes))
        for j, stripe in enumerate(self.stripes):
            stripe.pos(BELT_X0 + self.shift + j * length / len(self.stripes), 0, SET_DOWN_Z - 0.028)
        alive = set()
        for part in plant.parts:
            key = (part["machine_id"], part["shot_no"])
            alive.add(key)
            view = self.shown.get(key)
            if view is None and self.free:
                view = self.shown[key] = self.free.pop()
                view.set_defect(part["defect"])
                view.group.rot(0, 0, 0)
                view.group.show(True)
            if view:
                view.group.pos(part["x"], 0.0, SET_DOWN_Z)
        for key in [k for k in self.shown if k not in alive]:      # the part left the belt
            view = self.shown.pop(key)
            view.group.show(False)
            self.free.append(view)
