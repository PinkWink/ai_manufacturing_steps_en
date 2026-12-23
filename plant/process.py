"""Process models of the home-appliance plant: injection molding, painting and the hydraulic unit.

Every number that decides "what causes a defect" lives here, so the 3D factory, the data
layer and the notebooks all see the same cause and effect. NumPy only.
"""
from dataclasses import dataclass, asdict

import numpy as np

# --------------------------------------------------------------------------------------
# Injection molding (refrigerator door trim, one part per shot)
# --------------------------------------------------------------------------------------
INJ_NOMINAL = dict(
    mold_temp_c=60.0,          # mold temperature
    melt_temp_c=230.0,         # melt (resin) temperature
    inj_pressure_mpa=90.0,     # injection pressure
    hold_pressure_mpa=55.0,    # holding pressure
    hold_time_s=8.0,           # holding time
    cooling_time_s=28.0,       # cooling time
)
INJ_UNITS = dict(mold_temp_c="degC", melt_temp_c="degC", inj_pressure_mpa="MPa",
                 hold_pressure_mpa="MPa", hold_time_s="s", cooling_time_s="s")
# shot-to-shot scatter (standard deviation)
INJ_NOISE = dict(mold_temp_c=1.2, melt_temp_c=2.0, inj_pressure_mpa=2.0,
                 hold_pressure_mpa=1.6, hold_time_s=0.15, cooling_time_s=0.5)
# allowed setpoint range
INJ_RANGE = dict(mold_temp_c=(40.0, 80.0), melt_temp_c=(205.0, 255.0),
                 inj_pressure_mpa=(65.0, 115.0), hold_pressure_mpa=(30.0, 75.0),
                 hold_time_s=(4.0, 12.0), cooling_time_s=(16.0, 40.0))
INJ_DEFECTS = ("flow_mark", "sink_mark", "short_shot")

# Phases of one cycle, in order. hold and cool take their length from the setpoints.
PHASES = ("mold_close", "inject", "hold", "cool", "mold_open", "eject")
PHASE_FIXED_S = dict(mold_close=4.0, inject=3.0, mold_open=4.0, eject=10.0)
FIXED_CYCLE_S = sum(PHASE_FIXED_S.values())      # 21 s that do not depend on the setpoints


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _relu(x):
    return np.maximum(x, 0.0)


def injection_cycle_time(hold_time_s, cooling_time_s):
    return FIXED_CYCLE_S + hold_time_s + cooling_time_s


def injection_defect_probs(mold_temp_c, melt_temp_c, inj_pressure_mpa,
                           hold_pressure_mpa, hold_time_s, cooling_time_s):
    """Molding conditions -> probability of each defect. Arrays are fine.

    - flow mark : mold or melt too cold, the resin freezes early on the mold wall
    - sink mark : holding pressure too low, holding or cooling too short, mold too hot
    - short shot: injection pressure and melt temperature both low, the cavity is not filled
    """
    r = _relu
    flow = _sigmoid(-6.0 + 2.00 * r(56.5 - mold_temp_c)
                    + 0.25 * r(226.0 - melt_temp_c)
                    + 0.10 * r(86.0 - inj_pressure_mpa))
    sink = _sigmoid(-6.0 + 2.00 * r(52.0 - hold_pressure_mpa)
                    + 2.80 * r(26.0 - cooling_time_s)
                    + 0.50 * r(mold_temp_c - 63.5)
                    + 1.20 * r(7.2 - hold_time_s))
    short = _sigmoid(-6.5 + 1.00 * r(84.0 - inj_pressure_mpa)
                     + 0.40 * r(222.0 - melt_temp_c))
    return dict(flow_mark=flow, sink_mark=sink, short_shot=short)


def sample_defect(probs, rng):
    """Draw one defect ("none" if nothing hits; the most likely one if several hit)."""
    hit = [(p, k) for k, p in probs.items() if rng.random() < p]
    return max(hit)[1] if hit else "none"


