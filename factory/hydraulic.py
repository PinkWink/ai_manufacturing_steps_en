"""The hydraulic unit: an oil tank, a motor and a pump that feed all injection machines."""
from plant import layout, process as pm

POS = (layout.MACHINE_X[layout.MACHINE_IDS[0]] - 3.0, 5.4)       # left of the first machine
GREEN, AMBER, RED = (0.1, 0.85, 0.2), (1.0, 0.7, 0.05), (0.95, 0.1, 0.1)


def views():
    x, y = POS
    return {"hydraulic": ((x - 3.2, y - 4.0, 2.6), (x + 0.6, y + 0.4, 0.9))}


class HydraulicUnitView:
    def __init__(self, kit, labels=None, unit_id="HU-01"):
        k, (x, y), p = kit, POS, "/World/" + unit_id.replace("-", "_")
        self.id, self.labels = unit_id, labels
        steel = k.material((0.6, 0.62, 0.65), rough=0.28, metal=0.9)
        tank = k.material((0.12, 0.3, 0.2), rough=0.4)
        motor = k.material((0.04, 0.27, 0.52), rough=0.35)
        pipe = k.material((0.75, 0.75, 0.78), rough=0.25, metal=1.0)
        k.box(p + "/Tank", (1.7, 1.1, 0.9), (x, y, 0.55), mat=tank)
        for j, (dx, dy) in enumerate(((-0.75, -0.45), (0.75, -0.45), (-0.75, 0.45), (0.75, 0.45))):
            k.box(p + f"/Foot{j}", (0.1, 0.1, 0.1), (x + dx, y + dy, 0.05), mat=steel)
        k.cylinder(p + "/Motor", 0.26, 0.75, (x - 0.3, y, 1.3), axis="X", mat=motor)
        for j in range(5):                                         # cooling fins
            k.cylinder(p + f"/MotorFin{j}", 0.285, 0.03, (x - 0.55 + j * 0.12, y, 1.3), axis="X", mat=motor)
        k.cylinder(p + "/Coupling", 0.1, 0.18, (x + 0.16, y, 1.3), axis="X", mat=steel)
        self.pump = k.cylinder(p + "/Pump", 0.2, 0.4, (x + 0.45, y, 1.3), axis="X", mat=steel)
        self.bearing = k.sphere(p + "/BearingSensor", 0.06, (x + 0.16, y, 1.45), color=GREEN)   # vibration pickup
        k.cylinder(p + "/Gauge", 0.11, 0.05, (x + 0.45, y - 0.24, 1.55), axis="Y", color=(0.95, 0.95, 0.95))
        k.box(p + "/Cooler", (0.5, 0.25, 0.5), (x - 0.5, y + 0.7, 0.5), mat=steel)
        # pressure line along the back of the machines, with a drop to each one
        back_y, z = 7.45, 0.35
        last = layout.MACHINE_X[layout.MACHINE_IDS[-1]]
        k.cylinder(p + "/Line/Up", 0.04, back_y - y, (x + 0.75, (y + back_y) / 2, z), axis="Y", mat=pipe)
        k.cylinder(p + "/Line/Main", 0.04, last - x - 0.75, ((x + 0.75 + last) / 2, back_y, z), axis="X", mat=pipe)
        for m, mx in layout.MACHINE_X.items():
            k.cylinder(p + f"/Line/Drop_{m.replace('-', '_')}", 0.035, 0.5, (mx, back_y - 0.25, z), axis="Y", mat=pipe)
        if labels:
            labels.add(unit_id, unit_id, (x, y, 2.35), 20)
            labels.add(unit_id + "/values", "", (x, y, 2.0), 15, (0.6, 0.95, 1.0))

    def update(self, plant):
        live = plant.pump_live
        if not live:
            return
        rms = live.get("vibration_rms_g", 0.0)
        self.bearing.color(GREEN if rms < pm.PUMP_RMS_WARN else AMBER if rms < pm.PUMP_RMS_ALARM else RED)
        if self.labels:
            self.labels.set(self.id + "/values", f"{live['pressure_mpa']:.1f} MPa   {live['oil_temp_c']:.0f} degC   "
                                                 f"{live['motor_current_a']:.1f} A   {rms:.2f} g")
