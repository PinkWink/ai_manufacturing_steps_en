"""Write notebooks/24_communication_faults.ipynb (the notebook of episode 24) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 24. Communication Faults

The plant ran for three hours with `--faults link`. The plant and its sensors were fine this time.
The network between the gateway and the broker was not.

1. an outage: nothing arrives
2. duplicates: a message arrives twice
3. a wrong clock: the time stamps of one device are shifted
""")

md("## 1. Read the data")
code("""
import sys
sys.path.insert(0, "..")            # the repository folder, one level above notebooks/
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine
from plant import layout

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True

shots = pd.read_sql("SELECT * FROM shots WHERE time > now() - interval '3 hours' ORDER BY time", engine)
inspections = pd.read_sql("SELECT * FROM inspections WHERE time > now() - interval '3 hours' ORDER BY time", engine)
len(shots), len(inspections)
""")

md("""
## 2. An outage

In episode 23 one stuck sensor made one tag silent. A broken link makes **every** tag silent at the same time.
We count the stored live values of each minute, all tags together.
""")
code("""
per_minute = pd.read_sql('''
SELECT time_bucket('1 minute', time) AS minute, count(*) AS stored, count(DISTINCT equipment || tag) AS tags
FROM tag_values WHERE time > now() - interval '3 hours' GROUP BY minute ORDER BY minute
''', engine, index_col="minute")
ax = per_minute["stored"].asfreq("1min", fill_value=0).plot(ylabel="values stored per minute")
""")
code("""
minutes = per_minute["stored"].asfreq("1min", fill_value=0)
silent = minutes[minutes == 0]
silent.index.min(), silent.index.max(), len(silent)
""")
md("""
For some minutes the database got nothing at all. The plant did not stop: the shot numbers prove it.
A shot number counts up by one. Where it jumps, shots are missing.
""")
code("""
step = shots.groupby("machine_id")["shot_no"].diff()
holes = shots[step > 1].assign(missing=(step[step > 1] - 1).astype(int))
holes[["time", "machine_id", "shot_no", "missing"]]
""")
md("""
These shots were made, but the database never heard of them. The live values of that time are lost for good:
they were sent with QoS 0. Nobody keeps them.
""")

md("""
## 3. Duplicates

An event is sent with QoS 1: **at least once**. If the acknowledgement gets lost, the sender sends the
message again, and the receiver has it twice. A shot has a natural key: machine and shot number.
""")
code("""
twice = shots[shots.duplicated(["machine_id", "shot_no"], keep=False)]
len(twice), twice[["time", "machine_id", "shot_no", "mold_temp_c"]].head(6)
""")
code("""
shots.groupby("machine_id")["shot_no"].agg(["count", "nunique"])
""")
md("""
`count` is what a careless report would say. `nunique` is how many shots there really were.
The cure is one line, if the table has a key:
""")
code("""
shots = shots.drop_duplicates(["machine_id", "shot_no"])
inspections = inspections.drop_duplicates(["station_id", "inspect_no"])
len(shots), len(inspections)
""")

md("""
## 4. A wrong clock

Every row carries the time of the device that produced it. In episode 22 we joined each inspection to its shot
with the time on the belt. If all clocks agree, an inspection happens exactly when the belt time says.
""")
code("""
belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
shots["expected_inspection"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
joined = pd.merge_asof(
    inspections.sort_values("time"), shots.sort_values("expected_inspection"),
    left_on="time", right_on="expected_inspection", by="machine_id",
    direction="nearest", suffixes=("_inspection", "_shot"))
joined["late_s"] = (joined["time_inspection"] - joined["expected_inspection"]).dt.total_seconds()
ax = joined.set_index("time_inspection")["late_s"].plot(style=".", ylabel="inspection later than expected (s)")
""")
code("""
joined.groupby(pd.Grouper(key="time_inspection", freq="30min"))["late_s"].median().round(1)
""")
md("""
From one moment on, every part is inspected about 18 seconds **before** it can have reached the camera.
Parts do not travel back in time: a clock is wrong. The clock of the inspection station is 75 seconds behind.
The join then picks the shot before, 57 seconds earlier, which is why the plot shows 18 seconds and not 75:
every part is now attached to the wrong shot.

The few single points far below are something else: inspections whose own shot is missing, at the very start
and right after the outage.

A wrong clock does not lose a single row. It quietly breaks every analysis that puts two devices side by side.
""")
md("""
| Fault | In the data | Found by |
|---|---|---|
| outage | all tags silent at the same time; holes in the shot numbers | values per minute; a counter that jumps |
| duplicates | the same key twice | `duplicated` on the natural key |
| wrong clock | an order of events that is physically impossible | a known delay between two devices |
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "24_communication_faults.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
