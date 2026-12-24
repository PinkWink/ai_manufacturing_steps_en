"""The control panel windows next to the viewport (omni.ui)."""
from plant import process as pm

WHITE, GRAY, CYAN, GREEN, RED = 0xFFFFFFFF, 0xFFAAAAAA, 0xFFFFDD66, 0xFF66DD66, 0xFF5555FF      # 0xAABBGGRR
INJ_LABEL = dict(mold_temp_c="Mold temperature", melt_temp_c="Melt temperature",
                 inj_pressure_mpa="Injection pressure", hold_pressure_mpa="Holding pressure",
                 hold_time_s="Holding time", cooling_time_s="Cooling time")
LIVE_ROWS = (("mold_temp_c", "Mold temperature", "degC"), ("melt_temp_c", "Melt temperature", "degC"),
             ("pressure_mpa", "Pressure", "MPa"), ("screw_position_mm", "Screw position", "mm"),
             ("mold_opening_mm", "Mold opening", "mm"))
DEFECT_TEXT = dict(none="GOOD", flow_mark="FLOW MARK", sink_mark="SINK MARK", short_shot="SHORT SHOT")


# conditions worth trying: name on the button -> setpoints that differ from nominal
TRY = (("Short cooling", dict(cooling_time_s=22.0)),
       ("Cold mold", dict(mold_temp_c=52.0)),
       ("Low pressure", dict(inj_pressure_mpa=76.0, melt_temp_c=216.0)))


