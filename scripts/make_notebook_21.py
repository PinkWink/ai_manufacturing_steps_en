"""Write notebooks/21_reading_factory_data.ipynb (the notebook of episode 21) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 21. Reading Factory Data in a Notebook

The plant runs, and its values are stored in TimescaleDB (episode 15). Here we read them with Python.

1. connect to the database
2. the tables, and how much is in them
3. `shots`: one row per shot, as a table
4. `tag_values`: one tag as a curve
5. three machines in one figure
""")

md("""
## 1. Connect

`pandas` reads the result of an SQL query into a table, a `DataFrame`. `sqlalchemy` makes the connection.
The address is the one of episode 15: user `plant`, password `plant`, database `plant`, on this computer.
""")
code("""
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
plt.rcParams["figure.figsize"] = (11, 3.6)
plt.rcParams["axes.grid"] = True
""")

md("## 2. What is in the database")
code("""
tables = ["tag_values", "shots", "inspections", "alarms"]
counts = [pd.read_sql(f"SELECT count(*) AS rows, min(time) AS first, max(time) AS last FROM {t}", engine).assign(table=t)
          for t in tables]
pd.concat(counts).set_index("table")
""")
md("""
- `tag_values`: every live value, one row per value: a long table
- `shots`, `inspections`, `alarms`: one row per thing that happened
- the times are stored in UTC
""")

md("## 3. Shots as a table")
code("""
shots = pd.read_sql("SELECT * FROM shots WHERE time > now() - interval '3 hours' ORDER BY time", engine)
shots.head()
""")
code("""
shots.shape
""")
md("One row per shot, one column per condition. How many shots did each machine make?")
code("""
shots.groupby("machine_id")["shot_no"].agg(["count", "min", "max"])
""")
md("`describe` gives the first overview of the numbers: mean, spread, smallest and largest value.")
code("""
shots[["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "cycle_time_s"]].describe().round(2)
""")

md("""
## 4. One tag as a curve

`tag_values` is long: the name of the tag is in a column. We ask for one tag of one machine, the last ten minutes.
""")
code("""
query = '''
SELECT time, value FROM tag_values
WHERE equipment = 'IMM-01' AND tag = 'Process/MoldTemperature' AND time > now() - interval '10 minutes'
ORDER BY time
'''
mold = pd.read_sql(query, engine, index_col="time")
mold.tail()
""")
code("""
ax = mold["value"].plot()
ax.set_ylabel("mold temperature (degC)")
ax.set_title("IMM-01, the last ten minutes");
""")
md("The mold warms up when the hot plastic comes in and cools down again: one tooth per shot.")

md("""
## 5. Three machines, three hours

Three hours of live values are many rows. The database can make them fewer: `time_bucket` puts the rows into
one-minute boxes, and `avg` gives one number per box. Only that result travels to the notebook.
""")
code("""
query = '''
SELECT time_bucket('1 minute', time) AS minute, equipment, avg(value) AS mold_temp
FROM tag_values
WHERE tag = 'Process/MoldTemperature' AND time > now() - interval '3 hours'
GROUP BY minute, equipment ORDER BY minute
'''
long = pd.read_sql(query, engine)
long.head()
""")
md("Still a long table: one row per minute and machine. `pivot` turns it into a wide one: one column per machine.")
code("""
wide = long.pivot(index="minute", columns="equipment", values="mold_temp")
wide.tail()
""")
code("""
ax = wide.plot()
ax.set_ylabel("mold temperature (degC), one-minute average")
ax.set_title("Three machines, the last three hours");
""")
md("""
One machine is not like the others. Which one, and since when? In the next episode we look closer:
distributions, the conditions over time, and which condition goes with which defect.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "21_reading_factory_data.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
