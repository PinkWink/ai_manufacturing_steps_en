"""The visual inspection station: a camera over the belt, pass/fail lamps and the reject pusher."""
from pxr import Gf, UsdGeom

from plant import layout
from .injection import SET_DOWN_Z

GREEN, RED, DARK, ORANGE = (0.1, 0.85, 0.2), (0.95, 0.1, 0.1), (0.12, 0.12, 0.12), (1.0, 0.5, 0.05)
CAMERA_PATH = "/World/Inspection/Camera"


def views():
    x = layout.INSPECT_X
    return {"inspection": ((x + 3.7, -6.0, 4.6), (x + 0.4, 0.3, 0.9)),
            "part": ((x - 0.2, -1.7, 2.2), (x + 0.1, 0.0, 0.75)),                # the part under the camera, from close up
            "reject": ((layout.REJECT_X + 2.6, -5.2, 3.0), (layout.REJECT_X, -0.6, 0.7))}


class InspectionView:
    def __init__(self, kit, labels=None, station_id="VI-01"):
        k, x, p = kit, layout.INSPECT_X, "/World/Inspection"
        self.id, self.labels = station_id, labels
        yellow = k.material((0.95, 0.7, 0.04), rough=0.4)
        dark = k.material((0.06, 0.065, 0.07), rough=0.5)
        steel = k.material((0.6, 0.62, 0.65), rough=0.28, metal=0.9)
        cabinet = k.material((0.78, 0.8, 0.8), rough=0.38)
        for j, (dx, dy) in enumerate(((-0.7, -0.6), (0.7, -0.6), (-0.7, 0.6), (0.7, 0.6))):
            k.box(p + f"/Post{j}", (0.08, 0.08, 2.5), (x + dx, dy, 1.25), mat=yellow)
        k.box(p + "/Top", (1.6, 1.4, 0.08), (x, 0, 2.5), mat=yellow)
        k.box(p + "/CameraBody", (0.18, 0.18, 0.3), (x, 0, 2.3), mat=dark)
        k.cylinder(p + "/Lens", 0.06, 0.12, (x, 0, 2.1), mat=dark)
        for j, dx in enumerate((-0.45, 0.45)):                     # two light bars beside the lens
            k.box(p + f"/Light{j}", (0.08, 0.9, 0.05), (x + dx, 0, 2.0),
                  mat=k.material((1, 1, 1), emissive=(1.6, 1.6, 1.5)))
        self.lamp_pass = k.sphere(p + "/LampPass", 0.09, (x + 0.45, -0.62, 2.72), color=DARK)
        self.lamp_fail = k.sphere(p + "/LampFail", 0.09, (x + 0.75, -0.62, 2.72), color=DARK)
        k.box(p + "/Computer", (0.5, 0.4, 1.3), (x + 1.2, 1.1, 0.65), mat=cabinet)
        # the camera a vision model will look through later: it looks straight down at the belt
        camera = UsdGeom.Camera.Define(k.stage, CAMERA_PATH)
        camera.CreateFocalLengthAttr(16.0)
        camera.CreateClippingRangeAttr(Gf.Vec2f(0.05, 50.0))
        UsdGeom.Xformable(camera).AddTranslateOp().Set(Gf.Vec3d(x, 0, 1.9))
        # reject: a pusher shoves a failed part off the belt, down a chute into the red bin
        rx = layout.REJECT_X
        self.pusher = k.box("/World/Reject/Pusher", (0.5, 0.12, 0.2), (rx, 0.62, SET_DOWN_Z + 0.12), color=ORANGE)
        k.box("/World/Reject/Cylinder", (0.12, 0.7, 0.12), (rx, 1.05, SET_DOWN_Z + 0.12), mat=steel)
        k.box("/World/Reject/Chute", (1.1, 1.0, 0.04), (rx, -0.9, 0.6), mat=steel, rot=(28, 0, 0))
        red = k.material((0.75, 0.12, 0.1), rough=0.6)
        sx, sy, sz, by = 1.3, 0.9, 0.55, -1.9
        k.box("/World/Reject/Bin/Bottom", (sx, sy, 0.04), (rx, by, 0.02), mat=red)
        for j, (dx, dy, wx, wy) in enumerate(((0, -sy / 2, sx, 0.04), (0, sy / 2, sx, 0.04),
                                              (-sx / 2, 0, 0.04, sy), (sx / 2, 0, 0.04, sy))):
            k.box(f"/World/Reject/Bin/Wall{j}", (wx, wy, sz), (rx + dx, by + dy, sz / 2), mat=red)
        self.flash = self.push = 0.0
        self.failed = self.rejected = 0
        self.last = None
        if labels:
            labels.add(station_id, station_id, (x, 0, 3.25), 20)
            labels.add(station_id + "/result", "", (x, 0, 2.9), 16, (0.7, 1.0, 0.7))
            labels.add("reject", "", (rx, -1.9, 1.1), 15, (1.0, 0.5, 0.45))

    def update(self, plant, events, dt):
        for e in events:
            if e["type"] == "inspection":
                self.last, self.flash = e, 1.5
                self.failed += e["result"] == "fail"
        # the pusher fires when a failed part reaches it
        for part in plant.parts:
            if part["defect"] != "none" and part["inspected"] and layout.REJECT_X - part["x"] < 0.05 and self.push <= 0:
                self.push = 1.0
                self.rejected += 1
        self.flash = max(self.flash - dt, 0.0)
        self.push = max(self.push - dt, 0.0)
        result = self.last["result"] if self.last and self.flash > 0 else None
        self.lamp_pass.color(GREEN if result == "pass" else DARK)
        self.lamp_fail.color(RED if result == "fail" else DARK)
        stroke = 1.0 - abs(self.push - 0.5) * 2.0 if self.push > 0 else 0.0          # out and back in one second
        self.pusher.pos(layout.REJECT_X, 0.62 - 0.9 * stroke, SET_DOWN_Z + 0.12)
        if self.labels and self.last:
            e = self.last
            text = f"#{e['inspect_no']}  {e['machine_id']}  " + ("PASS" if e["result"] == "pass" else e["defect_type"].upper())
            self.labels.set(self.id + "/result", text)
            self.labels.set("reject", f"rejected: {self.rejected}")
