# 23. Equipment Faults

Until now every value in the database was true. On a shop floor that is not so: sensors freeze,
wires break, somebody sets the wrong unit. In this episode three sensors of the plant report wrong
values for a while, and we find the traces in the data.

- three faults put into the plant: stuck, out of range, another unit
- out of range: limits for each tag
- stuck: silence in the live values, the same number again and again in the shot records
- another unit: a jump by a round factor
- what a fault does to a mean

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Three hours with faults

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 3 --faults equipment
```

- `reset` stops everything and deletes the stored data: the three hours of this episode must not mix with older runs
- `--faults equipment` puts three sensor faults into the run
- wait about three minutes, then check with `./scripts/plant status`

| Fault | Sensor | When, after the start | What is reported |
|---|---|---|---|
| signal frozen | `IMM-01` `MeltTemperature` | 0.5 h to 1.1 h | the value at the moment it froze |
| broken wire | `IMM-03` `MoldTemperature` | 1.5 h to 1.6 h | 3276.7 |
| new transmitter, set to bar | `HU-01` `Pressure` | from 2.2 h on | ten times the value: bar instead of MPa |

What is faulty and what is not:

| | |
|---|---|
| the plant | runs as always: the true temperatures and pressures are not changed, and the parts are as good as before |
| the reported value | passes `plant/faults.py` on its way into the OPC UA server; there it is replaced |
| the record of a shot | is filled by the same sensors, so it carries the wrong value too |
| sensors | there are none: the true values come from the Python process model, and the faults are a list in `plant/faults.py`. Isaac Sim is not running in this episode |

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `23_equipment_faults.ipynb`

## 4. Out of range

```python
limits = pd.DataFrame({
    "MoldTemperature": (10, 120), "MeltTemperature": (150, 320), "Pressure": (0, 200),
    "OilTemperature": (0, 100), "MotorCurrent": (0, 50),
}, index=["low", "high"]).T
```

- a range for each tag that is physically possible; values outside cannot be measurements
- the check finds one row: `IMM-03 MoldTemperature 3276.7`
- 3276.7 = 32767 / 10: the largest value of a signed 16-bit register, a common sign of a broken wire

Why only one row for six minutes?

- the data layer sends a value when it changes: OPC UA subscription, then MQTT, then the database (episodes 10 to 15)
- a value that stays the same is not sent again
- the shot records are events: they are always sent, and six of them carry 3276.7

## 5. Stuck

```python
gaps = live.sort_values("time").groupby("name")["time"].agg(lambda t: t.diff().max()).sort_values(ascending=False)
```

| Tag | Longest silence |
|---|---|
| `IMM-01 MeltTemperature` | 36 minutes |
| `IMM-03 MoldTemperature` | 6 minutes |
| every other tag | under a minute |

- a stuck value is inside its range: the limits do not see it
- in the live values it is silence: no change, so nothing is sent
- in the shot records it is the same number again and again: 37 shots with exactly the same melt temperature

| Where values come | A stuck sensor looks like |
|---|---|
| on change (live values) | a gap |
| every time (records, events) | no spread at all |

## 6. Another unit

```python
pressure = live[live["name"] == "HU-01 Pressure"].set_index("time")["value"]
pressure.plot()
```

- the level jumps from about 14 to about 140 within one second, and stays there
- the factor is 10.0: 1 MPa = 10 bar
- both levels are inside the range of 0 to 200: the limits do not see it
- nothing is silent, and the value moves: the check for stuck values does not see it either

## 7. What a fault does to a number

```python
imm3 = shots[shots["machine_id"] == "IMM-03"]["mold_temp_c"]
imm3.mean(), imm3[imm3 < 120].mean()
```

- six shots out of about 190 move the mean mold temperature of `IMM-03` from 60 to 160 degC
- every later number is built on these values: OEE, control charts, models

| Fault | In the data | Found by |
|---|---|---|
| out of range | an impossible value | limits for each tag |
| stuck | silence, or exactly the same value again and again | the longest gap of a tag; the spread in a window |
| another unit | a jump by a round factor that stays | the level before and after |

Episode 26 turns these into automatic checks.

## 8. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `plant/faults.py`: `SensorFault`, `SensorFaults`, the list `EQUIPMENT_FAULTS`
- `datalayer/fault_server.py`: `FaultServer` — the server of episode 12; measured values pass the faults on their way out
- `datalayer/run_plant.py`: the option `--faults equipment`
- `notebooks/23_equipment_faults.ipynb`, written by `scripts/make_notebook_23.py`
- `tests/test_faults.py`

Episode 23-1 reads this code.