class InjectionPanel:
    """Shows one machine: phase, live values, setpoint sliders and the last shots."""

    def __init__(self, machine, args, views=None, set_view=None):
        import omni.ui as ui
        self.ui, self.m, self.args = ui, machine, args
        self.history = []
        self._seen_shot = 0
        big = {"font_size": 20}
        self.window = ui.Window(f"Injection machine {machine.id}", width=500, height=1000)
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=6, height=0):
                    if views:
                        with ui.HStack(height=28, spacing=4):
                            ui.Label("View", width=60)
                            for name in views:
                                ui.Button(name.capitalize(), clicked_fn=lambda n=name: set_view(n))
                    self._title("Cycle")
                    with ui.HStack(height=26):
                        ui.Label("Phase", width=170)
                        self.phase = ui.Label("", style={"color": CYAN, **big})
                    self.progress = ui.ProgressBar(height=18)
                    with ui.HStack(height=26):
                        ui.Label("Speed", width=170)
                        speed = ui.FloatSlider(min=1, max=20, step=1)
                        speed.model.set_value(args.speed)
                        speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for times in (1, 5, 10):
                            ui.Button(f"x{times}", width=44, clicked_fn=lambda v=times: speed.model.set_value(float(v)))
                        self.run_button = ui.Button("Stop", width=70, clicked_fn=self._toggle)
                    self._title("Live values")
                    self.live = {}
                    for key, text, unit in LIVE_ROWS:
                        with ui.HStack(height=24):
                            ui.Label(text, width=170)
                            self.live[key] = ui.Label("", width=90, style=big)
                            ui.Label(unit, style={"color": GRAY})
                    self._title("Setpoints")
                    self.sliders = {}
                    for key, text in INJ_LABEL.items():
                        lo, hi = pm.INJ_RANGE[key]
                        with ui.HStack(height=26):
                            ui.Label(f"{text} ({pm.INJ_UNITS[key]})", width=215)
                            s = ui.FloatSlider(min=lo, max=hi, step=0.5)
                            s.model.set_value(machine.setpoint[key])
                            s.model.add_value_changed_fn(lambda mdl, k=key: self._set(k, mdl.as_float))
                            self.sliders[key] = s
                    with ui.HStack(height=28, spacing=4):
                        ui.Label("Try", width=60)
                        for name, change in TRY:
                            ui.Button(name, clicked_fn=lambda c=change: self._try(c))
                    with ui.HStack(height=26):
                        ui.Label("Expected defect rate", width=215)
                        self.expected = ui.Label("", style=big)
                        ui.Button("Nominal", width=90, clicked_fn=self._nominal)
                    self._title("Last shot")
                    self.shot_title = ui.Label("no shot yet", height=24, style=big)
                    self.shot = {}
                    for key, text in (*INJ_LABEL.items(), ("cycle_time_s", "Cycle time")):
                        with ui.HStack(height=22):
                            ui.Label(text, width=215)
                            self.shot[key] = ui.Label("-")
                    self._title("Recent shots")
                    self.count = ui.Label("", height=22)
                    self.recent = [ui.Label("", height=20, style={"font_size": 15}) for _ in range(8)]
        self._expected()

    def _title(self, text):
        ui = self.ui
        ui.Spacer(height=4)
        ui.Label(text, height=24, style={"color": GRAY, "font_size": 17})
        ui.Line(height=2, style={"color": 0xFF555555})

    def _toggle(self):
        self.m.running = not self.m.running
        self.run_button.text = "Stop" if self.m.running else "Start"

    def _set(self, key, value):
        self.m.setpoint[key] = float(value)
        self._expected()

    def _nominal(self):
        for key, slider in self.sliders.items():
            slider.model.set_value(pm.INJ_NOMINAL[key])

    def _try(self, change):
        for key, slider in self.sliders.items():                   # moving a slider also sets the machine
            slider.model.set_value(change.get(key, pm.INJ_NOMINAL[key]))

    def _expected(self):
        rate = pm.expected_defect_rate(self.m.setpoint, n=2000)
        self.expected.text = f"{100 * rate:.1f} %"
        self.expected.style = {"font_size": 20, "color": GREEN if rate < 0.03 else RED}

    def update(self):
        m = self.m
        self.phase.text = "stopped" if m.phase == "idle" else m.phase.replace("_", " ")
        self.progress.model.set_value(m.phase_progress)
        for key, _, _ in LIVE_ROWS:
            self.live[key].text = f"{m.live[key]:.1f}"
        s = m.last_shot
        if s is not None and s.shot_no != self._seen_shot:
            self._seen_shot = s.shot_no
            good = s.defect == "none"
            self.shot_title.text = f"Shot {s.shot_no}:  {DEFECT_TEXT[s.defect]}"
            self.shot_title.style = {"font_size": 20, "color": GREEN if good else RED}
            for key in self.shot:
                unit = "s" if key == "cycle_time_s" else pm.INJ_UNITS[key]
                self.shot[key].text = f"{getattr(s, key):.1f} {unit}"
            self.history.insert(0, s)
            del self.history[8:]
            rate = 1 - m.good_count / m.cycle_count
            self.count.text = f"{m.cycle_count} shots, {m.cycle_count - m.good_count} defective ({100 * rate:.1f} %)"
            for label, h in zip(self.recent, self.history):
                label.text = (f"#{h.shot_no:<4} mold {h.mold_temp_c:5.1f}  hold {h.hold_pressure_mpa:5.1f}  "
                              f"cool {h.cooling_time_s:4.1f}  cycle {h.cycle_time_s:5.1f}   {DEFECT_TEXT[h.defect]}")
                label.style = {"font_size": 15, "color": WHITE if h.defect == "none" else RED}


# machine, name on the button, setpoints that differ from nominal
MACHINE_TRY = (("IMM-03", "Short cooling", dict(cooling_time_s=22.0)),
               ("IMM-02", "Cold mold", dict(mold_temp_c=52.0)))
PUMP_TRY = (("New pump", 0.0), ("Worn bearing", 1400.0), ("Near failure", 1480.0))     # button -> pump age in hours


