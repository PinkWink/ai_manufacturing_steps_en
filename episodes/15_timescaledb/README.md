# 15. Storing Data in TimescaleDB

The broker keeps no history: a message that nobody stores is gone. In this episode a recorder
subscribes to everything the gateway publishes and writes it into a database, and we ask the
database questions in SQL.

- TimescaleDB in a container
- five tables: one for values, four for events
- the plant without Isaac Sim, and three hours of history in three minutes
- queries: the last shots, failed parts per machine, an average per 15 minutes, the alarms

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Start the broker and the database

```bash
./scripts/plant up mqtt db
```

- the first start downloads the image of TimescaleDB
- TimescaleDB is PostgreSQL with an extension for time series: everything that speaks PostgreSQL can use it
- the database listens on `127.0.0.1:5432`, on this computer only; user, password and database are all `plant`

## 3. The tables

```bash
./scripts/plant sql "\dt"
```

| Table | One row is | Comes from the topic |
|---|---|---|
| `tag_values` | one value of one tag at one time | `plant/<area>/<equipment>/<group>/<tag>` |
| `shots` | one finished shot, a column for each condition | `.../events/shot` |
| `inspections` | one inspected part | `.../events/inspection` |
| `paint_panels` | one painted panel | `.../events/paint_panel` |
| `alarms` | one change of an alarm | `.../events/alarm` |

- `./scripts/plant sql "query"` runs one query; without a query it opens the `psql` prompt (`\q` leaves it)
- `tag_values` is a long, narrow table: time, equipment, tag, value. A new tag needs no new column
- an event table is wide: the fields of an event belong together, so they stay in one row
- every table is a hypertable: TimescaleDB splits it into chunks by time; a query for the last hour reads only the last chunk
- the tables are created from `datalayer/schema.sql` when the database starts for the first time

## 4. Run the plant without Isaac Sim

```bash
./scripts/plant run --backfill 3
```

```
started: plant, gateway, recorder   logs: data/logs/
```

| Program | What it does |
|---|---|
| plant | the process model of `plant/` and the OPC UA server of episode 12 — no 3D, no window |
| gateway | OPC UA → MQTT (episode 14) |
| recorder | MQTT → database: subscribes to `plant/#`, inserts one row for each message |

- the three programs run in the background and write their logs to `data/logs/`
- `--backfill 3`: the plant first produces the last three hours at 60 times real speed, about three minutes; then it goes on in real time
- here plant time is the real clock: the rows end at "now"
- this plant has trouble built in: between hour 1.2 and hour 2.0 of a shift the cooling water valve of `IMM-02` sticks

```bash
./scripts/plant status
```

- which containers and programs run, and how many rows each table has; run it again and the numbers have grown

The values come from the Python process model in `plant/`. Isaac Sim draws the same model in 3D; it does not measure these values with sensors of its own.

## 5. Ask the database

The last shots:

```bash
./scripts/plant sql "SELECT time, machine_id, shot_no, cycle_time_s FROM shots ORDER BY time DESC LIMIT 5"
```

Failed parts per machine:

```bash
./scripts/plant sql "SELECT machine_id, count(*) AS parts, count(*) FILTER (WHERE result = 'fail') AS failed FROM inspections GROUP BY machine_id ORDER BY machine_id"
```

The mold temperature of `IMM-02`, averaged over 15 minutes:

```bash
./scripts/plant sql "SELECT time_bucket('15 minutes', time) AS t, round(avg(mold_temp_c)::numeric, 1) AS mold FROM shots WHERE machine_id = 'IMM-02' GROUP BY t ORDER BY t"
```

- `time_bucket` is a function of TimescaleDB: it cuts time into pieces of equal length
- about 60 degC, and for 45 minutes about 54 degC: the sticking valve

The alarms:

```bash
./scripts/plant sql "SELECT time, equipment, alarm, state FROM alarms ORDER BY time"
```

- `MoldTemperatureLow` of `IMM-02`: `Alarm` when the valve sticks, `Normal` when it is free again

## 6. Stop

```bash
./scripts/plant stop
./scripts/plant down
```

- `stop` ends plant, gateway and recorder; `down` stops the containers
- the data stays: it lives in a Docker volume, and the next `up` finds it again

## Code

- `datalayer/schema.sql`: the tables
- `datalayer/recorder.py`: the recorder
- `datalayer/run_plant.py`: the plant without Isaac Sim
- `datalayer/docker-compose.yml`: the service `db`

Episode 16-1 reads this code.
