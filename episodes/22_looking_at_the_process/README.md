# 22. Looking at the Process

The plant has been running and every value went OPC UA → MQTT → TimescaleDB. In this episode we
open a notebook and look at what the injection line did during the last eight hours.

- distribution of each molding condition, then the same values over time
- attach every inspection result to the shot it belongs to
- which condition goes with which defect

Where the values come from: the Python process model of part 2, `plant/`. Isaac Sim is not running
in this episode, and no Isaac Sim sensor is involved: every molding condition and every inspection
result is computed by the model.

## 1. Before you start

The data layer has to be running, with eight hours of data in the database.

```bash
cd ~/ai_manufacturing_steps_en
git pull
./scripts/plant up
./scripts/plant run --backfill 8
```

- `up` starts the MQTT broker, TimescaleDB and Grafana (episodes 13 to 16)
- `run --backfill 8` first produces the last eight hours at 60 times speed, then goes on in real time
- the backfill takes about eight minutes; `./scripts/plant status` shows how many shots are stored

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- JupyterLab opens in the browser, in the folder `notebooks`
- if no browser opens, copy the URL with the token from the terminal
- open `22_looking_at_the_process.ipynb` and run the cells one by one with `Shift + Enter`

## 3. What the notebook does

| Part | Cells | What to look for |
|---|---|---|
| 1. Read the data | `pd.read_sql` on `shots` and `inspections` | one row per shot, one row per inspected part |
| 2. Molding conditions | `describe()`, histograms, values over time | a second hump in a histogram; when it happened |
| 3. Inspection → shot | `merge_asof` with the belt time of each machine | no shot used twice |
| 4. Conditions and defects | defects per 10 minutes, marked time series, box plots | each defect has its own condition |

## 4. The join in one picture

| Machine | Distance to the camera | Time on the belt |
|---|---|---|
| `IMM-01` | 11.5 m | 143.8 s |
| `IMM-02` | 7.5 m | 93.8 s |
| `IMM-03` | 3.5 m | 43.8 s |

- the belt runs at 0.08 m/s
- the inspection station knows the machine, but not the shot number
- expected inspection time = shot time + time on the belt; `merge_asof` takes the nearest one

## 5. Stop

- close the browser tab, then press `Ctrl + C` twice in the terminal
- `./scripts/plant stop` stops the plant, the gateway and the recorder; `./scripts/plant down` stops the containers

## Files

- `notebooks/22_looking_at_the_process.ipynb`: the notebook
- `scripts/make_notebook_22.py`: writes the notebook file
- `plant/layout.py`: positions on the line and `travel_time_s()`
- `datalayer/schema.sql`: the tables `shots` and `inspections`