class LinePanel:
    """Shows the whole injection line: every machine in one row, the hydraulic unit and the conveyor."""

    def __init__(self, plant, args, views=None, set_view=None, inspection=None, compact=False, pump_try=False, risk=None):
        """inspection: the InspectionView, from episode 6 on. compact: fewer rows per machine and for the pump,
        to make room for the stations that later episodes add. risk: the RiskFeed of episode 31."""
        import omni.ui as ui
        from plant import layout
        self.ui, self.plant, self.args, self.inspection, self.risk = ui, plant, args, inspection, risk
        self.window = ui.Window("Injection line", width=500, height=1000)
        big = {"font_size": 18}
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=5, height=0):
                    if views:
                        with ui.HStack(height=28, spacing=4):
                            ui.Label("View", width=60)
                            for name in views:
                                ui.Button(name.capitalize(), clicked_fn=lambda n=name: set_view(n))
                    with ui.HStack(height=26, spacing=4):
                        ui.Label("Speed", width=60)
                        self.speed = ui.FloatSlider(min=1, max=20, step=1)
                        self.speed.model.set_value(args.speed)
                        self.speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for n in (1, 5, 10):
                            ui.Button(f"x{n}", width=44, clicked_fn=lambda n=n: self.speed.model.set_value(float(n)))
                    self.clock = ui.Label("", height=24, style={"color": CYAN, **big})
                    self.rows = {}
                    for m in plant.machines:
                        _title(ui, m.id)
                        row = self.rows[m.id] = {}
                        with ui.HStack(height=22):
                            ui.Label("Phase", width=120)
                            row["phase"] = ui.Label("", width=130, style={"color": CYAN, **big})
                            row["bar"] = ui.ProgressBar(height=16)
                        if not compact:
                            with ui.HStack(height=22):
                                ui.Label("Mold / melt", width=120)
                                row["temps"] = ui.Label("")
                            with ui.HStack(height=22):
                                ui.Label("Pressure", width=120)
                                row["pressure"] = ui.Label("")
                        else:
                            with ui.HStack(height=22):
                                ui.Label("Setpoints", width=120)
                                row["setpoint"] = ui.Label("nominal")
                        with ui.HStack(height=22):
                            ui.Label("Shots", width=120)
                            row["shots"] = ui.Label("", width=190)
                            row["last"] = ui.Label("-", style=big)
                        if risk is not None:                             # episode 31: what the model says about the last shot
                            with ui.HStack(height=22):
                                ui.Label("Predicted", width=120)
                                row["risk"] = ui.Label("no prediction", style={"color": GRAY})
                    if inspection is not None:
                        with ui.HStack(height=28, spacing=4):
                            ui.Label("Try", width=60)
                            for mid, name, change in MACHINE_TRY:
                                if mid in self.rows:
                                    ui.Button(f"{mid}: {name.lower()}", clicked_fn=lambda m=mid, c=change: self._machine_try(m, c))
                            ui.Button("Nominal", width=80, clicked_fn=lambda: self._machines_nominal())
                    if plant.pump:
                        _title(ui, "Hydraulic unit HU-01")
                        self.pump = {}
                        for key, text, unit in (("pressure_mpa", "Pressure", "MPa"), ("oil_temp_c", "Oil temperature", "degC"),
                                                ("motor_current_a", "Motor current", "A"),
                                                ("vibration_rms_g", "Vibration RMS", "g"),
                                                ("vibration_kurtosis", "Vibration kurtosis", ""))[:4 if compact else 5]:
                            with ui.HStack(height=22):
                                ui.Label(text, width=160)
                                self.pump[key] = ui.Label("", width=90, style=big)
                                ui.Label(unit, style={"color": GRAY})
                        self.age = None
                        if not compact:
                            with ui.HStack(height=22):
                                ui.Label("Pump age", width=160); self.age = ui.Label("", style=big)
                        if not compact or pump_try:                      # episode 11: the compact panel with these buttons
                            with ui.HStack(height=28, spacing=4):
                                ui.Label("Try", width=60)
                                for name, age in PUMP_TRY:
                                    ui.Button(name, clicked_fn=lambda a=age: self._pump_age(a))
                    _title(ui, "Conveyor")
                    if not compact:
                        with ui.HStack(height=22):
                            ui.Label("Belt speed", width=160)
                            ui.Label(f"{layout.BELT_SPEED:.2f} m/s", style=big)
                    with ui.HStack(height=22):
                        ui.Label("Parts on the belt", width=160)
                        self.belt = ui.Label("", style=big)
                    if not compact:
                        with ui.HStack(height=22):
                            ui.Label("Ride to the end", width=160)
                            ui.Label("   ".join(f"{layout.travel_time_s(m.id, layout.BELT_END_X):.0f} s" for m in plant.machines))
                    if inspection is not None:
                        _title(ui, "Inspection VI-01")
                        self.insp = {}
                        for key, text in (("count", "Inspected"), ("failed", "Failed"), ("rejected", "Rejected"), ("last", "Last part")):
                            with ui.HStack(height=22):
                                ui.Label(text, width=160)
                                self.insp[key] = ui.Label("-", style=big)
                        with ui.HStack(height=22):
                            ui.Label("Shot to inspection", width=160)
                            ui.Label("   ".join(f"{layout.travel_time_s(m.id):.0f} s" for m in plant.machines))

    def _machine_try(self, machine_id, change):
        self.plant.machine(machine_id).setpoint.update(change)

    def _machines_nominal(self):
        for m in self.plant.machines:
            m.setpoint.update(pm.INJ_NOMINAL)

    def _pump_age(self, age_h):
        self.plant.pump.age_h = age_h
        self.plant._vib_wait = 0.0                       # measure the vibration again right away

    def update(self):
        plant = self.plant
        self.clock.text = f"Plant time  {plant.now:%H:%M:%S}"
        for m in plant.machines:
            row = self.rows[m.id]
            row["phase"].text = "stopped" if m.phase == "idle" else m.phase.replace("_", " ")
            row["bar"].model.set_value(m.phase_progress)
            if "temps" in row:
                row["temps"].text = f"{m.live['mold_temp_c']:.1f} / {m.live['melt_temp_c']:.1f} degC"
                row["pressure"].text = f"{m.live['pressure_mpa']:.1f} MPa"
            else:
                changed = [f"{INJ_LABEL[k].lower()} {v:g} {pm.INJ_UNITS[k]}" for k, v in m.setpoint.items() if v != pm.INJ_NOMINAL[k]]
                row["setpoint"].text = ",  ".join(changed) or "nominal"
                row["setpoint"].style = {"color": 0xFF22AAFF if changed else WHITE}
            row["shots"].text = f"{m.cycle_count}   ({m.cycle_count - m.good_count} defective)"
            if m.last_shot:
                good = m.last_shot.defect == "none"
                row["last"].text = f"#{m.last_shot.shot_no}  {DEFECT_TEXT[m.last_shot.defect]}"
                row["last"].style = {"font_size": 18, "color": GREEN if good else RED}
            if self.risk is not None:
                p = self.risk.latest(m.id, m.last_shot.shot_no if m.last_shot else 0)
                row["risk"].text = f"#{p['shot_no']}  risk {p['value']:.2f}" + ("   ALARM" if p["alarm"] else "") if p else "no prediction"
                row["risk"].style = {"font_size": 18, "color": RED if p["alarm"] else GREEN} if p else {"color": GRAY}
        if plant.pump and plant.pump_live:
            for key, label in self.pump.items():
                if key in plant.pump_live:
                    label.text = f"{plant.pump_live[key]:.2f}"
            rms = plant.pump_live.get("vibration_rms_g", 0.0)
            self.pump["vibration_rms_g"].style = {"font_size": 18, "color": GREEN if rms < pm.PUMP_RMS_WARN else 0xFF22AAFF if rms < pm.PUMP_RMS_ALARM else RED}
            if self.age:
                self.age.text = f"{plant.pump.age_h:,.0f} h of {plant.pump.life_h:,.0f} h"
        self.belt.text = f"{len(plant.parts)}"
        v = self.inspection
        if v is not None:
            n = plant.inspect_no
            self.insp["count"].text = f"{n}"
            self.insp["failed"].text = f"{v.failed}" + (f"   ({100 * v.failed / n:.1f} %)" if n else "")
            self.insp["failed"].style = {"font_size": 18, "color": RED if v.failed else WHITE}
            self.insp["rejected"].text = f"{v.rejected}"
            if v.last:
                e = v.last
                good = e["result"] == "pass"
                self.insp["last"].text = f"#{e['inspect_no']}  {e['machine_id']}  " + ("PASS" if good else "FAIL  " + DEFECT_TEXT[e["defect_type"]])
                self.insp["last"].style = {"font_size": 18, "color": GREEN if good else RED}


