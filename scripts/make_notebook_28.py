"""Write notebooks/28_spc_control_charts.ipynb (the notebook of episode 28) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 28. SPC Control Charts

Every process moves a little, all the time. A control chart separates that normal movement from a real change,
and it says **when** the change began.

1. one condition of one machine, shot by shot
2. subgroups: the mean and the range of five shots
3. control limits from a calm hour
4. the chart over the whole shift
5. a second rule: eight in a row
6. another machine, another condition
""")

md("## 1. One condition, shot by shot")
code("""
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True

shots = pd.read_sql("SELECT * FROM shots ORDER BY time", engine).drop_duplicates(["machine_id", "shot_no"])
imm2 = shots[shots["machine_id"] == "IMM-02"].set_index("time")
ax = imm2["mold_temp_c"].plot(style=".", markersize=3, ylabel="mold temperature (degC)", title="IMM-02, every shot")
""")
md("""
The points scatter by a degree or two all the time. Once, something else happens. Where exactly does it start?
With single points that is hard to say.
""")

md("""
## 2. Subgroups

We take the shots five at a time. For each group of five: the **mean**, and the **range**, largest minus smallest.
A mean of five is steadier than a single value, so a small shift shows earlier.
""")
code("""
N = 5
def subgroups(series, n=N):
    frame = pd.DataFrame({"value": series.values, "time": series.index, "group": [i // n for i in range(len(series))]})
    out = frame.groupby("group").agg(mean=("value", "mean"), range=("value", lambda x: x.max() - x.min()),
                                     size=("value", "size"), time=("time", "last"))
    return out[out["size"] == n].set_index("time")[["mean", "range"]]

groups = subgroups(imm2["mold_temp_c"])
groups.head()
""")

md("""
## 3. Control limits from a calm hour

The limits come from the process itself, from a time when it ran as it should: here the first hour of the shift.

- center line: the mean of the subgroup means
- limits: center ± A2 × mean range. For subgroups of five, A2 = 0.577
- that is three standard deviations of a subgroup mean, estimated from the ranges
""")
code("""
A2, D4 = 0.577, 2.114                       # constants for subgroups of 5
calm = groups[groups.index < groups.index[0] + pd.Timedelta(hours=1)]
center, mean_range = calm["mean"].mean(), calm["range"].mean()
ucl, lcl = center + A2 * mean_range, center - A2 * mean_range
round(lcl, 2), round(center, 2), round(ucl, 2), len(calm)
""")
md("""
These are **control limits**, not tolerances from a drawing. A tolerance says what the customer accepts.
A control limit says what this process does when nothing has changed.
""")

md("## 4. The chart over the whole shift")
code("""
def chart(groups, center, lcl, ucl, title):
    out = groups[(groups["mean"] > ucl) | (groups["mean"] < lcl)]
    ax = groups["mean"].plot(style=".-", markersize=4, linewidth=0.6, ylabel="mean of 5 shots", title=title)
    for y, style in ((center, "-"), (lcl, "--"), (ucl, "--")):
        ax.axhline(y, color="gray", linestyle=style)
    if len(out):
        out["mean"].plot(ax=ax, style="o", color="red", markersize=4)
    return out

out = chart(groups, center, lcl, ucl, "IMM-02 mold temperature: X-bar chart")
""")
code("""
first = out.index[0]
first, len(out), round(out["mean"].iloc[0], 2)
""")
md("""
The first red point: the first group of five whose mean is outside the limits. That is the moment to go to the machine.
How many failed parts had this machine made by then?
""")
code("""
inspections = pd.read_sql("SELECT * FROM inspections ORDER BY time", engine).drop_duplicates(["station_id", "inspect_no"])
bad = inspections[(inspections["machine_id"] == "IMM-02") & (inspections["result"] == "fail")]
episode = bad[(bad["time"] > first - pd.Timedelta(minutes=30)) & (bad["time"] < first + pd.Timedelta(hours=1))]
(episode["time"] < first).sum(), (episode["time"] >= first).sum()
""")
md("""
All failed parts of this episode came **after** the chart gave its signal.
The chart looks at the cause, the mold temperature. The inspection sees the effect, and later.
""")

md("""
## 5. A second rule: eight in a row

A point outside the limits is the loudest signal. A quieter one: eight means in a row on the same side of the
center line. By chance that is as unlikely as tossing eight heads in a row.
""")
code("""
side = (groups["mean"] > center).astype(int) - (groups["mean"] < center).astype(int)
run = side.groupby((side != side.shift()).cumsum()).cumcount() + 1
eight = groups[run == 8]
eight.index[:3].tolist(), first
""")
md("""
Two hits. The first one is the cold mold again, but later than the red point: this change was fast, so the
simple rule was quicker. The run rule is made for the other case, a small shift that never leaves the limits.

The second hit is in a time when nothing was wrong. With more than a hundred groups, eight in a row happens
by chance now and then. Every extra rule finds more, and cries wolf more.
""")

md("## 6. Another machine, another condition")
code("""
imm1 = shots[shots["machine_id"] == "IMM-01"].set_index("time")
g1 = subgroups(imm1["hold_pressure_mpa"])
calm1 = g1[g1.index < g1.index[0] + pd.Timedelta(hours=1)]
c1, r1 = calm1["mean"].mean(), calm1["range"].mean()
out1 = chart(g1, c1, c1 - A2 * r1, c1 + A2 * r1, "IMM-01 holding pressure: X-bar chart")
out1.index[0], len(out1)
""")
md("""
The same few lines work for any measured condition: subgroups, limits from a calm time, and two rules.

With limits at three standard deviations, about 3 points in 1000 fall outside by chance. A single red point
is a reason to look, not yet a proof.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "28_spc_control_charts.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
