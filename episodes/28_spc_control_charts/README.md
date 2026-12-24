# 28. SPC Control Charts

OEE looked back at a whole shift. A control chart looks at the process while it runs: it separates
the normal scatter of a value from a real change, and it shows when the change began.

SPC = statistical process control

- subgroups of five shots: mean and range
- control limits from a calm hour
- the X-bar chart over a shift
- two rules: a point outside the limits, eight in a row on one side
- control limits are not tolerances

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. One shift

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 8
```

- eight hours without stops and without faults in the data; wait about eight minutes
- the process itself has its disturbances, as in episode 22: a cold mold on `IMM-02`, low holding pressure on `IMM-01`
- all values come from the Python process model, `plant/`; Isaac Sim is not running and there are no sensors

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `28_spc_control_charts.ipynb`

## 4. Subgroups

```python
N = 5
def subgroups(series, n=N):
    frame = pd.DataFrame({"value": series.values, "time": series.index, "group": [i // n for i in range(len(series))]})
    out = frame.groupby("group").agg(mean=("value", "mean"), range=("value", lambda x: x.max() - x.min()),
                                     size=("value", "size"), time=("time", "last"))
    return out[out["size"] == n].set_index("time")[["mean", "range"]]
```

- the shots are taken five at a time; each group gives a mean and a range, largest minus smallest
- the mean of five scatters less than a single value, so a small shift shows earlier
- one group of five shots is about five minutes of production

## 5. Control limits

```python
A2 = 0.577
calm = groups[groups.index < groups.index[0] + pd.Timedelta(hours=1)]
center, mean_range = calm["mean"].mean(), calm["range"].mean()
ucl, lcl = center + A2 * mean_range, center - A2 * mean_range
```

| | Formula | Mold temperature of `IMM-02` |
|---|---|---|
| center line | mean of the subgroup means | 60.2 degC |
| upper control limit, UCL | center + A2 × mean range | 61.9 degC |
| lower control limit, LCL | center - A2 × mean range | 58.4 degC |

- the limits come from the process itself, from a time when it ran as it should: here the first hour, 13 groups
- A2 = 0.577 is the constant for subgroups of five: the limits are three standard deviations of a subgroup mean, estimated from the ranges
- a real chart uses more than 13 groups for its limits; 20 to 25 is a common rule

| | Says | Comes from |
|---|---|---|
| control limit | what this process does when nothing has changed | the data of the process |
| tolerance | what the customer accepts | the drawing |

- a process can be inside its control limits and still make bad parts, and the other way round

## 6. The chart

- one point per subgroup; a point outside the limits is drawn in red
- the first red point comes about 15 minutes after the cooling water valve began to stick: the temperature drifts down for a quarter of an hour
- failed parts of `IMM-02` around that time: none before the first red point, 19 after it
- the chart watches a cause, the mold temperature; the inspection sees the effect, later

## 7. Eight in a row

```python
side = (groups["mean"] > center).astype(int) - (groups["mean"] < center).astype(int)
run = side.groupby((side != side.shift()).cumsum()).cumcount() + 1
eight = groups[run == 8]
```

| Rule | Signal | Good at |
|---|---|---|
| 1 | one point outside the control limits | a large, fast change |
| 2 | eight points in a row on the same side of the center line | a small shift that stays |

- here rule 1 was first: the change was fast
- rule 2 also fires once in a calm time: with more than a hundred groups, eight in a row happens by chance now and then
- with limits at three standard deviations, about 3 points in 1000 fall outside by chance
- every extra rule finds more and gives more false alarms; a signal is a reason to look, not a proof

## 8. Another machine

- the same code on the holding pressure of `IMM-01`: the chart turns red about four and a half hours into the shift, when the pressure sags
- subgroups, limits from a calm time, two rules: that is the whole method

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `notebooks/28_spc_control_charts.ipynb`, written by `scripts/make_notebook_28.py`
