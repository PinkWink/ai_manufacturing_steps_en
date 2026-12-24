# 27. OEE

Part 7 uses the data. The first question of a plant manager is not about a temperature: how much
of what this machine could have made did it really make? OEE answers that with one number, and
with three factors that say where the rest went.

- a shift of eight hours with stops
- availability, performance, quality
- OEE of each machine
- the losses in minutes

OEE = overall equipment effectiveness = availability × performance × quality

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. One shift with stops

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 8 --stops
```

- `--backfill 8`: a whole shift, eight hours; wait about eight minutes
- `--stops`: machines stand still for a while

| Stop | Machine | When, into the shift | Planned |
|---|---|---|---|
| ejector jammed | `IMM-01` | 1 h 36 min, for 24 min | no |
| lunch break | all | 4 h, for 30 min | yes |
| waiting for material | `IMM-03` | 5 h 36 min, for 12 min | no |
| mold cleaning | `IMM-02` | 7 h, for 15 min | no |

- the disturbances of the earlier episodes are in this shift too: a cold mold, a short cooling time, low holding pressure
- as before, all of this is the Python process model, `plant/scenarios.py`; Isaac Sim is not running and there are no sensors

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `27_oee.ipynb`

## 4. Two things the database does not know

| | Here | Who decides |
|---|---|---|
| planned production time | the shift minus the break of 30 minutes | the production plan |
| ideal cycle time | 57 s | the setup of the machine and the mold |

- OEE compares what happened with what was planned; the plan is not in the sensor data

## 5. Availability

availability = run time / planned production time

```python
gap = shots.groupby("machine_id")["time"].diff().dt.total_seconds()
stops = shots[gap > 2 * IDEAL_CYCLE_S]
```

- a running machine finishes a shot about every 57 s; a gap of more than two cycles is a stop
- three stops are at the same time on all machines: the break. Planned stops do not count
- the rest is downtime: 24, 15 and 11 minutes

| Machine | Planned | Down | Run | Availability |
|---|---|---|---|---|
| `IMM-01` | 458 min | 24 min | 434 min | 0.95 |
| `IMM-02` | 458 min | 15 min | 443 min | 0.97 |
| `IMM-03` | 458 min | 11 min | 447 min | 0.98 |

- your numbers differ by a few minutes: the shift of the notebook is the time from the first to the last shot in the database

## 6. Performance

performance = ideal cycle time × number of shots / run time

- while it ran, did the machine make as many shots as the ideal cycle allows?
- here all three are close to 1.00
- above 1 means faster than the ideal cycle: `IMM-03` ran with a shorter cooling time for a while

## 7. Quality

quality = good parts / all parts

```python
verdict = inspections.groupby(["machine_id", "result"]).size().unstack(fill_value=0)
```

| Machine | Good | Bad | Quality |
|---|---|---|---|
| `IMM-01` | 442 | 13 | 0.97 |
| `IMM-02` | 441 | 24 | 0.95 |
| `IMM-03` | 438 | 35 | 0.93 |

- the machine that was fastest made the most bad parts: the short cooling time gives sink marks (episode 22)

## 8. OEE and the losses

| Machine | Availability | Performance | Quality | OEE |
|---|---|---|---|---|
| `IMM-01` | 0.95 | 1.00 | 0.97 | 0.92 |
| `IMM-02` | 0.97 | 1.00 | 0.95 | 0.92 |
| `IMM-03` | 0.98 | 1.01 | 0.93 | 0.91 |

```python
loss = pd.DataFrame({
    "downtime": oee["down_min"],
    "speed": oee["run_min"] - oee["shots"] * IDEAL_CYCLE_S / 60,
    "defects": oee["bad"] * IDEAL_CYCLE_S / 60,
})
```

| Machine | Downtime | Speed | Defects |
|---|---|---|---|
| `IMM-01` | 24 min | -1 min | 12 min |
| `IMM-02` | 15 min | -1 min | 23 min |
| `IMM-03` | 11 min | -3 min | 33 min |

- three machines with almost the same OEE, and three different days: one long stop, or many bad parts
- every loss is written in minutes of the shift, so they can be compared
- a negative speed loss is time won against the ideal cycle

What OEE does not say:

- why a machine stood: the reason of a stop is not in this data; somebody has to enter it
- whether the plan was good: a long break or a slow ideal cycle makes OEE look better
- 0.92 is high. Many real plants are far below; a value from a simulation with few stops is no benchmark

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `notebooks/27_oee.ipynb`, written by `scripts/make_notebook_27.py`
- `plant/scenarios.py`: `Stop`, `DAY_STOPS`, `ShiftWithStops`
- `datalayer/run_plant.py`: the option `--stops`
