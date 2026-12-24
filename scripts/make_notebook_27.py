"""Write notebooks/27_oee.ipynb (the notebook of episode 27) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 27. OEE

One number for a machine and a shift: how much of what it could have made did it really make, in good parts?

**OEE = availability × performance × quality**

1. the shift: shots, inspections, planned time
2. availability: when did the machine stand?
3. performance: how fast did it run?
4. quality: how many parts were good?
5. OEE, and where the time went
""")

md("## 1. The shift")
code("""
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True

shots = pd.read_sql("SELECT * FROM shots ORDER BY time", engine).drop_duplicates(["machine_id", "shot_no"])
inspections = pd.read_sql("SELECT * FROM inspections ORDER BY time", engine).drop_duplicates(["station_id", "inspect_no"])
start, end = shots["time"].min().floor("min"), shots["time"].max().ceil("min")
start, end, len(shots), len(inspections)
""")
md("""
Two things the database does not know, because people decide them:

- the **planned stops**: a break of 30 minutes, four hours into the shift
- the **ideal cycle time**: 57 seconds, the cycle the machine is set up for
""")
code("""
IDEAL_CYCLE_S = 57.0
break_start = start + pd.Timedelta(hours=4)
break_end = break_start + pd.Timedelta(minutes=30)
planned_min = (end - start).total_seconds() / 60 - 30
round(planned_min)
""")

md("""
## 2. Availability

A running machine finishes a shot about every 57 seconds. A much longer time between two shots is a stop.
""")
code("""
shots = shots.sort_values(["machine_id", "time"])
gap = shots.groupby("machine_id")["time"].diff().dt.total_seconds()
stops = shots[gap > 2 * IDEAL_CYCLE_S].assign(minutes=((gap - IDEAL_CYCLE_S) / 60).round(1))
stops["from"] = stops["time"] - pd.to_timedelta(stops["minutes"], unit="min")
stops[["machine_id", "from", "time", "minutes"]].sort_values("from")
""")
md("""
Three stops are at the same time on all machines: the break. They are planned, so they do not count.
The others are downtime.
""")
code("""
during_break = (stops["from"] < break_end) & (stops["time"] > break_start)
down_min = stops[~during_break].groupby("machine_id")["minutes"].sum()
oee = pd.DataFrame({"planned_min": planned_min, "down_min": down_min}).fillna(0)
oee["run_min"] = oee["planned_min"] - oee["down_min"]
oee["availability"] = oee["run_min"] / oee["planned_min"]
oee.round(3)
""")

md("""
## 3. Performance

While it ran, did the machine make as many shots as the ideal cycle allows?
""")
code("""
oee["shots"] = shots.groupby("machine_id")["shot_no"].count()
oee["performance"] = oee["shots"] * IDEAL_CYCLE_S / 60 / oee["run_min"]
oee[["run_min", "shots", "performance"]].round(3)
""")
md("""
A value above 1 means: faster than the ideal cycle. Look at the cycle time over the shift to see who was fast, and when.
""")
code("""
cycle = shots.pivot_table(index=pd.Grouper(key="time", freq="10min"), columns="machine_id", values="cycle_time_s", aggfunc="mean")
ax = cycle.plot(ylabel="cycle time (s), 10-minute mean")
ax.axhline(IDEAL_CYCLE_S, color="gray", linestyle="--");
""")

md("""
## 4. Quality

The inspection station says pass or fail for every part, and which machine made it.
""")
code("""
verdict = inspections.groupby(["machine_id", "result"]).size().unstack(fill_value=0)
oee["good"], oee["bad"] = verdict["pass"], verdict["fail"]
oee["quality"] = oee["good"] / (oee["good"] + oee["bad"])
oee[["good", "bad", "quality"]].round(3)
""")

md("## 5. OEE")
code("""
oee["OEE"] = oee["availability"] * oee["performance"] * oee["quality"]
oee[["availability", "performance", "quality", "OEE"]].round(3)
""")
md("""
Where did the planned time go? Every loss can be written in minutes.

- downtime: the minutes the machine stood
- speed: the minutes lost (or won) against the ideal cycle
- defects: the minutes spent on parts that failed
""")
code("""
loss = pd.DataFrame({
    "downtime": oee["down_min"],
    "speed": oee["run_min"] - oee["shots"] * IDEAL_CYCLE_S / 60,
    "defects": oee["bad"] * IDEAL_CYCLE_S / 60,
})
ax = loss.plot.bar(ylabel="minutes of the shift", rot=0)
loss.round(1)
""")
md("""
The same OEE can hide very different days: one machine lost its time in one long stop,
another one ran all day and threw parts away.

OEE says how much was lost. The three factors say where to look. They do not say why:
the reason for a stop is not in this data, somebody has to write it down.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "27_oee.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
