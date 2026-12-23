"""An injection molding machine built from boxes and cylinders, and the part it makes.

The machine lies along +Y. The clamping unit (the mold) is at the front, toward the line at y = 0;
the injection unit (barrel, hopper, screw drive) is at the back. A take-out gantry lifts the
finished part out of the open mold and sets it down at y = 0.
"""
from plant import process as pm

Y_CLOSED, STROKE = 2.75, 0.60        # moving platen: closed position, travel when the mold opens (m)
MOLD_Z = 1.55                        # height of the mold center
SET_DOWN_Z = 0.83                    # where the take-out puts the part down
GREEN, AMBER, RED, DARK = (0.1, 0.85, 0.2), (1.0, 0.7, 0.05), (0.95, 0.1, 0.1), (0.12, 0.12, 0.12)
PART_COLOR = (0.93, 0.93, 0.90)


def views(x):
    """Camera views for the machine standing at x."""
    return {"machine": ((x - 4.6, -2.2, 3.9), (x + 0.3, 3.2, 1.4)),
            "mold": ((x - 2.9, 0.6, 2.5), (x + 0.1, 2.9, 1.5)),
            "part": ((x - 1.9, -1.9, 2.1), (x, 0.1, 0.85))}


class Part:
    """One molded part: the body, plus the marks of each defect that we switch on or off."""

    def __init__(self, kit, path):
        self.group = kit.group(path)
        self.body = kit.box(path + "/Body", (0.9, 0.5, 0.06), color=PART_COLOR)
        self.flow = kit.group(path + "/FlowMarks")                 # wavy streaks near the gate
        for j in range(5):
            kit.box(path + f"/FlowMarks/Streak{j}", (0.035, 0.44 - 0.03 * (j % 2), 0.004),
                    (-0.3 + j * 0.13, 0, 0.032), color=(0.3, 0.3, 0.28), rot=(0, 0, 14 - j * 4))
        self.sink = kit.group(path + "/SinkMarks")                 # shallow dents over thick sections
        for j, (dx, dy) in enumerate(((-0.18, 0.06), (0.2, -0.08))):
            kit.sphere(path + f"/SinkMarks/Dent{j}", 0.085, (dx, dy, 0.028), color=(0.28, 0.28, 0.26),
                       scale=(1, 0.8, 0.12))
        self.group.show(False)

    def set_defect(self, defect):
        self.flow.show(defect == "flow_mark")
        self.sink.show(defect == "sink_mark")
        if defect == "short_shot":                                 # the cavity was not filled: a shorter part
            self.body.scale(0.58, 0.5, 0.06)
            self.body.pos(-0.16, 0, 0)
        else:
            self.body.scale(0.9, 0.5, 0.06)
            self.body.pos(0, 0, 0)


