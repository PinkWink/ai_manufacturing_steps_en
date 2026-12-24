# 21. Reading Factory Data in a Notebook

Part 6 looks at the data. The plant has stored its values in TimescaleDB since episode 15.
In this episode a notebook reads them: first as tables, then as the first two figures.

- three hours of data, without Isaac Sim
- pandas reads the result of an SQL query
- `shots`: one row per shot
- `tag_values`: one tag as a curve
- three machines in one figure, with `time_bucket` and `pivot`

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Make three hours of data

```bash
./scripts/plant up mqtt db
./scripts/plant run --backfill 3
```

- `up mqtt db`: the broker and the database of part 4; Grafana is not needed here
- `run` starts the plant without Isaac Sim, the gateway and the recorder, as in episode 15
- `--backfill 3`: the plant first produces the last three hours at 60 times the speed, then goes on in real time
- wait about three minutes

```bash
./scripts/plant status
```

- about 570 shots after three hours: three machines, one shot per machine in a little less than a minute

Where the values come from:

| | |
|---|---|
| plant | the Python process model of part 2, `plant/` |
| Isaac Sim | not running in this episode; it only draws the plant, and the model does not need it |
| sensors | none: every temperature, pressure and inspection result is computed by the model |
| trouble | the model has a list of disturbances that repeat every eight hours of plant time, `plant/scenarios.py` |

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- JupyterLab opens in the browser; open `21_reading_factory_data.ipynb`
- `Shift + Enter` runs a cell and moves to the next one

## 4. Connect

```python
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
```

| Part of the address | Meaning |
|---|---|
| `postgresql+psycopg` | the kind of database, and the Python driver |
| `plant:plant` | user and password, set in `datalayer/docker-compose.yml` |
| `127.0.0.1:5432` | this computer, the port of PostgreSQL |
| `/plant` | the name of the database |

- `pd.read_sql(query, engine)` sends one query and returns the answer as a `DataFrame`, the table of pandas

## 5. What is in the database

| Table | One row is | Rows after three hours |
|---|---|---|
| `tag_values` | one live value of one tag | about 170 000 |
| `shots` | one finished shot | about 570 |
| `inspections` | one inspected part | about 570 |
| `alarms` | one change of an alarm | a few |

- your numbers are larger if the database already held data from earlier episodes
- the times are stored in UTC

## 6. Shots as a table

```python
shots = pd.read_sql("SELECT * FROM shots WHERE time > now() - interval '3 hours' ORDER BY time", engine)
shots.head()
```

| Call | Gives |
|---|---|
| `shots.head()` | the first five rows |
| `shots.shape` | rows and columns |
| `shots.groupby("machine_id")["shot_no"].agg(["count", "min", "max"])` | one line per machine |
| `shots[[...]].describe()` | mean, spread, smallest and largest value of each column |

- one row per shot, one column per molding condition: a wide table

## 7. One tag as a curve

```python
query = '''
SELECT time, value FROM tag_values
WHERE equipment = 'IMM-01' AND tag = 'Process/MoldTemperature' AND time > now() - interval '10 minutes'
ORDER BY time
'''
mold = pd.read_sql(query, engine, index_col="time")
mold["value"].plot()
```

- `tag_values` is a long table: the name of the tag is in a column, so the query has to say which tag
- `index_col="time"`: the time becomes the index of the table, and `plot` uses it as the horizontal axis
- the curve has one tooth per shot: the mold warms up when the plastic comes in, then cools down

## 8. Three machines, three hours

```python
query = '''
SELECT time_bucket('1 minute', time) AS minute, equipment, avg(value) AS mold_temp
FROM tag_values
WHERE tag = 'Process/MoldTemperature' AND time > now() - interval '3 hours'
GROUP BY minute, equipment ORDER BY minute
'''
long = pd.read_sql(query, engine)
wide = long.pivot(index="minute", columns="equipment", values="mold_temp")
wide.plot()
```

| Step | Rows |
|---|---|
| the live values of three hours, three machines | about 32 000 |
| after `time_bucket('1 minute', ...)` and `avg` | about 540: one per minute and machine |
| after `pivot` | about 180: one per minute, one column per machine |

- let the database do the averaging: only the result travels to the notebook
- `pivot` turns the long table into a wide one
- one of the three curves leaves the others for a while; the next episode looks at why

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

- `stop` ends the plant, the gateway and the recorder; `down` stops the containers, the stored data stays

## Code

- `notebooks/21_reading_factory_data.ipynb`: the notebook
- `scripts/make_notebook_21.py`: writes the notebook; change the cells there
- `datalayer/schema.sql`: the tables
