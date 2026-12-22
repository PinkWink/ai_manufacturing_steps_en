"""The plant as a time-stepped simulation.

Call Plant.step(dt) again and again. Equipment moves through its states, and everything that
"happens" (a shot is finished, a part is inspected, ...) comes back as an event. The 3D factory
draws this state; the data layer publishes it. Nothing here needs Isaac Sim.
"""
import datetime as dt

import numpy as np

from . import layout
from . import process as pm


class InjectionMachine:
    """One injection molding machine running cycle after cycle."""

    def __init__(self, machine_id, seed=0, start_at=0.0):
        self.id = machine_id
        self.rng = np.random.default_rng(seed)
        self.setpoint = dict(pm.INJ_NOMINAL)
        self.offset = {}                         # actual value minus setpoint, set by a disturbance
        self.running = True
        self.shot_no = 0
        self.good_count = self.cycle_count = 0
        self.last_shot = None
        self._wait = start_at                    # machines start a little apart
        self.phase, self.t_phase = "idle", 0.0
        self.live = dict(mold_temp_c=self.setpoint["mold_temp_c"], melt_temp_c=self.setpoint["melt_temp_c"],
                         pressure_mpa=0.0, screw_position_mm=120.0, mold_opening_mm=400.0)

    # ---- one cycle ------------------------------------------------------------------
    def _begin_cycle(self):
        self.shot_no += 1
        self.shot = pm.make_shot(self.id, self.shot_no, self.setpoint, self.rng, self.offset)
        s = self.shot
        fixed = dict(pm.PHASE_FIXED_S)
        # whatever the cycle time has beyond the nominal phases goes into the eject phase
        fixed["eject"] += s.cycle_time_s - pm.injection_cycle_time(s.hold_time_s, s.cooling_time_s)
        self.durations = dict(fixed, hold=s.hold_time_s, cool=s.cooling_time_s)
        self.phase, self.t_phase = pm.PHASES[0], 0.0

    @property
    def phase_progress(self):
        """0 at the start of the current phase, 1 at its end."""
        if self.phase == "idle":
            return 0.0
        return min(self.t_phase / self.durations[self.phase], 1.0)

    def step(self, dt_s):
        """Advance by dt_s seconds. Returns the shot if a cycle finished during this step, else None."""
        done = None
        if self.phase == "idle":
            if self.running:
                self._wait -= dt_s
                if self._wait <= 0.0:
                    self._begin_cycle()
        else:
            self.t_phase += dt_s
            while self.phase != "idle" and self.t_phase >= self.durations[self.phase]:
                self.t_phase -= self.durations[self.phase]
                i = pm.PHASES.index(self.phase)
                if i + 1 < len(pm.PHASES):
                    self.phase = pm.PHASES[i + 1]
                else:                                           # cycle finished: the part leaves the machine
                    done, self.last_shot = self.shot, self.shot
                    self.cycle_count += 1
                    self.good_count += self.shot.defect == "none"
                    if self.running:
                        left = self.t_phase
                        self._begin_cycle()
                        self.t_phase = left
                    else:
                        self.phase, self.t_phase, self._wait = "idle", 0.0, 0.0
        self._update_live()
        return done

    def _update_live(self):
        """Values a sensor would read right now."""
        rng, p, u = self.rng, self.phase, self.phase_progress
        if p == "idle":
            target_mold, target_melt, press, screw, opening = (self.setpoint["mold_temp_c"], self.setpoint["melt_temp_c"],
                                                               0.0, 120.0, 400.0)
        else:
            s = self.shot
            bump = dict(mold_close=0.0, inject=3.0 * u, hold=3.0, cool=3.0 * (1.0 - u) ** 2, mold_open=0.0, eject=0.0)[p]
            target_mold, target_melt = s.mold_temp_c + bump, s.melt_temp_c
            press = dict(inject=s.inj_pressure_mpa * min(u / 0.7, 1.0), hold=s.hold_pressure_mpa).get(p, 0.0)
            screw = dict(mold_close=120.0, inject=120.0 - 105.0 * u, hold=15.0 - 5.0 * u,
                         cool=10.0 + 110.0 * min(u / 0.6, 1.0), mold_open=120.0, eject=120.0)[p]
            opening = dict(mold_close=400.0 * (1.0 - u), mold_open=400.0 * u, eject=400.0).get(p, 0.0)
        self.live = dict(mold_temp_c=round(target_mold + rng.normal(0, 0.15), 2),
                         melt_temp_c=round(target_melt + rng.normal(0, 0.3), 2),
                         pressure_mpa=round(max(press + (rng.normal(0, 0.4) if press else 0.0), 0.0), 2),
                         screw_position_mm=round(screw, 1), mold_opening_mm=round(opening, 1))


