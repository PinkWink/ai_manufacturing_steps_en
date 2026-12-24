"""Episode 32: the paint inspection cell. A closed box behind the paint booth: one painted panel, two lamps, one camera.

    cell = PaintInspectionCell(kit)
    what = cell.randomize(rng)             # a new panel: good, sag or pinhole; new light, backdrop and position
    image = cell.capture()                 # what the camera sees: a NumPy array, 256 x 256 x 3

The picture is rendered by Isaac Sim (RTX). The defects are drawn shapes on the panel: darker stripes for paint that
ran down (sag), small dark dots for craters (pinhole). Nothing here simulates wet paint.
"""
import math

from pxr import Gf, UsdGeom, UsdLux

from .collect import KINDS
from .paint import LEAVE_X, RAIL_Y

X, Y, Z = LEAVE_X + 3.0, RAIL_Y, 1.75            # the middle of the panel
HALF_W, DEPTH_FRONT, DEPTH_BACK, HEIGHT = 1.3, 3.1, 0.75, 3.0
CAMERA_DISTANCE, IMAGE_SIZE = 2.6, 256
LIGHT_BASE = 14000.0                              # intensity of one lamp at light = 1.0
PAINT = 0.80                                      # gray level of good paint
BACKDROPS = dict(dark=0.10, gray=0.30, light=0.55)
SUBFRAMES = 16                                    # frames the renderer gets for one picture
RUNS, HOLES = 3, 8


def views():
    return {"cell": ((X - 7.5, Y - 10.5, 5.0), (X - 2.2, Y - 0.5, 1.5)),              # the booth and the cell, from outside
            "inside": ((X - 1.05, Y - 2.9, 2.3), (X + 0.2, Y, 1.6)),                 # from behind the camera
            "camera": ((X, Y - CAMERA_DISTANCE, Z), (X, Y, Z))}                      # what the camera sees


