"""Write notebooks/39_vibration_trends.ipynb (the notebook of episode 39) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 39. Vibration and Degradation Trends

The hydraulic unit of episode 5 has a pump with a bearing, and a bearing wears out.
Long before it fails, its vibration changes. We learn to read that change.

1. half a second of vibration
2. four numbers for a window: features
3. the same signal by frequency
4. a whole life of a pump
5. when does each feature raise its hand?
6. three pumps
""")

md("""
## 1. Half a second of vibration

An acceleration sensor on the bearing housing measures 2000 times per second. One window is 1024 values, about half a second.
Here the windows come from the Python model of the pump, `plant/process.py`. Isaac Sim does not simulate vibration.
""")
code("""
import sys
sys.path.insert(0, "..")
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from plant import process as pm

plt.rcParams["axes.grid"] = True
t = np.arange(pm.PUMP_N) / pm.PUMP_FS
new = pm.PumpUnit(seed=1, age_h=100.0).window(load=1.0)
worn = pm.PumpUnit(seed=1, age_h=1400.0).window(load=1.0)
new.shape, worn.shape
""")
code("""
fig, (a, b) = plt.subplots(2, 1, figsize=(11, 4.3), sharex=True, sharey=True)
a.plot(t, new, linewidth=0.8); a.set_title("a pump after 100 hours"); a.set_ylabel("g")
b.plot(t, worn, linewidth=0.8, color="tab:red"); b.set_title("the same pump after 1400 hours"); b.set_ylabel("g"); b.set_xlabel("seconds")
plt.tight_layout()
""")
md("""
Above: a smooth wave, the shaft turning 24.7 times per second. Below: the same wave with sharp spikes on it.
A flaw in the outer ring of the bearing gets a knock every time a ball rolls over it, 88 times per second.
""")

md("""
## 2. Features

Nobody stores a thousand numbers every half second for years. We keep a few numbers that describe a window: **features**.
""")
code("""
def features(x):
    x = x - x.mean()
    rms = np.sqrt((x ** 2).mean())                      # the energy: how strong is the vibration?
    peak = np.abs(x).max()                              # the highest value
    crest = peak / rms                                  # how much does the highest value stand out?
    kurtosis = (x ** 4).mean() / (x ** 2).mean() ** 2   # how spiky is the signal? a sine has 1.5, noise about 3
    return dict(rms=rms, peak=peak, crest=crest, kurtosis=kurtosis)

pd.DataFrame({"100 hours": features(new), "1400 hours": features(worn)}).round(2)
""")
md("""
All four have grown. But they do not say the same thing: `rms` measures strength, `kurtosis` measures shape.
A few sharp knocks change the shape of a signal long before they add much to its strength.
""")

md("## 3. The same signal by frequency")
code("""
frequency = np.fft.rfftfreq(pm.PUMP_N, 1 / pm.PUMP_FS)
spectrum = lambda x: np.abs(np.fft.rfft(x * np.hanning(len(x)))) / len(x) * 4

fig, ax = plt.subplots(figsize=(11, 3.4))
ax.plot(frequency, spectrum(worn), color="tab:red", label="1400 hours", linewidth=0.9)
ax.plot(frequency, spectrum(new), label="100 hours", linewidth=0.9)
ax.set_xlabel("Hz"); ax.set_ylabel("g"); ax.set_yscale("log"); ax.legend();
""")
md("""
The Fourier transform sorts a signal by frequency. Both pumps have the peak of the shaft at 24.7 Hz and its double.
The worn one has something new around 620 Hz: each knock makes the housing ring at its own frequency, like a bell.
The teeth of that hump are 88 Hz apart: the rhythm of the balls.
""")

md("""
## 4. A whole life

One window every 5 hours, from the first day to the last. The load of the pump changes all the time, as in a real plant.
""")
code("""
def life(seed, life_h, every_h=5.0):
    pump, rows = pm.PumpUnit(seed=seed, life_h=life_h), []
    for age in np.arange(0.0, life_h, every_h):
        pump.age_h = age
        rows.append(dict(age_h=age, **features(pump.window()), **pump.values(pump.rng.uniform(0.75, 1.25))))
    return pd.DataFrame(rows)

pump = life(seed=1, life_h=1500.0)
pump.shape
""")
code("""
fig, axes = plt.subplots(2, 2, figsize=(12, 5.2), sharex=True)
for ax, name in zip(axes.ravel(), ("rms", "kurtosis", "oil_temp_c", "motor_current_a")):
    ax.plot(pump["age_h"], pump[name], ".", markersize=3, color="gray")
    ax.plot(pump["age_h"], pump[name].rolling(5).median(), color="tab:red")
    ax.set_title(name)
for ax in axes[1]:
    ax.set_xlabel("age of the pump (hours)")
plt.tight_layout()
""")
md("""
For 1200 hours nothing happens. Then, within 300 hours, everything rises: the vibration, and with more friction
also the oil temperature and the motor current.

The gray dots jump around, because the load changes. The red line is the median of five windows in a row: a **trend**.
One window is a snapshot. A trend is evidence.
""")

md("""
## 5. When does each feature raise its hand?

The control chart of episode 28 again: limits from a time when the pump was surely healthy, the first 300 hours.
""")
code("""
healthy = pump[pump["age_h"] < 300]
rows = []
for name in ("kurtosis", "crest", "oil_temp_c", "peak", "rms", "motor_current_a"):
    limit = healthy[name].mean() + 3 * healthy[name].std()
    trend = pump[name].rolling(5).median()
    first = pump["age_h"][(trend > limit) & (pump["age_h"] >= 300)].min()
    rows.append(dict(feature=name, limit=round(limit, 2), first_alarm_h=first, hours_before_the_end=1500 - first))
pd.DataFrame(rows).set_index("feature")
""")
md("""
The shape of the signal, `kurtosis`, raises its hand about 200 hours before the end. The strength, `rms`, about 80 hours later.
The motor current is last: by the time the pump needs more power, the damage is far along.

200 hours is more than a week of production: enough to order a bearing and to plan the stop.
""")

md("## 6. Three pumps")
code("""
fig, ax = plt.subplots(figsize=(11, 3.6))
for seed, life_h in ((1, 1500.0), (2, 1100.0), (3, 1900.0)):
    p = life(seed, life_h)
    ax.plot(p["age_h"], p["kurtosis"].rolling(5).median(), label=f"a pump that lived {life_h:.0f} hours")
ax.set_xlabel("age of the pump (hours)"); ax.set_ylabel("kurtosis, trend"); ax.legend();
""")
md("""
The same shape, at three different times. A plan by the calendar, "new bearing every 1000 hours", would change the
third pump 900 hours too early, and would still be in time for the second one by a hair.

Maintenance by the calendar wastes good parts or comes too late. Maintenance by condition looks at the machine.
Episode 40 turns these curves into one number: how many hours are left?

Where the numbers come from: the Python model of the pump in `plant/process.py`: a sine for the shaft, a decaying ring for each
knock, noise, and a wear curve we chose. No vibration is simulated by Isaac Sim, and no real bearing was measured.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "39_vibration_trends.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
