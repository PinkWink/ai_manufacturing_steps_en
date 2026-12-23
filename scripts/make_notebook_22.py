"""Write notebooks/22_looking_at_the_process.ipynb (the notebook of episode 22) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 22. Looking at the Process

The plant has been running and every value went OPC UA → MQTT → TimescaleDB.
In this notebook we look at what the injection line did:

1. read shots and inspection results from the database
2. look at each molding condition: distribution, then over time
3. attach the inspection result to the shot it belongs to
4. see which condition goes with which defect
""")

md("## 1. Read the data")
code("""
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.6)
plt.rcParams["axes.grid"] = True
""")
md("""
`shots` has one row per finished shot. We take the last eight hours.
""")
code("""
shots = pd.read_sql("SELECT * FROM shots WHERE time > now() - interval '8 hours' ORDER BY time", engine)
shots.head()
""")
code("""
shots.shape
""")
code("""
shots.groupby("machine_id")["shot_no"].agg(["count", "min", "max"])
""")
md("""
`inspections` has one row per part that passed the camera. The station reads the machine number from a mark
molded into the part, but it does **not** know the shot number.
""")
code("""
inspections = pd.read_sql("SELECT * FROM inspections WHERE time > now() - interval '8 hours' ORDER BY time", engine)
inspections.head()
""")
code("""
inspections["defect_type"].value_counts()
""")

md("## 2. Molding conditions")
md("Six conditions describe a shot. `describe()` gives the first picture of each.")
code("""
conditions = ["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
shots[conditions].describe().round(2)
""")
md("A histogram for each condition, one color per machine.")
code("""
fig, axes = plt.subplots(2, 3, figsize=(13, 6))
for ax, name in zip(axes.flat, conditions):
    for machine, part in shots.groupby("machine_id"):
        ax.hist(part[name], bins=40, alpha=0.55, label=machine)
    ax.set_title(name)
axes[0, 0].legend()
plt.tight_layout()
""")
md("""
Most histograms have one hump. A second hump or a long tail means the machine did something else for a while.
A histogram cannot tell us **when**, so we draw the same values over time.
""")
code("""
def over_time(name):
    fig, ax = plt.subplots()
    for machine, part in shots.groupby("machine_id"):
        ax.plot(part["time"], part[name], ".", ms=3, label=machine)
    ax.set_ylabel(name)
    ax.legend(ncol=3)

over_time("mold_temp_c")
""")
code("""
over_time("cooling_time_s")
""")
code("""
over_time("hold_pressure_mpa")
""")
md("""
Single points are noisy. A rolling mean over 10 shots shows the level a machine is running at.
""")
code("""
fig, ax = plt.subplots()
for machine, part in shots.groupby("machine_id"):
    ax.plot(part["time"], part["mold_temp_c"].rolling(10).mean(), label=machine)
ax.set_ylabel("mold_temp_c, mean of 10 shots")
ax.legend(ncol=3);
""")

md("## 3. Which inspection result belongs to which shot?")
md("""
A part is inspected some time after its shot is finished: it rides the conveyor from its machine to the camera.
The belt runs at 0.08 m/s and each machine stands at a different distance, so each machine has its own delay.
Let us measure it: for every inspection, the time since the last shot of the same machine that could have made it.
""")
code("""
import sys
sys.path.insert(0, "..")          # the repository root, where the plant package is
from plant import layout

for machine in layout.MACHINE_IDS:
    print(machine, round(layout.travel_time_s(machine), 1), "s on the belt")
""")
md("""
`merge_asof` joins two time series: for each inspection it finds the shot whose *expected inspection time*
is closest. We add the belt time to the shot time first.
""")
code("""
belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
shots["expected_inspection"] = (shots["time"] + belt_time).astype(shots["time"].dtype)   # same time unit on both sides

joined = pd.merge_asof(
    inspections.sort_values("time"),
    shots.sort_values("expected_inspection"),
    left_on="time", right_on="expected_inspection",
    by="machine_id", direction="nearest", tolerance=pd.Timedelta("5s"),
    suffixes=("_inspection", "_shot"),
)
joined[["time_inspection", "machine_id", "shot_no", "time_shot", "result", "defect_type"]].tail()
""")
md("""
Check the join: no shot should be used twice. A few inspections at the very start have no shot: their shot
was finished just before our eight-hour window began.
""")
code("""
print("inspections without a shot:", joined["shot_no"].isna().sum())
print("shots used twice:", joined.dropna(subset=["shot_no"]).duplicated(["machine_id", "shot_no"]).sum())
(joined["time_inspection"] - joined["expected_inspection"]).dt.total_seconds().describe().round(2)
""")

md("## 4. Conditions and defects")
code("""
data = joined.dropna(subset=["shot_no"]).copy()
data["defective"] = data["result"] == "fail"
print("defect rate:", round(100 * data["defective"].mean(), 2), "%")
data.groupby("machine_id")["defective"].agg(["sum", "count", "mean"]).round(3)
""")
md("When did the defects happen? Count them per 10 minutes and machine.")
code("""
per_10min = (data.groupby([pd.Grouper(key="time_shot", freq="10min"), "machine_id"])["defective"]
             .sum().unstack("machine_id"))
per_10min.plot(drawstyle="steps-post")
plt.ylabel("defective parts per 10 min");
""")
md("Now the same time series as before, with the defective shots marked.")
code("""
colors = dict(flow_mark="tab:red", sink_mark="tab:purple", short_shot="black")

def over_time_with_defects(name):
    fig, ax = plt.subplots()
    ax.plot(data["time_shot"], data[name], ".", ms=2, color="lightgray")
    for defect, part in data[data["defective"]].groupby("defect_type"):
        ax.plot(part["time_shot"], part[name], "o", ms=4, color=colors[defect], label=defect)
    ax.set_ylabel(name)
    ax.legend(ncol=3)

over_time_with_defects("mold_temp_c")
""")
code("""
over_time_with_defects("cooling_time_s")
""")
code("""
over_time_with_defects("hold_pressure_mpa")
""")
md("""
Each defect has its own condition. A box plot per defect type shows it without the time axis.
""")
code("""
fig, axes = plt.subplots(2, 3, figsize=(13, 6.5))
order = ["none", "flow_mark", "sink_mark", "short_shot"]
for ax, name in zip(axes.flat, conditions):
    groups = [data.loc[data["defect_type"] == d, name] for d in order]
    ax.boxplot(groups, tick_labels=order, showfliers=False)
    ax.set_title(name)
    ax.tick_params(axis="x", labelsize=8)
plt.tight_layout()
""")
md("And as numbers: the mean of each condition for each defect type.")
code("""
data.groupby("defect_type")[conditions].mean().round(1).loc[order]
""")
md("""
## What we saw

- flow marks came with a **cold mold**
- sink marks came with **short cooling** or **low holding pressure**
- short shots came with **low injection pressure and cold melt** together
- the join between inspection and shot needs the belt delay of each machine

In the next episodes we break things on purpose and find the traces in the data.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata=dict(kernelspec=dict(name="python3", display_name="Python 3", language="python")))
out = Path(__file__).resolve().parents[1] / "notebooks" / "22_looking_at_the_process.ipynb"
nbf.write(nb, out)
print("wrote", out)