PAINT_LABEL = dict(booth_temp_c="Booth temperature", booth_humidity_pct="Booth humidity",
                   viscosity_s="Paint viscosity", film_thickness_um="Film thickness")
PAINT_TEXT = dict(none="GOOD", sag="SAG", pinhole="PINHOLE")
# conditions worth trying in the booth: name on the button -> setpoints that differ from nominal
PAINT_TRY = (("Humid air", dict(booth_humidity_pct=75.0)),
             ("Thick film", dict(film_thickness_um=52.0)))


class PaintPanel:
    """The paint booth: setpoint sliders, the expected defects, the last panels. A short summary of the line below."""

    def __init__(self, plant, args, views=None, set_view=None, inspection=None):
        import omni.ui as ui
        self.ui, self.plant, self.args, self.inspection = ui, plant, args, inspection
        self.history, self.bad = [], 0
        big = {"font_size": 20}
        self.window = ui.Window("Paint booth PB-01", width=500, height=1000)
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=6, height=0):
                    if views:
                        with ui.HStack(height=28, spacing=4):
                            ui.Label("View", width=60)
                            for name in views:
                                ui.Button(name.capitalize(), clicked_fn=lambda n=name: set_view(n))
                    with ui.HStack(height=26, spacing=4):
                        ui.Label("Speed", width=60)
                        self.speed = ui.FloatSlider(min=1, max=20, step=1)
                        self.speed.model.set_value(args.speed)
                        self.speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for n in (1, 5, 10):
                            ui.Button(f"x{n}", width=44, clicked_fn=lambda n=n: self.speed.model.set_value(float(n)))
                    self.clock = ui.Label("", height=24, style={"color": CYAN, "font_size": 18})
                    _title(ui, "Setpoints")
                    self.sliders = {}
                    for key, text in PAINT_LABEL.items():
                        lo, hi = pm.PAINT_RANGE[key]
                        with ui.HStack(height=26):
                            ui.Label(text, width=170)
                            slider = ui.FloatSlider(min=lo, max=hi, step=0.5)
                            slider.model.set_value(plant.paint["setpoint"][key])
                            slider.model.add_value_changed_fn(lambda mdl, k=key: self._set(k, mdl.as_float))
                            ui.Label(pm.PAINT_UNITS[key], width=50, style={"color": GRAY})
                            self.sliders[key] = slider
                    with ui.HStack(height=28, spacing=4):
                        ui.Label("Try", width=60)
                        for name, change in PAINT_TRY:
                            ui.Button(name, clicked_fn=lambda c=change: self._try(c))
                        ui.Button("Nominal", width=90, clicked_fn=lambda: self._try({}))
                    self.expected = {}
                    for key, text in (("sag", "Expected sag"), ("pinhole", "Expected pinhole")):
                        with ui.HStack(height=26):
                            ui.Label(text, width=170)
                            self.expected[key] = ui.Label("", style=big)
                    _title(ui, "Last panel")
                    self.panel_title = ui.Label("no panel yet", height=24, style=big)
                    self.values = {}
                    for key, text in PAINT_LABEL.items():
                        with ui.HStack(height=22):
                            ui.Label(text, width=170)
                            self.values[key] = ui.Label("-")
                    _title(ui, "Recent panels")
                    self.count = ui.Label("", height=22)
                    self.recent = [ui.Label("", height=20, style={"font_size": 15}) for _ in range(6)]
                    _title(ui, "Injection line")
                    self.line = [ui.Label("", height=20) for _ in range(2)]
        self._expected()

    def _set(self, key, value):
        self.plant.paint["setpoint"][key] = float(value)
        self._expected()

    def _try(self, change):
        for key, slider in self.sliders.items():                   # moving a slider also sets the booth
            slider.model.set_value(change.get(key, pm.PAINT_NOMINAL[key]))

    def _expected(self):
        for key, rate in pm.expected_paint_defects(self.plant.paint["setpoint"], n=2000).items():
            self.expected[key].text = f"{100 * rate:.1f} %"
            self.expected[key].style = {"font_size": 20, "color": GREEN if rate < 0.03 else RED}

    def update(self, events):
        plant = self.plant
        self.clock.text = f"Plant time  {plant.now:%H:%M:%S}"
        for e in events:
            if e["type"] != "paint":
                continue
            good = e["defect"] == "none"
            self.bad += not good
            self.panel_title.text = f"Panel {e['panel_no']}:  {PAINT_TEXT[e['defect']]}"
            self.panel_title.style = {"font_size": 20, "color": GREEN if good else RED}
            for key in self.values:
                self.values[key].text = f"{e[key]:.1f} {pm.PAINT_UNITS[key]}"
            self.history.insert(0, e)
            del self.history[6:]
            n = e["panel_no"]
            self.count.text = f"{n} panels, {self.bad} defective ({100 * self.bad / n:.1f} %)"
            for label, h in zip(self.recent, self.history):
                label.text = (f"#{h['panel_no']:<4} {h['booth_temp_c']:4.1f} degC  {h['booth_humidity_pct']:4.1f} %  "
                              f"visc {h['viscosity_s']:4.1f}  film {h['film_thickness_um']:4.1f}   {PAINT_TEXT[h['defect']]}")
                label.style = {"font_size": 15, "color": WHITE if h["defect"] == "none" else RED}
        shots = sum(m.cycle_count for m in plant.machines)
        bad = sum(m.cycle_count - m.good_count for m in plant.machines)
        self.line[0].text = f"Shots  {shots}   ({bad} defective)"
        if self.inspection is not None:
            self.line[1].text = f"Inspected  {plant.inspect_no}   failed  {self.inspection.failed}   rejected  {self.inspection.rejected}"