@dataclass
class Shot:
    """What one machine knows about one shot when the cycle ends."""
    machine_id: str
    shot_no: int
    mold_temp_c: float
    melt_temp_c: float
    inj_pressure_mpa: float
    hold_pressure_mpa: float
    hold_time_s: float
    cooling_time_s: float
    cycle_time_s: float
    defect: str                 # ground truth; the machine itself cannot see this

    def as_dict(self):
        return asdict(self)


def make_shot(machine_id, shot_no, setpoint, rng, offset=None):
    """Actual values of one shot = setpoint + offset + scatter, then the defect that follows from them.

    offset is what the machine does differently from its setpoint without anyone asking for it
    (a stuck cooling valve, a tired pump): the setpoint stays, the actual value moves.
    """
    offset = offset or {}
    v = {k: float(setpoint[k] + offset.get(k, 0.0) + rng.normal(0.0, INJ_NOISE[k])) for k in INJ_NOMINAL}
    probs = {k: float(p) for k, p in injection_defect_probs(**v).items()}
    cycle = injection_cycle_time(v["hold_time_s"], v["cooling_time_s"]) + rng.normal(0.0, 0.3)
    return Shot(machine_id, shot_no, **{k: round(x, 2) for k, x in v.items()},
                cycle_time_s=round(float(cycle), 2), defect=sample_defect(probs, rng))


def expected_defect_rate(setpoint, n=4000, seed=0):
    """Expected defect rate at a setpoint (Monte Carlo over the shot scatter)."""
    rng = np.random.default_rng(seed)
    v = {k: setpoint[k] + rng.normal(0.0, INJ_NOISE[k], n) for k in INJ_NOMINAL}
    p = injection_defect_probs(**v)
    ok = (1 - p["flow_mark"]) * (1 - p["sink_mark"]) * (1 - p["short_shot"])
    return float(1.0 - ok.mean())


# --------------------------------------------------------------------------------------
# Painting (outer panel paint booth, one panel at a time)
# --------------------------------------------------------------------------------------
PAINT_NOMINAL = dict(
    booth_temp_c=24.0,         # booth air temperature
    booth_humidity_pct=55.0,   # booth relative humidity
    viscosity_s=22.0,          # paint viscosity (Ford cup seconds)
    film_thickness_um=38.0,    # dry film thickness
)
PAINT_UNITS = dict(booth_temp_c="degC", booth_humidity_pct="%", viscosity_s="s", film_thickness_um="um")
PAINT_NOISE = dict(booth_temp_c=0.6, booth_humidity_pct=2.5, viscosity_s=0.8, film_thickness_um=2.5)
PAINT_RANGE = dict(booth_temp_c=(16.0, 34.0), booth_humidity_pct=(30.0, 90.0),
                   viscosity_s=(16.0, 28.0), film_thickness_um=(22.0, 60.0))
PAINT_DEFECTS = ("sag", "pinhole")


def paint_defect_probs(booth_temp_c, booth_humidity_pct, viscosity_s, film_thickness_um):
    """Booth climate and film -> probability of each paint defect.

    - sag    : film too thick, viscosity too low, booth too cold (slow drying)
    - pinhole: humidity high, booth hot (solvent leaves too fast), film thick
    """
    r = _relu
    sag = _sigmoid(-6.0 + 0.70 * r(film_thickness_um - 42.0)
                   + 1.80 * r(20.5 - viscosity_s)
                   + 0.60 * r(22.0 - booth_temp_c))
    pin = _sigmoid(-6.0 + 0.60 * r(booth_humidity_pct - 62.0)
                   + 1.00 * r(booth_temp_c - 26.0)
                   + 0.20 * r(film_thickness_um - 44.0))
    return dict(sag=sag, pinhole=pin)


def make_panel(panel_no, setpoint, rng):
    v = {k: float(setpoint[k] + rng.normal(0.0, PAINT_NOISE[k])) for k in PAINT_NOMINAL}
    probs = {k: float(p) for k, p in paint_defect_probs(**v).items()}
    return dict(panel_no=panel_no, **{k: round(x, 2) for k, x in v.items()}, defect=sample_defect(probs, rng))