class Plant:
    """The whole line. Build it with as many pieces as the current episode has."""

    def __init__(self, machines=3, conveyor=True, inspection=True, paint=True, hydraulic=True,
                 seed=7, start=dt.datetime(2027, 1, 11, 8, 0, 0)):
        ids = layout.MACHINE_IDS[:machines]
        self.machines = [InjectionMachine(m, seed=100 + i, start_at=2.0 + 19.0 * i) for i, m in enumerate(ids)]
        self.has_conveyor, self.has_inspection = conveyor, inspection and conveyor
        self.rng = np.random.default_rng(seed)
        self.start, self.t = start, 0.0
        self.parts = []                          # parts on the belt: dict(machine_id, shot_no, defect, x)
        self.inspect_no = 0
        self.paint = dict(setpoint=dict(pm.PAINT_NOMINAL), panel_no=0, wait=10.0, takt_s=48.0) if paint else None
        self.pump = pm.PumpUnit(seed=seed + 1) if hydraulic else None
        self.pump_wear_rate = 1.0                # hours of pump age per hour of plant time
        self._pump_wait = self._vib_wait = 0.0
        self.pump_live = {}
        self.scenario = None                     # plant.scenarios.Scenario, if the day should have trouble

    @property
    def now(self):
        return self.start + dt.timedelta(seconds=self.t)

    def machine(self, machine_id):
        return next(m for m in self.machines if m.id == machine_id)

    def step(self, dt_s):
        """Advance the plant by dt_s seconds of plant time. Returns the events of this step."""
        self.t += dt_s
        events, stamp = [], self.now
        if self.scenario:
            self.scenario.apply(self)
        for m in self.machines:
            shot = m.step(dt_s)
            if shot:
                events.append(dict(type="shot", time=stamp, **shot.as_dict()))
                if self.has_conveyor:
                    self.parts.append(dict(machine_id=m.id, shot_no=shot.shot_no, defect=shot.defect,
                                           x=layout.MACHINE_X[m.id], inspected=False))
        if self.has_conveyor:
            for part in self.parts:
                part["x"] += layout.BELT_SPEED * dt_s
                if self.has_inspection and not part["inspected"] and part["x"] >= layout.INSPECT_X:
                    part["inspected"] = True
                    self.inspect_no += 1
                    events.append(dict(type="inspection", time=stamp, inspect_no=self.inspect_no,
                                       machine_id=part["machine_id"],
                                       result="pass" if part["defect"] == "none" else "fail",
                                       defect_type=part["defect"]))
            gone = layout.REJECT_X if self.has_inspection else layout.BELT_END_X
            self.parts = [p for p in self.parts
                          if p["x"] < (gone if p["defect"] != "none" and self.has_inspection else layout.BELT_END_X)]
        if self.paint:
            self.paint["wait"] -= dt_s
            if self.paint["wait"] <= 0.0:
                self.paint["wait"] += self.paint["takt_s"]
                self.paint["panel_no"] += 1
                events.append(dict(type="paint", time=stamp, booth_id="PB-01",
                                   **pm.make_panel(self.paint["panel_no"], self.paint["setpoint"], self.rng)))
        if self.pump:
            self.pump.age_h += dt_s / 3600.0 * self.pump_wear_rate
            self._pump_wait -= dt_s
            self._vib_wait -= dt_s
            load = 0.75 + 0.5 * np.mean([m.phase in ("inject", "hold", "mold_close") for m in self.machines])
            if self._pump_wait <= 0.0:
                self._pump_wait += 1.0
                self.pump_live.update({k: round(v, 2) for k, v in self.pump.values(load).items()})
            if self._vib_wait <= 0.0:
                self._vib_wait += 10.0
                f = pm.vib_features(self.pump.window(load))
                self.pump_live.update(vibration_rms_g=round(float(f["rms"]), 4),
                                      vibration_kurtosis=round(float(f["kurtosis"]), 3))
                events.append(dict(type="vibration", time=stamp, unit_id="HU-01",
                                   rms_g=self.pump_live["vibration_rms_g"],
                                   kurtosis=self.pump_live["vibration_kurtosis"],
                                   crest=round(float(f["crest"]), 3), peak_g=round(float(f["peak"]), 4)))
        return events
