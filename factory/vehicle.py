"""The mobile robot MR-01, its path on the floor, the tote at the end of the line and the pallet of finished parts."""
import math

from plant import layout
from .app import abgr

CYAN, WHITE, PINK, AMBER, DARK = (0.2, 0.85, 0.95), (1, 1, 1), (0.93, 0.44, 0.67), (0.95, 0.62, 0.12), (0.08, 0.085, 0.09)
TOTE = (0.62, 0.42, 0.3)                      # size of a tote (m)
PICK_TABLE = (6.9, -1.02)                     # the tote that is filling stands here, beside the box of good parts
PALLET = (-15.4, -3.4)                        # finished totes are stacked here


def views():
    return {"path": ((-3.5, -22.0, 11.0), (-3.5, -0.2, 0.3)),
            "pick": ((11.2, -7.4, 3.6), (6.6, -2.2, 0.4)),
            "drop": ((-9.0, -9.0, 3.8), (-14.2, -3.6, 0.4)),
            "top": ((-3.5, -19.5, 15.5), (-3.5, -5.0, 0.0))}        # steep, from just below the roof       # steep, but below the roof


class MobileRobotView:
    def __init__(self, kit, labels, graph):
        k, self.labels, self.graph = kit, labels, graph
        p = "/World/Transport"
        for j, (a, b) in enumerate(layout.PATH_EDGES):            # the path: one thin stripe for each edge
            if (b, a) in layout.PATH_EDGES[:j]:
                continue                                          # the same stripe serves both directions
            (x0, y0), (x1, y1) = graph.xy[a], graph.xy[b]
            k.box(f"{p}/Path/Edge{j}", (math.hypot(x1 - x0, y1 - y0), 0.08, 0.004), ((x0 + x1) / 2, (y0 + y1) / 2, 0.004),
                  color=CYAN, rot=(0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0))))
        for name, (x, y) in graph.xy.items():
            what = graph.label[name]
            k.cylinder(f"{p}/Path/{name}", 0.24, 0.012, (x, y, 0.008), color=PINK if what else WHITE)
            labels.add("node/" + name, f"{name}  {what}".strip(), (x, y - 0.55, 0.25), 18, PINK if what else WHITE)
        steel = k.material((0.6, 0.62, 0.65), rough=0.3, metal=0.9)
        amber = k.material(AMBER, rough=0.6)
        # the stand at the end of the line with the tote that is filling
        px, py = PICK_TABLE
        k.box(f"{p}/Pick/Stand", (0.8, 0.6, 0.5), (px, py, 0.25), mat=steel)
        self.pick_tote = self._tote(k, f"{p}/Pick/Tote", amber)
        self.pick_tote.pos(px, py, 0.5)
        self.pick_parts = [k.box(f"{p}/Pick/Part{j}", (0.5, 0.32, 0.035), (px, py, 0.54 + 0.04 * j), color=(0.92, 0.92, 0.9))
                           for j in range(layout.TOTE_SIZE)]
        labels.add("pick", "", (px + 1.3, py, 1.1), 17, AMBER)
        # the pallet
        qx, qy = PALLET
        k.box(f"{p}/Drop/Pallet", (1.3, 1.1, 0.14), (qx, qy, 0.07), color=(0.55, 0.4, 0.25))
        self.stack = [self._tote(k, f"{p}/Drop/Tote{j}", amber) for j in range(8)]
        for j, tote in enumerate(self.stack):
            tote.pos(qx - 0.3 + 0.62 * (j % 2), qy, 0.14 + (TOTE[2] + 0.02) * (j // 2))
            tote.show(False)
        labels.add("drop", "", (qx, qy, 1.9), 17, AMBER)
        # the robot
        self.robot = k.group(f"{p}/MR_01")
        r = f"{p}/MR_01"
        k.box(r + "/Body", (0.95, 0.62, 0.22), (0, 0, 0.19), mat=k.material(DARK, rough=0.4))
        k.box(r + "/Top", (0.86, 0.56, 0.03), (0, 0, 0.315), mat=k.material((0.95, 0.8, 0.1), rough=0.5))
        k.cylinder(r + "/Lidar", 0.07, 0.07, (0.36, 0, 0.365), mat=steel)
        k.box(r + "/Front", (0.03, 0.5, 0.06), (0.48, 0, 0.2), color=CYAN)                    # the front light bar
        for j, (dx, dy) in enumerate(((0.3, 0.32), (0.3, -0.32), (-0.3, 0.32), (-0.3, -0.32))):
            k.cylinder(r + f"/Wheel{j}", 0.09, 0.05, (dx, dy, 0.09), axis="Y", color=(0.02, 0.02, 0.02))
        self.cargo = self._tote(k, r + "/Tote", amber)
        self.cargo.pos(0, 0, 0.33)
        self.cargo.show(False)
        sc = labels._sc                                           # a label that rides along with the robot
        with labels.view.scene:
            self._label_at = sc.Transform(transform=sc.Matrix44.get_translation_matrix(0, 0, 1.0))
            with self._label_at:
                with sc.Transform(look_at=sc.Transform.LookAt.CAMERA):
                    self._label = sc.Label("MR-01", size=20, color=abgr(CYAN), alignment=labels._ui.Alignment.CENTER)
        self.yaw = 0.0

    @staticmethod
    def _tote(k, path, mat):
        group = k.group(path)
        sx, sy, sz = TOTE
        k.box(path + "/Bottom", (sx, sy, 0.03), (0, 0, 0.015), mat=mat)
        for j, (dx, dy, wx, wy) in enumerate(((0, -sy / 2, sx, 0.03), (0, sy / 2, sx, 0.03), (-sx / 2, 0, 0.03, sy), (sx / 2, 0, 0.03, sy))):
            k.box(path + f"/Wall{j}", (wx, wy, sz), (dx, dy, sz / 2), mat=mat)
        return group

    def update(self, transport, dt, on_pallet=None):
        x, y, yaw = transport.pose
        turn = (yaw - self.yaw + 180.0) % 360.0 - 180.0           # turn on the spot, but not in one frame
        self.yaw += max(-240.0 * dt, min(240.0 * dt, turn)) if dt > 0 else turn
        self.robot.pos(x, y, 0.0)
        self.robot.rot(0, 0, self.yaw)
        self.cargo.show(transport.loaded)
        labels = self.labels
        self._label_at.transform = labels._sc.Matrix44.get_translation_matrix(x, y, 1.0)
        text = f"MR-01  {transport.state}"
        if self._label.text != text:
            self._label.text = text
        shown = layout.TOTE_SIZE if transport.full_totes else transport.tote_parts
        for j, part in enumerate(self.pick_parts):
            part.show(j < shown)
        labels.set("pick", f"tote {shown} / {layout.TOTE_SIZE}" + (f"   +{transport.full_totes - 1} full" if transport.full_totes > 1 else ""))
        for j, tote in enumerate(self.stack):
            tote.show(j < (transport.delivered % (len(self.stack) + 1) if on_pallet is None else on_pallet))
        labels.set("drop", f"delivered {transport.delivered}")