class PaintInspectionCell:
    def __init__(self, kit, labels=None, cell_id="VI-02"):
        k, p = kit, "/World/" + cell_id.replace("-", "_")
        self.id, self.path, self.stage = cell_id, p, kit.stage
        wall = k.material((0.07, 0.07, 0.08), rough=0.9)                     # matte black inside: no reflections
        steel = k.material((0.6, 0.62, 0.65), rough=0.3, metal=0.9)
        y0, y1 = Y - DEPTH_FRONT, Y + DEPTH_BACK
        cy, depth = (y0 + y1) / 2, y1 - y0
        k.box(p + "/Floor", (2 * HALF_W, depth, 0.04), (X, cy, 0.02), mat=wall)
        k.box(p + "/Roof", (2 * HALF_W + 0.1, depth + 0.1, 0.06), (X, cy, HEIGHT), mat=wall)
        k.box(p + "/Right", (0.05, depth, HEIGHT), (X + HALF_W, cy, HEIGHT / 2), mat=wall)
        k.box(p + "/Back", (2 * HALF_W, 0.05, HEIGHT), (X, y1, HEIGHT / 2), mat=wall)
        self.doors = [k.box(p + "/Left", (0.05, depth, HEIGHT), (X - HALF_W, cy, HEIGHT / 2), mat=wall),
                      k.box(p + "/Front", (2 * HALF_W, 0.05, HEIGHT), (X, y0, HEIGHT / 2), mat=wall)]
        self.backdrop = k.box(p + "/Backdrop", (2 * HALF_W - 0.1, 0.03, HEIGHT - 0.1), (X, y1 - 0.06, HEIGHT / 2), color=(0.3, 0.3, 0.3))
        # the panel hangs from the roof; its marks are children, so they move with it
        self.panel = k.group(p + "/Panel", (X, Y, Z))
        k.cylinder(p + "/Panel/Hook", 0.012, HEIGHT - Z - 0.6, (0, 0, 0.6 + (HEIGHT - Z - 0.6) / 2), color=(0.3, 0.3, 0.3))
        self.sheet = k.box(p + "/Panel/Sheet", (0.75, 0.03, 1.2), color=(PAINT, PAINT, PAINT))
        self.runs = [(k.box(p + f"/Panel/Run{j}", (0.04, 0.006, 0.3), (0, -0.018, 0), color=(0.7, 0.7, 0.7)),
                      k.sphere(p + f"/Panel/Drop{j}", 0.03, (0, -0.018, 0), color=(0.7, 0.7, 0.7), scale=(1, 0.3, 1.3)))
                     for j in range(RUNS)]
        self.holes = [k.sphere(p + f"/Panel/Hole{j}", 0.01, (0, -0.016, 0), color=(0.2, 0.2, 0.2), scale=(1, 0.3, 1))
                      for j in range(HOLES)]
        # episode 36: a defect that the models of episodes 33 and 35 have never seen, a scratch
        self.scratches = [k.box(p + f"/Panel/Scratch{j}", (0.2, 0.004, 0.008), (0, -0.017, 0), color=(0.6, 0.6, 0.6)) for j in range(2)]
        # two lamps, left and right of the camera, turned toward the panel
        self.lamps = []
        for j, side in enumerate((-1, 1)):
            lamp = UsdLux.RectLight.Define(self.stage, p + f"/Lamp{j}")
            lamp.CreateWidthAttr(0.3)
            lamp.CreateHeightAttr(1.6)
            lamp.CreateIntensityAttr(LIGHT_BASE)
            xform = UsdGeom.Xformable(lamp)
            xform.AddTranslateOp().Set(Gf.Vec3d(X + 0.95 * side, Y - 2.2, Z))
            xform.AddRotateXYZOp().Set(Gf.Vec3f(90.0, 0.0, -23.0 * side))          # a rect light shines along -Z
            k.box(p + f"/LampStand{j}", (0.06, 0.06, Z + 0.8), (X + 1.05 * side, Y - 2.25, (Z + 0.8) / 2), mat=steel)
            self.lamps.append(lamp)
        k.box(p + "/CameraStand", (0.08, 0.08, Z - 0.1), (X, Y - CAMERA_DISTANCE - 0.12, (Z - 0.1) / 2), mat=steel)
        k.box(p + "/CameraBody", (0.14, 0.2, 0.12), (X, Y - CAMERA_DISTANCE - 0.12, Z), color=(0.1, 0.1, 0.1))
        camera = UsdGeom.Camera.Define(self.stage, p + "/Camera")
        camera.CreateFocalLengthAttr(36.0)
        camera.CreateHorizontalApertureAttr(20.0)
        camera.CreateVerticalApertureAttr(20.0)
        camera.CreateClippingRangeAttr(Gf.Vec2f(0.05, 50.0))
        xform = UsdGeom.Xformable(camera)
        self._camera_at = xform.AddTranslateOp()
        self._camera_at.Set(Gf.Vec3d(X, Y - CAMERA_DISTANCE, Z))
        xform.AddRotateXYZOp().Set(Gf.Vec3f(90.0, 0.0, 0.0))                       # a camera looks along -Z: turn it to +Y
        if labels:
            labels.add(cell_id, cell_id + "  paint inspection", (X, Y - 1.2, HEIGHT + 0.5), 20)
        self._annotator = None
        self.state = dict(kind="good", light=1.0, balance=1.0, backdrop="gray", shift_x=0.0, shift_z=0.0, angle=0.0, marks=0)
        self.show("good", marks=[])
        self.set_light(1.0)

    # ---- what the operator can change ----------------------------------------------------
    def open(self, on=True):
        """Take away the front and the left wall, to look inside. Light of the hall comes in."""
        for door in self.doors:
            door.show(not on)

    def set_light(self, light, balance=1.0):
        """light: 1.0 is the normal brightness. balance: above 1 the left lamp is the stronger one."""
        self.state.update(light=round(light, 3), balance=round(balance, 3))
        for lamp, share in zip(self.lamps, (balance, 2.0 - balance)):
            lamp.GetIntensityAttr().Set(float(LIGHT_BASE * light * share))

    def set_backdrop(self, name):
        tone = BACKDROPS[name]
        self.state["backdrop"] = name
        self.backdrop.color((tone, tone, tone))

    def show(self, kind, marks, tone=PAINT, shift=(0.0, 0.0), angle=0.0):
        """Put one panel in front of the camera. marks: sag -> [(x, top, width, length, shade)], pinhole -> [(x, z, radius, shade)],
        scratch -> [(x, z, length, width, turned, shade)]"""
        self.panel.pos(X + shift[0], Y, Z + shift[1])
        self.panel.rot(0.0, angle, 0.0)
        self.sheet.color((tone, tone, tone * 1.01))
        for j, (run, drop) in enumerate(self.runs):
            on = kind == "sag" and j < len(marks)
            run.show(on)
            drop.show(on)
            if on:
                x, top, width, length, shade = marks[j]
                color = (tone * shade,) * 3
                run.scale(width, 0.006, length)
                run.pos(x, -0.018, top - length / 2)
                run.color(color)
                drop.scale(width * 0.75, 0.01, width)
                drop.pos(x, -0.018, top - length)
                drop.color(color)
        for j, hole in enumerate(self.holes):
            on = kind == "pinhole" and j < len(marks)
            hole.show(on)
            if on:
                x, z, radius, shade = marks[j]
                hole.scale(radius, radius * 0.3, radius)
                hole.pos(x, -0.016, z)
                hole.color((shade,) * 3)
        for j, scratch in enumerate(self.scratches):
            on = kind == "scratch" and j < len(marks)
            scratch.show(on)
            if on:
                x, z, length, width, turned, shade = marks[j]
                scratch.scale(length, 0.004, width)
                scratch.pos(x, -0.017, z)
                scratch.rot(0.0, turned, 0.0)
                scratch.color((tone * shade,) * 3)
        self.state.update(kind=kind, marks=len(marks), shift_x=round(shift[0], 3), shift_z=round(shift[1], 3), angle=round(angle, 2))

    def new_panel(self, rng, kind, swing=1.0):
        """Another panel of this kind: new marks, a slightly different tone and position. rng: a NumPy Generator.
        swing: 1.0 is a panel that hangs almost still; 3.0 moves and turns three times as far."""
        marks = []
        if kind == "sag":
            marks = [(rng.uniform(-0.3, 0.3), rng.uniform(-0.1, 0.5), rng.uniform(0.02, 0.05), rng.uniform(0.10, 0.45), rng.uniform(0.86, 0.94))
                     for _ in range(rng.integers(1, RUNS + 1))]
        elif kind == "pinhole":
            marks = [(rng.uniform(-0.33, 0.33), rng.uniform(-0.55, 0.55), rng.uniform(0.006, 0.014), rng.uniform(0.15, 0.35))
                     for _ in range(rng.integers(2, HOLES + 1))]
        elif kind == "scratch":
            marks = [(rng.uniform(-0.2, 0.2), rng.uniform(-0.4, 0.4), rng.uniform(0.12, 0.35), rng.uniform(0.006, 0.011), rng.uniform(-80, 80), rng.uniform(0.6, 0.8))
                     for _ in range(rng.integers(1, 3))]
        self.show(kind, marks, tone=PAINT * rng.uniform(0.97, 1.03), shift=(rng.uniform(-0.04, 0.04) * swing, rng.uniform(-0.04, 0.04) * swing),
                  angle=rng.uniform(-2.5, 2.5) * swing)

    def randomize(self, rng, kind=None, share_good=0.6, swing=1.0, defects=KINDS[1:]):
        """A new panel under new light, in front of a new backdrop. Returns what was chosen: the row for labels.csv."""
        if kind is None:
            kind = "good" if rng.random() < share_good else str(rng.choice(list(defects)))
        self.new_panel(rng, kind, swing)
        self.set_light(rng.uniform(0.6, 1.4), rng.uniform(0.75, 1.25))
        self.set_backdrop(str(rng.choice(list(BACKDROPS))))
        return dict(self.state)

    # ---- the camera --------------------------------------------------------------------
    def capture(self, subframes=SUBFRAMES):
        """Render the view of the camera and return it: a uint8 array, IMAGE_SIZE x IMAGE_SIZE x 3 (red, green, blue)."""
        import numpy as np
        import omni.replicator.core as rep
        if self._annotator is None:
            product = rep.create.render_product(self.path + "/Camera", (IMAGE_SIZE, IMAGE_SIZE))
            self._annotator = rep.AnnotatorRegistry.get_annotator("rgb")
            self._annotator.attach([product])
            rep.orchestrator.step(rt_subframes=SUBFRAMES, delta_time=0.0)          # the first picture after start is not ready
        # The real-time renderer blends each frame with the frames before it. Without the next three lines a faint
        # ghost of the last panel stays in the picture, and a model could learn from the ghost. Looking somewhere
        # else for a moment makes the renderer drop what it remembers.
        self._camera_at.Set(Gf.Vec3d(X + 30.0, Y - CAMERA_DISTANCE, Z))
        rep.orchestrator.step(rt_subframes=2, delta_time=0.0)
        self._camera_at.Set(Gf.Vec3d(X, Y - CAMERA_DISTANCE, Z))
        rep.orchestrator.step(rt_subframes=subframes, delta_time=0.0)
        return np.asarray(self._annotator.get_data())[:, :, :3].copy()