class InjectionMachineView:
    """Draws one plant.sim.InjectionMachine at position x."""

    def __init__(self, kit, machine_id, x, labels=None, output_table=True):
        self.id, self.x, self.labels, self.output_table = machine_id, x, labels, output_table
        self.part = None
        self._last_phase = None
        self._build(kit, f"/World/{machine_id.replace('-', '_')}", output_table)
        if labels:
            labels.add(machine_id, machine_id, (x, 4.2, 4.05), 28)
            labels.add(machine_id + "/phase", "", (x, 4.2, 3.6), 22, (0.75, 1.0, 1.0))

    def _build(self, k, p, output_table):
        x = self.x
        steel = k.material((0.6, 0.62, 0.65), rough=0.28, metal=0.9)
        body = k.material((0.84, 0.86, 0.85), rough=0.32)
        accent = k.material((0.04, 0.27, 0.52), rough=0.35)
        dark = k.material((0.06, 0.065, 0.07), rough=0.5)
        yellow = k.material((0.95, 0.7, 0.04), rough=0.4)
        cabinet = k.material((0.78, 0.8, 0.8), rough=0.38)
        mold = k.material((0.75, 0.6, 0.35), rough=0.3, metal=0.9)
        chrome = k.material((0.8, 0.8, 0.82), rough=0.2, metal=1.0)
        # machine bed
        k.box(p + "/Bed", (1.7, 5.6, 0.9), (x, 4.3, 0.45), mat=body)
        k.box(p + "/Plinth", (1.76, 5.66, 0.22), (x, 4.3, 0.11), mat=accent)
        for j in range(5):
            k.box(p + f"/Door{j}", (0.02, 0.86, 0.5), (x - 0.86, 2.2 + j * 1.05, 0.5), mat=cabinet)
        # clamping unit: two fixed platens, four tie bars, the moving platen between them
        k.box(p + "/Clamp/EndPlaten", (1.5, 0.3, 1.3), (x, 1.75, MOLD_Z), mat=steel)
        k.box(p + "/Clamp/FixedPlaten", (1.5, 0.3, 1.3), (x, 3.53, MOLD_Z), mat=steel)
        k.box(p + "/Clamp/FixedMold", (1.05, 0.25, 0.8), (x, 3.25, MOLD_Z), mat=mold)
        self.platen = k.box(p + "/Clamp/MovingPlaten", (1.4, 0.25, 1.2), (x, Y_CLOSED - STROKE, MOLD_Z), mat=steel)
        self.mold = k.box(p + "/Clamp/MovingMold", (1.05, 0.25, 0.8), (x, Y_CLOSED - STROKE + 0.25, MOLD_Z), mat=mold)
        self.ram = k.cylinder(p + "/Clamp/Ram", 0.12, 0.6, (x, 2.0, MOLD_Z), axis="Y", mat=chrome)
        for j, (dx, z) in enumerate(((-0.6, 1.05), (0.6, 1.05), (-0.6, 2.05), (0.6, 2.05))):
            k.cylinder(p + f"/Clamp/TieBar{j}", 0.045, 1.8, (x + dx, 2.64, z), axis="Y", mat=chrome)
        # injection unit: heated barrel, hopper, and the screw drive that moves back and forth
        k.cylinder(p + "/Injection/Barrel", 0.17, 1.9, (x, 4.6, MOLD_Z), axis="Y", mat=steel)
        self.heaters = [k.cylinder(p + f"/Injection/Heater{j}", 0.2, 0.26, (x, 3.95 + j * 0.42, MOLD_Z), axis="Y",
                                   color=(0.85, 0.4, 0.12)) for j in range(4)]
        self.drive = k.box(p + "/Injection/ScrewDrive", (1.0, 1.3, 0.9), (x, 6.3, 1.5), mat=accent)
        k.cylinder(p + "/Injection/Hopper", 0.3, 0.42, (x, 5.35, 2.36), mat=chrome)
        k.cone(p + "/Injection/HopperCone", 0.3, 0.4, (x, 5.35, 1.95), mat=chrome, rot=(180, 0, 0))
        # operator panel and stack lamp
        k.box(p + "/Panel", (0.08, 0.7, 0.9), (x - 0.92, 4.5, MOLD_Z), mat=cabinet)
        k.box(p + "/PanelScreen", (0.02, 0.5, 0.35), (x - 0.97, 4.5, 1.7),
              mat=k.material((0.05, 0.2, 0.5), emissive=(0.1, 0.5, 1.2)))
        k.cylinder(p + "/LampPole", 0.03, 0.7, (x + 0.6, 3.53, 2.55), mat=steel)
        self.lamp = k.cylinder(p + "/Lamp", 0.07, 0.22, (x + 0.6, 3.53, 3.0), color=GREEN)
        # take-out gantry: two posts, a beam, a carriage on the beam and a vertical arm
        for j, y in enumerate((-0.75, 3.9)):
            k.box(p + f"/Takeout/Post{j}", (0.12, 0.12, 3.1), (x + 0.95, y, 1.55), mat=yellow)
        k.box(p + "/Takeout/Beam", (0.14, 4.9, 0.14), (x + 0.95, 1.57, 3.1), mat=yellow)
        self.carriage = k.box(p + "/Takeout/Carriage", (1.1, 0.22, 0.16), (x + 0.4, 2.95, 3.1), mat=yellow)
        self.arm = k.box(p + "/Takeout/Arm", (0.07, 0.07, 1.0), (x, 2.95, 3.2), mat=steel)
        if output_table:                                           # until the conveyor arrives in episode 5
            k.box(p + "/Table/Top", (1.3, 0.9, 0.05), (x, 0.0, SET_DOWN_Z - 0.055), mat=dark)
            for j, (dx, dy) in enumerate(((-0.58, -0.38), (0.58, -0.38), (-0.58, 0.38), (0.58, 0.38))):
                k.box(p + f"/Table/Leg{j}", (0.06, 0.06, 0.75), (x + dx, dy, 0.375), mat=steel)
        self.part = Part(k, p + "/Part")

    # ---- every frame ----------------------------------------------------------------
    def update(self, m):
        """m is the plant.sim.InjectionMachine this view shows."""
        x, phase, u = self.x, m.phase, m.phase_progress
        y = Y_CLOSED - STROKE * m.live["mold_opening_mm"] / 400.0
        self.platen.pos(x, y, MOLD_Z)
        self.mold.pos(x, y + 0.25, MOLD_Z)
        self.ram.pos(x, (1.9 + y) / 2, MOLD_Z)
        self.ram.scale(0.12, 0.12, max(y - 1.9, 0.01))
        self.drive.pos(x, 6.0 + 0.3 * m.live["screw_position_mm"] / 120.0, 1.5)
        self.lamp.color(GREEN if phase != "idle" else AMBER)
        hot = 1.0 if phase in ("inject", "hold") else 0.0
        for heater in self.heaters:
            heater.color((0.85 + 0.15 * hot, 0.4 - 0.15 * hot, 0.12))
        if phase != self._last_phase:
            if phase == "mold_open":                               # a new part shows up as the mold opens
                self.part.set_defect(m.shot.defect)
                self.part.group.pos(x, 3.06, MOLD_Z)
                self.part.group.rot(90, 0, 0)
                self.part.group.show(True)
            elif self._last_phase == "eject" and not self.output_table:
                self.part.group.show(False)                        # the conveyor has the part now
            self._last_phase = phase
        if phase == "eject":
            self._take_out(u)
        else:
            self.carriage.pos(x + 0.4, 2.95, 3.1)
            self.arm.pos(x, 2.95, 3.2)
        if self.labels:
            if phase == "idle":
                text = "stopped"
            else:
                text = f"{phase.replace('_', ' ')}   {m.t_phase:4.1f} / {m.durations[phase]:.1f} s"
            self.labels.set(self.id + "/phase", text)

    def _take_out(self, u):
        """u goes 0 -> 1 during the eject phase: down into the mold, up, across, down, release."""
        x = self.x
        if u < 0.15:                                               # arm comes down to the part
            y, z, tilt, held = 2.95, 3.2 - (3.2 - 2.1) * (u / 0.15), 90.0, False
        elif u < 0.35:                                             # lift the part out
            y, z, tilt, held = 2.95, 2.1 + (3.2 - 2.1) * ((u - 0.15) / 0.20), 90.0, True
        elif u < 0.70:                                             # travel to the set-down point, laying the part flat
            v = (u - 0.35) / 0.35
            y, z, tilt, held = 2.95 * (1 - v), 3.2, 90.0 * (1 - v), True
        elif u < 0.90:                                             # lower it
            v = (u - 0.70) / 0.20
            y, z, tilt, held = 0.0, 3.2 - (3.2 - (SET_DOWN_Z + 0.55)) * v, 0.0, True
        else:                                                      # release and go back up
            v = (u - 0.90) / 0.10
            y, z, tilt, held = 0.0, SET_DOWN_Z + 0.55 + (3.2 - SET_DOWN_Z - 0.55) * v, 0.0, False
        self.carriage.pos(x + 0.4, y, 3.1)
        self.arm.pos(x, y, z)
        if held:
            self.part.group.pos(x, y + (0.11 if tilt > 45 else 0.0), z - 0.55)
            self.part.group.rot(tilt, 0, 0)
        elif u >= 0.90:
            self.part.group.pos(x, 0.0, SET_DOWN_Z)
            self.part.group.rot(0, 0, 0)
