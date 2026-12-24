"""The panel of episode 42: the whole factory on one page (omni.ui)."""
import time

import numpy as np

from plant import process as pm

from .panels import CYAN, GRAY, GREEN, MACHINE_TRY, PAINT_TRY, PUMP_TRY, RED, WHITE, _title

AMBER = 0xFF22AAFF


class FactoryPanel:
    def __init__(self, plant, transport, risk, args, views, set_view, scratch):
        import omni.ui as ui
        self.plant, self.transport, self.risk = plant, transport, risk
        self.shown = None                       # the panel in the paint inspection cell: dict(no, truth, verdict)
        self.heard = dict(predictor=0.0, inspector=0.0, fleet=0.0)        # when each helper was last heard
        self.orders = 0
        self.window = ui.Window("The whole factory", width=500, height=1000)
        big = {"font_size": 18}

        def row(text, buttons):
            with ui.HStack(height=28, spacing=4):
                ui.Label(text, width=60)
                for name, fn in buttons:
                    ui.Button(name, width=ui.Fraction(1), clicked_fn=lambda fn=fn: fn())

        def value(key, text, width=170):
            with ui.HStack(height=22):
                ui.Label(text, width=width)
                self.rows[key] = ui.Label("-", style=big)

        self.rows = {}
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=4, height=0):
                    row("View", [(name.capitalize(), lambda n=name: set_view(n)) for name in views])
                    with ui.HStack(height=26, spacing=4):
                        ui.Label("Speed", width=60)
                        self.speed = ui.FloatSlider(min=1, max=20, step=1)
                        self.speed.model.set_value(args.speed)
                        self.speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for n in (1, 5, 10):
                            ui.Button(f"x{n}", width=44, clicked_fn=lambda n=n: self.speed.model.set_value(float(n)))
                    self.clock = ui.Label("", height=24, style={"color": CYAN, **big})
                    _title(ui, "Programs outside Isaac Sim")
                    for key, text in (("predictor", "Predictor (episode 31)"), ("fleet", "Fleet control (episode 20)"), ("inspector", "Inspector (episode 38)")):
                        value(key, text, 230)
                    _title(ui, "Injection line")
                    value("shots", "Shots / bad parts")
                    for m in plant.machines:
                        value("risk/" + m.id, m.id + ": predicted")
                    row("Try", [(f"{mid}: {name.lower()}", lambda m=mid, c=change: plant.machine(m).setpoint.update(c)) for mid, name, change in MACHINE_TRY]
                        + [("Nominal", self._line_nominal)])
                    _title(ui, "Mobile robot MR-01")
                    value("robot", "State")
                    _title(ui, "Hydraulic unit HU-01")
                    value("rms", "Vibration RMS")
                    row("Try", [(name, lambda a=age: self._pump(a)) for name, age in PUMP_TRY[:2]])
                    _title(ui, "Paint booth and inspection")
                    row("Try", [(name, lambda c=change: self._booth(c)) for name, change in PAINT_TRY[:1]]
                        + [("Scratch", scratch), ("Nominal", lambda: self._booth({}))])
                    self.provider = ui.ByteImageProvider()
                    with ui.HStack(height=124, spacing=10):
                        ui.ImageWithProvider(self.provider, width=120, height=120)
                        with ui.VStack(spacing=4):
                            ui.Spacer(height=18)
                            for key in ("panel", "truth", "verdict"):
                                self.rows[key] = ui.Label("-", height=24, style=big)

    def _line_nominal(self):
        for m in self.plant.machines:
            m.setpoint.update(pm.INJ_NOMINAL)

    def _pump(self, age_h):
        self.plant.pump.age_h = age_h
        self.plant._vib_wait = 0.0

    def _booth(self, change):
        self.plant.paint["setpoint"].update({**pm.PAINT_NOMINAL, **change})

    def show(self, panel_no, truth, image):
        h, w = image.shape[:2]
        rgba = np.dstack([image, np.full((h, w), 255, np.uint8)])
        self.provider.set_bytes_data(rgba.flatten().tolist(), [w, h])
        self.shown = dict(no=panel_no, truth=truth, verdict=None)

    def verdict(self, v):
        self.heard["inspector"] = time.monotonic()
        if self.shown and self.shown["no"] == v["panel_no"]:
            self.shown["verdict"] = v

    def update(self, order_id=None):
        plant, t, now = self.plant, self.transport, time.monotonic()
        self.clock.text = f"Plant time  {plant.now:%H:%M:%S}"
        if order_id:
            self.heard["fleet"] = now
        shots = sum(m.cycle_count for m in plant.machines)
        self.rows["shots"].text = f"{shots} / {shots - sum(m.good_count for m in plant.machines)}"
        for m in plant.machines:
            p = self.risk.latest(m.id, m.last_shot.shot_no if m.last_shot else 0)
            label = self.rows["risk/" + m.id]
            if p:
                self.heard["predictor"] = now
                label.text = f"#{p['shot_no']}  risk {p['value']:.2f}" + ("   ALARM" if p["alarm"] else "")
                label.style = {"font_size": 18, "color": RED if p["alarm"] else GREEN}
            else:
                label.text, label.style = "-", {"font_size": 18, "color": GRAY}
        for key, quiet_s in (("predictor", 20.0), ("inspector", 30.0), ("fleet", 120.0)):      # the robot rests between totes
            on = now - self.heard[key] < quiet_s and self.heard[key] > 0
            self.rows[key].text = "running" if on else "not heard"
            self.rows[key].style = {"font_size": 18, "color": GREEN if on else GRAY}
        self.rows["robot"].text = t.state + (f"   {t.edge}" if t.target else f"   at {t.node}") + f"   ·   {t.delivered} totes delivered"
        self.rows["robot"].style = {"font_size": 18, "color": GREEN if t.state == "driving" else WHITE}
        rms = plant.pump_live.get("vibration_rms_g", 0.0)
        self.rows["rms"].text = f"{rms:.2f} g"
        self.rows["rms"].style = {"font_size": 18, "color": GREEN if rms < pm.PUMP_RMS_WARN else AMBER if rms < pm.PUMP_RMS_ALARM else RED}
        s = self.shown
        if s:
            self.rows["panel"].text = f"panel {s['no']}"
            self.rows["truth"].text = f"the simulation made: {s['truth']}"
            v = s["verdict"]
            self.rows["verdict"].text = "the model says: " + ((("ALARM   " + v["cnn"]) if v["alarm"] else "ok") if v else "-")
            self.rows["verdict"].style = {"font_size": 18, "color": (RED if v["alarm"] else GREEN) if v else GRAY}