def expected_paint_defects(setpoint, n=4000, seed=0):
    """Expected share of panels with each paint defect at a setpoint (Monte Carlo over the panel scatter)."""
    rng = np.random.default_rng(seed)
    v = {k: setpoint[k] + rng.normal(0.0, PAINT_NOISE[k], n) for k in PAINT_NOMINAL}
    return {k: float(p.mean()) for k, p in paint_defect_probs(**v).items()}


# --------------------------------------------------------------------------------------
# Hydraulic unit (the pump and motor that feed the injection machines)
# --------------------------------------------------------------------------------------
PUMP_FS = 2000           # vibration sampling rate (Hz)
PUMP_N = 1024            # samples per window (about 0.5 s)
SHAFT_HZ = 24.7          # shaft speed (1,480 rpm)
BPFO_HZ = 88.3           # ball pass frequency, outer race
RESONANCE_HZ = 620.0     # structural resonance excited by each impact
PUMP_NOMINAL = dict(pressure_mpa=14.0, oil_temp_c=46.0, motor_current_a=12.0)
PUMP_UNITS = dict(pressure_mpa="MPa", oil_temp_c="degC", motor_current_a="A", vibration_rms_g="g")
PUMP_RMS_WARN, PUMP_RMS_ALARM = 0.33, 0.60     # vibration RMS (g) where the bearing sensor turns amber, then red


class PumpUnit:
    """A hydraulic pump whose bearing wears out. life_h=None means it never wears."""

    def __init__(self, seed=0, life_h=1500.0, age_h=0.0):
        self.rng = np.random.default_rng(seed)
        self.life_h, self.age_h = life_h, age_h

    @property
    def hours_to_failure(self):
        return None if self.life_h is None else self.life_h - self.age_h

    def severity(self):
        """0 (healthy) to 1 (about to fail). Grows fast in the last 20 % of the life."""
        if self.life_h is None:
            return 0.0
        return float(np.clip((self.age_h / self.life_h - 0.8) / 0.2, 0.0, 1.3) ** 2)

    def window(self, load=None):
        """One window of bearing-housing acceleration (g)."""
        rng, sev = self.rng, self.severity()
        t = np.arange(PUMP_N) / PUMP_FS
        load = rng.uniform(0.75, 1.25) if load is None else load
        x = load * (0.30 * np.sin(2 * np.pi * SHAFT_HZ * t + rng.uniform(0, 6.28))
                    + 0.12 * np.sin(2 * np.pi * 2 * SHAFT_HZ * t + rng.uniform(0, 6.28)))
        amp = 0.04 + 2.4 * sev
        for t0 in np.arange(-0.05, PUMP_N / PUMP_FS, 1.0 / BPFO_HZ) + rng.uniform(0, 1.0 / BPFO_HZ):
            d = t - t0                                  # one impact each time a ball passes the flaw
            m = d >= 0
            x[m] += amp * rng.uniform(0.7, 1.3) * np.exp(-d[m] / 0.004) * np.sin(2 * np.pi * RESONANCE_HZ * d[m])
        return (x + rng.normal(0, 0.08, PUMP_N)).astype(np.float32)

    def values(self, load=1.0):
        """Slow values of the unit. Friction grows as the bearing wears: more current, hotter oil."""
        sev, rng = self.severity(), self.rng
        return dict(pressure_mpa=float(PUMP_NOMINAL["pressure_mpa"] * (0.97 + 0.03 * load) + rng.normal(0, 0.08)),
                    oil_temp_c=float(PUMP_NOMINAL["oil_temp_c"] + 6.0 * sev + rng.normal(0, 0.3)),
                    motor_current_a=float(PUMP_NOMINAL["motor_current_a"] * (0.9 + 0.1 * load) + 1.8 * sev
                                          + rng.normal(0, 0.15)))


def vib_features(x):
    """Vibration window -> features (RMS, kurtosis, crest factor, peak). x: [..., N]"""
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean(axis=-1, keepdims=True)
    rms = np.sqrt((x ** 2).mean(axis=-1))
    peak = np.abs(x).max(axis=-1)
    kurt = (x ** 4).mean(axis=-1) / np.maximum((x ** 2).mean(axis=-1) ** 2, 1e-12)
    return dict(rms=rms, kurtosis=kurt, crest=peak / np.maximum(rms, 1e-12), peak=peak)
