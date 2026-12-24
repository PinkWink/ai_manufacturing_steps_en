"""The paint booth: panels hang from an overhead rail, pass two spray guns and leave painted."""
from plant import process as pm

BOOTH_X0, BOOTH_X1, RAIL_Y = 11.5, 15.5, 1.0        # the booth along the rail
ENTER_X, LEAVE_X, SPRAY_X = 9.6, 19.6, 12.9         # where panels appear, disappear and get painted
PANEL_SPEED = 0.06                                  # m/s
LEAD_S = (SPRAY_X - ENTER_X) / PANEL_SPEED          # a panel enters this long before it is painted
PRIMER, PAINTED = (0.55, 0.56, 0.58), (0.93, 0.94, 0.95)


def views():
    return {"paint": ((13.5, -9.5, 4.2), (13.5, 1.0, 1.8)),               # the booth from the front
            "guns": ((SPRAY_X + 3.4, -3.4, 2.9), (SPRAY_X - 0.2, 0.9, 1.5)),  # through the glass, at the spray guns
            "exit": ((20.8, -3.8, 2.5), (17.2, 1.0, 1.7))}                # the painted panels as they leave


class Panel:
    """One outer panel with the marks of both paint defects."""

    def __init__(self, kit, path):
        self.group = kit.group(path)
        kit.cylinder(path + "/Hook", 0.012, 0.5, (0, 0, 0.85), color=(0.3, 0.3, 0.3))
        self.sheet = kit.box(path + "/Sheet", (0.75, 0.03, 1.2), color=PRIMER)
        self.sag = kit.group(path + "/Sag")                        # paint that ran down
        for j, (dx, h) in enumerate(((-0.2, 0.34), (-0.05, 0.5), (0.16, 0.28))):
            kit.box(path + f"/Sag/Run{j}", (0.05, 0.006, h), (dx, -0.018, -0.2 - h / 2 + 0.25), color=(0.56, 0.58, 0.62))
            kit.sphere(path + f"/Sag/Drop{j}", 0.035, (dx, -0.018, -0.2 - h + 0.25), color=(0.56, 0.58, 0.62),
                       scale=(1, 0.3, 1.3))
        self.pinhole = kit.group(path + "/Pinholes")               # tiny craters
        for j, (dx, dz) in enumerate(((-0.22, 0.3), (0.1, 0.38), (0.25, 0.05), (-0.08, -0.12), (0.18, -0.35), (-0.25, -0.3))):
            kit.sphere(path + f"/Pinholes/Hole{j}", 0.016, (dx, -0.017, dz), color=(0.1, 0.1, 0.1), scale=(1, 0.3, 1))
        self.group.show(False)
        self.no, self.x, self.defect = None, 0.0, None

    def look(self, painted, defect=None):
        self.sheet.color(PAINTED if painted else PRIMER)
        self.sag.show(painted and defect == "sag")
        self.pinhole.show(painted and defect == "pinhole")


