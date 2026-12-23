"""Write notebooks/02_check_the_setup.ipynb (the notebook of episode 2) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 2. Check the Setup

This notebook checks the Python environment of the course. It needs no Isaac Sim and no database:
the plant is simulated right here, in plain Python.

1. the packages are there
2. the plant runs for ten minutes
3. we look at what it produced
""")

md("## 1. The packages")
code("""
import sys
import numpy, pandas, matplotlib
print("Python    ", sys.version.split()[0])
print("NumPy     ", numpy.__version__)
print("pandas    ", pandas.__version__)
print("Matplotlib", matplotlib.__version__)
""")

md("""
## 2. Ten minutes of the plant

`plant/` is the simulation that the whole course shares. `Plant()` is the complete line:
three molding machines, the conveyor, the inspection station, the hydraulic unit and the paint booth.
""")
code("""
sys.path.insert(0, "..")            # the repository folder, one level above notebooks/
import pandas as pd
import matplotlib.pyplot as plt
from plant.sim import Plant

plant = Plant()
events = []
for _ in range(6000):               # 6000 steps of 0.1 s = 10 minutes of plant time
    events += plant.step(0.1)
print(len(events), "events")
""")
md("Every event has a type. This is how many of each kind happened.")
code("""
pd.Series([e["type"] for e in events]).value_counts()
""")

md("## 3. The shots")
code("""
shots = pd.DataFrame([e for e in events if e["type"] == "shot"])
shots[["time", "machine_id", "shot_no", "cooling_time_s", "cycle_time_s", "defect"]].head(6)
""")
md("One point for each shot: when it was finished, and how long its cycle took.")
code("""
plt.rcParams["figure.figsize"] = (11, 3.6)
plt.rcParams["axes.grid"] = True
for machine, group in shots.groupby("machine_id"):
    plt.plot(group["time"], group["cycle_time_s"], "o-", label=machine)
plt.ylabel("cycle time (s)")
plt.legend(ncol=3);
""")
md("""
## It works

- a table of shots and a picture with three lines: the environment is ready
- the same `Plant` class drives the 3D factory in Isaac Sim, and later the data layer
""")

nb = nbf.v4.new_notebook(cells=cells, metadata=dict(kernelspec=dict(name="python3", display_name="Python 3", language="python")))
out = Path(__file__).resolve().parents[1] / "notebooks" / "02_check_the_setup.ipynb"
nbf.write(nb, out)
print("wrote", out)
