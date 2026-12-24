"""Write notebooks/23_equipment_faults.ipynb (the notebook of episode 23) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 23. Equipment Faults

The plant ran for three hours with `--faults equipment`: three sensors reported wrong values for a while.
The plant itself ran as always. We look for the traces in the data.

1. a value that cannot be: out of range
2. a value that does not move: stuck
3. a value in another unit
4. what a fault does to a number
""")

md("## 1. Read the data")
code("""
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True

live = pd.read_sql("SELECT time, equipment, tag, value FROM tag_values WHERE value IS NOT NULL AND time > now() - interval '3 hours' ORDER BY time", engine)
live["name"] = live["equipment"] + " " + live["tag"].str.replace("Process/", "")
live.shape
""")
md("All live values of three hours, in the long form. `name` is the machine and the tag in one column.")

md("""
## 2. Out of range

Every value has a range that is physically possible. A mold is not at 3000 degrees. We write the ranges down
and look for values outside.
""")
code("""
limits = pd.DataFrame({
    "MoldTemperature": (10, 120), "MeltTemperature": (150, 320), "Pressure": (0, 200),
    "OilTemperature": (0, 100), "MotorCurrent": (0, 50),
}, index=["low", "high"]).T
limits
""")
code("""
live["short"] = live["tag"].str.replace("Process/", "")
checked = live.merge(limits, left_on="short", right_index=True)
outside = checked[(checked["value"] < checked["low"]) | (checked["value"] > checked["high"])]
outside[["time", "name", "value"]]
""")
md("""
3276.7 is not a temperature. It is the largest number a 16-bit register can hold, divided by ten:
what many transmitters send when the wire is broken.

But only **one** row? The data layer sends a value when it **changes** (the subscription of episode 10).
A value that stays the same is not sent again. So how long did this last? The records of the shots tell:
""")
code("""
shots = pd.read_sql("SELECT * FROM shots WHERE time > now() - interval '3 hours' ORDER BY time", engine)
shots[shots["mold_temp_c"] > 120][["time", "machine_id", "shot_no", "mold_temp_c", "melt_temp_c"]]
""")
md("Six shots, six minutes. The record of a shot is filled by the same sensor, and a record is always sent.")

md("""
## 3. Stuck

A stuck value is inside its range, so the limits do not see it. And because nothing changes, nothing is sent:
in the live values a stuck sensor is **silence**. We measure the longest silence of every tag.
""")
code("""
gaps = live.sort_values("time").groupby("name")["time"].agg(lambda t: t.diff().max()).sort_values(ascending=False)
gaps.head(4)
""")
md("""
Most tags are never silent for more than a few seconds. Two were silent for minutes: the broken wire we already
know, six minutes, and one more.
""")
code("""
melt = live[live["name"] == "IMM-01 MeltTemperature"].set_index("time")["value"]
ax = melt.plot(style=".", markersize=2, ylabel="melt temperature (degC)", title="IMM-01: every point is one stored value")
silent = melt.index.to_series().diff().idxmax()
ax.axvspan(silent - gaps["IMM-01 MeltTemperature"], silent, color="red", alpha=0.15);
""")
md("The red band has no points at all. In the records of the shots the same time looks different:")
code("""
imm1 = shots[shots["machine_id"] == "IMM-01"].set_index("time")["melt_temp_c"]
frozen = imm1[imm1.diff() == 0]                      # exactly the value of the shot before
ax = imm1.plot(style=".-", ylabel="melt temperature of the shot (degC)", title="IMM-01: one point per shot")
ax.axvspan(frozen.index.min(), frozen.index.max(), color="red", alpha=0.15)
len(frozen), frozen.iloc[0]
""")
md("""
More than thirty shots in a row with exactly the same melt temperature. A real measurement never does that.
The signal is alive, but nothing is measured.

Two signs of a stuck sensor: a **gap** where values come on change, and **no spread** where they come every time.
""")

md("""
## 4. Another unit

The third fault is the hardest to see in a table.
""")
code("""
pressure = live[live["name"] == "HU-01 Pressure"].set_index("time")["value"]
pressure.plot(ylabel="HU-01 Pressure", title="hydraulic unit");
""")
code("""
jump = pressure[pressure > 100].index.min()
before, after = pressure[:jump].iloc[:-1].median(), pressure[jump:].median()
jump, round(before, 2), round(after, 2), round(after / before, 2)
""")
md("""
From one second to the next the level is ten times higher, and it stays there. Ten is not a coincidence:
1 MPa is 10 bar. Somebody replaced the transmitter, and the new one reports bar.
Both values are inside our range of 0 to 200, so the range check did not see it.
""")

md("""
## 5. What a fault does to a number

Why look for this at all? Because every number we compute later is built on these values.
""")
code("""
imm3 = shots[shots["machine_id"] == "IMM-03"]["mold_temp_c"]
round(imm3.mean(), 1), round(imm3[imm3 < 120].mean(), 1)
""")
md("""
Six shots out of about 190 move the mean mold temperature from 60 to about 160 degrees.

| Fault | In the data | Found by |
|---|---|---|
| out of range | an impossible value | limits for each tag |
| stuck | silence, or exactly the same value again and again | the longest gap of a tag; the spread in a window |
| unit | a jump by a round factor that stays | comparing the level before and after |

In episode 26 these three become automatic checks.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "23_equipment_faults.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