class PaintBoothView:
    def __init__(self, kit, labels=None, booth_id="PB-01", pool=10):
        k, p = kit, "/World/" + booth_id.replace("-", "_")
        self.id, self.labels = booth_id, labels
        steel = k.material((0.6, 0.62, 0.65), rough=0.28, metal=0.9)
        frame = k.material((0.84, 0.86, 0.85), rough=0.32)
        glass = k.material((0.75, 0.9, 1.0), rough=0.1, opacity=0.16)
        cx, length = (BOOTH_X0 + BOOTH_X1) / 2, BOOTH_X1 - BOOTH_X0
        k.box(p + "/Rail", (LEAVE_X - ENTER_X + 0.6, 0.08, 0.08), ((ENTER_X + LEAVE_X) / 2, RAIL_Y, 3.0), mat=steel)
        for j, x in enumerate((ENTER_X - 0.2, BOOTH_X0 - 0.4, BOOTH_X1 + 0.4, LEAVE_X + 0.2)):
            k.box(p + f"/RailPost{j}", (0.1, 0.1, 3.0), (x, RAIL_Y + 1.6, 1.5), mat=steel)
            k.box(p + f"/RailArm{j}", (0.08, 1.6, 0.08), (x, RAIL_Y + 0.8, 3.0), mat=steel)
        k.box(p + "/Floor", (length, 3.0, 0.06), (cx, RAIL_Y, 0.03), mat=k.material((0.3, 0.32, 0.34), rough=0.7))
        k.box(p + "/Roof", (length, 3.0, 0.1), (cx, RAIL_Y, 3.35), mat=frame)
        k.box(p + "/BackWall", (length, 0.08, 3.3), (cx, RAIL_Y + 1.5, 1.7), mat=frame)
        k.box(p + "/FrontGlass", (length, 0.04, 3.3), (cx, RAIL_Y - 1.5, 1.7), mat=glass)
        for j, x in enumerate((BOOTH_X0, BOOTH_X1)):
            for s, y in enumerate((RAIL_Y - 1.5, RAIL_Y + 1.5)):
                k.box(p + f"/Corner{j}{s}", (0.12, 0.12, 3.3), (x, y, 1.7), mat=frame)
        k.box(p + "/ExhaustDuct", (0.7, 0.7, 1.4), (cx, RAIL_Y + 1.1, 4.1), mat=steel)
        self.guns, self.sprays = [], []
        mist = k.material((1.0, 1.0, 1.0), rough=1.0, opacity=0.14, emissive=(0.5, 0.5, 0.5))
        for j, dx in enumerate((-0.5, 0.5)):                       # two guns spray from the front
            k.box(p + f"/GunStand{j}", (0.1, 0.1, 1.6), (SPRAY_X + dx, RAIL_Y - 1.05, 0.8), mat=steel)
            k.cylinder(p + f"/Gun{j}", 0.05, 0.3, (SPRAY_X + dx, RAIL_Y - 0.9, 1.65), axis="Y", mat=steel)
            self.sprays.append(k.cone(p + f"/Spray{j}", 0.3, 0.7, (SPRAY_X + dx, RAIL_Y - 0.4, 1.65), mat=mist,
                                      rot=(90, 0, 0)))
        self.free = [Panel(k, p + f"/Panels/Panel{j:02d}") for j in range(pool)]
        self.flying, self.spawned = [], 0
        if labels:
            labels.add(booth_id, booth_id, (cx, RAIL_Y, 4.9), 20)
            labels.add(booth_id + "/result", "", (cx, RAIL_Y, 4.5), 16, (0.7, 1.0, 0.7))

    def update(self, plant, events, dt):
        paint = plant.paint
        # a panel has to enter LEAD_S before its turn at the guns
        number = max(self.spawned, paint["panel_no"]) + 1
        until_painted = paint["wait"] + (number - paint["panel_no"] - 1) * paint["takt_s"]
        if until_painted <= LEAD_S and self.free:
            panel = self.free.pop()
            panel.no, panel.x, panel.defect = number, SPRAY_X - until_painted * PANEL_SPEED, None
            panel.look(False)
            panel.group.show(True)
            self.flying.append(panel)
            self.spawned = number
        for e in events:
            if e["type"] == "paint":
                for panel in self.flying:
                    if panel.no == e["panel_no"]:
                        panel.defect = e["defect"]
                        panel.look(True, e["defect"])
                if self.labels:
                    text = "PASS" if e["defect"] == "none" else e["defect"].upper()
                    self.labels.set(self.id + "/result", f"panel {e['panel_no']}  {text}")
        spraying, left = False, []
        for panel in list(self.flying):
            panel.x += PANEL_SPEED * dt
            panel.group.pos(panel.x, RAIL_Y, 1.75)
            spraying = spraying or abs(panel.x - SPRAY_X) < 0.55
            if panel.x > LEAVE_X:
                panel.group.show(False)
                self.flying.remove(panel)
                self.free.append(panel)
                left.append(panel.no)
        for spray in self.sprays:
            spray.show(spraying)
        return left                                   # the numbers of the panels that reached the end of the rail (episode 38)