def _title(ui, text):
    ui.Spacer(height=4)
    ui.Label(text, height=24, style={"color": GRAY, "font_size": 17})
    ui.Line(height=2, style={"color": 0xFF555555})


class HallPanel:
    """Episode 3: camera views, the units we use and the list of places on the floor."""

    def __init__(self, views, set_view, stations):
        import omni.ui as ui
        self.window = ui.Window("Factory hall", width=500, height=1000)
        big = {"font_size": 18}
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=6, height=0):
                    with ui.HStack(height=28, spacing=4):
                        ui.Label("View", width=60)
                        for name in views:
                            ui.Button(name.capitalize(), clicked_fn=lambda n=name: set_view(n))
                    _title(ui, "Units and axes")
                    for left, right in (("Length", "meter"), ("Up", "+Z"), ("The line runs along", "+X"),
                                        ("Machines stand toward", "+Y"), ("Time", "plant seconds")):
                        with ui.HStack(height=24):
                            ui.Label(left, width=215)
                            ui.Label(right, style=big)
                    _title(ui, "Places on the floor (m)")
                    with ui.HStack(height=22):
                        for text, width in (("Name", 150), ("x", 130), ("y", 130), ("Episode", 60)):
                            ui.Label(text, width=width, style={"color": GRAY})
                    for name, (x0, y0, x1, y1, episode) in stations.items():
                        with ui.HStack(height=24):
                            ui.Label(name, width=150, style={"color": CYAN, **big})
                            ui.Label(f"{x0:6.1f} to {x1:5.1f}", width=130)
                            ui.Label(f"{y0:5.1f} to {y1:4.1f}", width=130)
                            ui.Label(str(episode), width=60)
