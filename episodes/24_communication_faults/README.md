# 24. Communication Faults

In episode 23 the sensors were wrong. Now the sensors are fine, and the network is not: the link
between the gateway and the broker goes down, delivers messages twice, and one device has a wrong
clock. Each of these leaves a different trace in the database.

- three faults on the way from the gateway to the broker
- an outage: every tag is silent at once, and shot numbers are missing
- duplicates: the same shot twice
- a wrong clock: an order of events that cannot be

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Three hours on a bad network

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 3 --faults link
```

- `reset` gives an empty database, as in episode 23
- `--faults link`: the plant runs as always; the gateway is started behind a bad link
- wait about three minutes, then check with `./scripts/plant status`

| Fault | When, after the first message | What happens |
|---|---|---|
| link down | 0.6 h to 0.7 h | no message reaches the broker; the messages of that time are lost |
| acknowledgements lost | 1.3 h to 1.6 h | every event is published a second time |
| clock of `VI-01` behind | from 2.1 h on | the time stamps of the inspection station are 75 seconds too early |

Where the faults sit:

```
plant  →  OPC UA server  →  gateway  →  [ bad link ]  →  MQTT broker  →  recorder  →  database
```

| | |
|---|---|
| the plant, the OPC UA server | not changed; every value is true |
| the gateway | not changed; it publishes as always |
| the bad link | a small Python class between the gateway and the MQTT client, `datalayer/gateway_faults.py` |
| a real network | is not disturbed: no cable is pulled and no packet is dropped. The class decides by the time stamp of each message what to do with it |
| Isaac Sim, sensors | Isaac Sim is not running; the values come from the Python process model, as before |

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `24_communication_faults.ipynb`

## 4. An outage

```python
per_minute = pd.read_sql('''
SELECT time_bucket('1 minute', time) AS minute, count(*) AS stored, count(DISTINCT equipment || tag) AS tags
FROM tag_values WHERE time > now() - interval '3 hours' GROUP BY minute ORDER BY minute
''', engine, index_col="minute")
```

- about 900 values are stored per minute; for about six minutes there are none
- one stuck sensor makes one tag silent (episode 23); a broken link makes every tag silent at the same time

```python
step = shots.groupby("machine_id")["shot_no"].diff()
holes = shots[step > 1]
```

- a shot number counts up by one; after the outage it jumps by seven: six or seven shots of each machine are missing
- the plant made them, and the database never heard of them
- a counter in the data is the cheapest way to see that something is missing

| Sent with | During an outage |
|---|---|
| QoS 0, the live values | lost |
| QoS 1, the events | a real gateway would keep them and send them later; our bad link drops them too, to keep the fault simple |

## 5. Duplicates

```python
twice = shots[shots.duplicated(["machine_id", "shot_no"], keep=False)]
shots.groupby("machine_id")["shot_no"].agg(["count", "nunique"])
```

- QoS 1 means at least once: when an acknowledgement is lost, the sender sends the message again
- 114 rows are 57 shots, each stored twice
- `count` says about 200 shots for `IMM-01`, `nunique` says about 180: a careless report counts 10 percent too many
- a row needs a natural key to find this: here machine and shot number

```python
shots = shots.drop_duplicates(["machine_id", "shot_no"])
inspections = inspections.drop_duplicates(["station_id", "inspect_no"])
```

## 6. A wrong clock

```python
belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
shots["expected_inspection"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
joined = pd.merge_asof(inspections.sort_values("time"), shots.sort_values("expected_inspection"),
                       left_on="time", right_on="expected_inspection", by="machine_id",
                       direction="nearest", suffixes=("_inspection", "_shot"))
joined["late_s"] = (joined["time_inspection"] - joined["expected_inspection"]).dt.total_seconds()
```

- the join of episode 22: an inspection happens one belt time after its shot
- for two hours the difference is -0.1 seconds; then it is -18 seconds for every part
- a part cannot be inspected before it reaches the camera: a clock is wrong
- the clock is 75 seconds behind; the join then takes the shot before, 57 seconds earlier, so the plot shows 18 and not 75
- no row is lost and no value is wrong, but every part is now attached to the wrong shot

| Fault | In the data | Found by |
|---|---|---|
| outage | all tags silent at the same time; holes in the shot numbers | values per minute; a counter that jumps |
| duplicates | the same key twice | `duplicated` on the natural key |
| wrong clock | an order of events that is physically impossible | a known delay between two devices |

## 7. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `datalayer/gateway_faults.py`: `LinkFault`, the list `LINK_FAULTS`, `BadLink`
- `scripts/plant`: `run --faults link` starts this gateway instead of `datalayer/gateway.py`
- `notebooks/24_communication_faults.ipynb`, written by `scripts/make_notebook_24.py`
- `tests/test_faults.py`

Episode 23-1 reads this code.
