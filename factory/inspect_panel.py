"""The panel of episode 38: the paint booth, the inspection cell and the verdicts of the networks (omni.ui)."""
import time

import numpy as np

from plant import process as pm

from .panels import CYAN, GRAY, GREEN, PAINT_TRY, RED, WHITE, _title

AMBER = 0xFF22AAFF


class InspectPanel:
    def __init__(self, plant, args, views, set_view, scratch):
        """scratch: a function; the next panel in the cell gets a scratch."""
        import omni.ui as ui
        self.plant = plant
        self.shown = None                       # the panel in the cell: dict(no, truth, at, verdict)
        self.counts = dict(inspected=0, bad=0, found=0, false_alarms=0, missed=0, wrong_name=0)
        self.window = ui.Window("Paint inspection VI-02", width=500, height=1000)
        big = {"font_size": 18}

        def row(text, buttons):
            with ui.HStack(height=28, spacing=4):
                ui.Label(text, width=60)
                for name, fn in buttons:
                    ui.Button(name, width=ui.Fraction(1), clicked_fn=lambda fn=fn: fn())

        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=5, height=0):
                    row("View", [(name.capitalize(), lambda n=name: set_view(n)) for name in views])
                    with ui.HStack(height=26, spacing=4):
                        ui.Label("Speed", width=60)
                        self.speed = ui.FloatSlider(min=1, max=20, step=1)
                        self.speed.model.set_value(args.speed)
                        self.speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for n in (1, 5, 10):
                            ui.Button(f"x{n}", width=44, clicked_fn=lambda n=n: self.speed.model.set_value(float(n)))
                    self.clock = ui.Label("", height=24, style={"color": CYAN, **big})
                    _title(ui, "Paint booth PB-01")
                    row("Try", [(name, lambda c=change: self._booth(c)) for name, change in PAINT_TRY] + [("Nominal", lambda: self._booth({}))])
                    with ui.HStack(height=22):
                        ui.Label("Setpoints", width=120)
                        self.setpoint = ui.Label("nominal")
                    _title(ui, "The cell VI-02")
                    row("Try", [("Scratch the next panel", scratch)])
                    self.provider = ui.ByteImageProvider()
                    with ui.HStack(height=266):
                        ui.Spacer(width=90)
                        ui.ImageWithProvider(self.provider, width=260, height=260)
                    self.rows = {}
                    for key, text in (("panel", "Panel"), ("truth", "The simulation made"), ("alarm", "Autoencoder"), ("cnn", "CNN")):
                        with ui.HStack(height=24):
                            ui.Label(text, width=170)
                            self.rows[key] = ui.Label("-", style=big)
                    _title(ui, "So far")
                    for key, text in (("inspected", "Inspected"), ("found", "Bad panels found"), ("false_alarms", "False alarms"),
                                      ("wrong_name", "Found, wrong name")):
                        with ui.HStack(height=22):
                            ui.Label(text, width=170)
                            self.rows[key] = ui.Label("0", style=big)

    def _booth(self, change):
        self.plant.paint["setpoint"].update({**pm.PAINT_NOMINAL, **change})

    def show(self, panel_no, truth, image):
        """A new panel is in the cell: its picture, and what the simulation made of it."""
        h, w = image.shape[:2]
        rgba = np.dstack([image, np.full((h, w), 255, np.uint8)])
        self.provider.set_bytes_data(rgba.flatten().tolist(), [w, h])
        self.shown = dict(no=panel_no, truth=truth, at=time.monotonic(), verdict=None)

    def verdict(self, v, truth):
        """The inspector answered for panel v["panel_no"]; truth is what the simulation made."""
        c = self.counts
        bad = truth != "good"
        c["inspected"] += 1
        c["bad"] += bad
        c["found"] += bad and v["alarm"]
        c["missed"] += bad and not v["alarm"]
        c["false_alarms"] += (not bad) and v["alarm"]
        c["wrong_name"] += bad and v["alarm"] and v["cnn"] != truth
        if self.shown and self.shown["no"] == v["panel_no"]:
            self.shown["verdict"] = v

    def update(self):
        plant, s, c = self.plant, self.shown, self.counts
        self.clock.text = f"Plant time  {plant.now:%H:%M:%S}"
        changed = [f"{k.split('_')[1] if k.startswith('booth') else k.split('_')[0]} {v:g}" for k, v in plant.paint["setpoint"].items() if v != pm.PAINT_NOMINAL[k]]
        self.setpoint.text = ",  ".join(changed) or "nominal"
        self.setpoint.style = {"color": AMBER if changed else WHITE}
        if s:
            self.rows["panel"].text = f"#{s['no']}"
            self.rows["truth"].text = s["truth"].upper()
            self.rows["truth"].style = {"font_size": 18, "color": GREEN if s["truth"] == "good" else RED}
            v = s["verdict"]
            if v:
                self.rows["alarm"].text = f"score {v['value']:.3f}" + ("   ALARM" if v["alarm"] else "   ok")
                self.rows["alarm"].style = {"font_size": 18, "color": RED if v["alarm"] else GREEN}
                self.rows["cnn"].text = v["cnn"]
                self.rows["cnn"].style = {"font_size": 18, "color": GREEN if v["cnn"] == "good" else RED}
            else:
                waiting = time.monotonic() - s["at"] > 2.0
                self.rows["alarm"].text = "no inspector: ./scripts/plant inspect" if waiting else "..."
                self.rows["alarm"].style = {"font_size": 18 if not waiting else 14, "color": GRAY}
                self.rows["cnn"].text = "-"
                self.rows["cnn"].style = {"font_size": 18, "color": GRAY}
        self.rows["inspected"].text = str(c["inspected"])
        self.rows["found"].text = f"{c['found']} of {c['bad']}"
        self.rows["false_alarms"].text = str(c["false_alarms"])
        self.rows["false_alarms"].style = {"font_size": 18, "color": RED if c["false_alarms"] else WHITE}
        self.rows["wrong_name"].text = str(c["wrong_name"])
