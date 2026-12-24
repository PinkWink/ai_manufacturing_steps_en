# 40. Remaining Useful Life

An alarm says: this bearing has started to wear. A planner needs more: how many hours are left?
This episode trains a model that answers with a number, measures how far off it is, and uses it to
decide when to change the bearing.

- run-to-failure histories of many pumps
- the label: hours that are left, capped
- a regression model
- the error in hours
- three maintenance plans, compared

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `40_remaining_useful_life.ipynb`
- as in episode 39: no database, the notebook asks the Python model of the pump

## 3. Many pumps

- a model that should learn how pumps die needs pumps that died: histories from the first hour to the failure
- 40 pumps, each with a life between 900 and 2100 hours; a window of vibration every 5 hours
- six features, as a trend: `rms`, `kurtosis`, `crest`, `peak`, `oil_temp_c`, `motor_current_a`
- 30 pumps to learn from, 10 to test: the split is by pump, not by row

## 4. What to predict

| Word | Meaning |
|---|---|
| remaining useful life, RUL | the hours a machine has left before it fails |
| `left_h` | the life of the pump minus its age: known only afterwards |
| `target` | `left_h`, but never more than 300 |

- seen from the end, pumps of different age follow the same curve: the signal tells the hours left, not the age
- and it tells nothing until the bearing starts to wear, about 300 hours before the end
- so everything above 300 hours becomes "300 or more": nobody can tell a healthy bearing how long it will live

## 5. Regression

```python
from sklearn.ensemble import RandomForestRegressor

model = RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=0).fit(train[NAMES], train["target"])
```

| | Classification, episodes 29 and 30 | Regression |
|---|---|---|
| the answer | a class: good or bad | a number: hours |
| a forest | the trees vote | the mean of the trees |
| how good? | counts: found, missed, false alarms | how far off, in the unit of the answer |

- the forest leans on `kurtosis` most: the feature that warned first in episode 39

## 6. How good is it?

| In the last 300 hours | |
|---|---|
| mean absolute error | about 31 hours |
| nine of ten predictions are closer than | about 78 hours |

- far from the end the model says "300 or more"; then it follows the truth down
- it tends to say a little too many hours: its errors lean to the optimistic side

## 7. Three plans

- changing a bearing needs 48 hours of notice: the part, the crew, a gap in production

| Plan | Failures in 10 pumps | Good hours wasted per pump |
|---|---|---|
| by the calendar, every 900 h | 0 | 413 |
| by the calendar, every 1300 h | 6 | 191 |
| at the first alarm of episode 39 | 0 | 140 |
| by the predicted hours, with a margin of 100 h | 0 | 89 |

- a short interval throws away good hours on every pump; a longer one lets the short-lived pumps fail
- the alarm is safe but early
- the prediction plans the change for when it is needed
- the margin of 100 hours is there because the model is off by tens of hours: a prediction without its error is half an answer

## 8. What this does not show

- every pump of the Python model wears in the same way, by a curve we chose; that is why a small forest does so well
- real bearings fail in more than one way, loads and speeds change, and sensors drift
- run-to-failure histories are rare and expensive: nobody lets forty pumps die to collect them
- Isaac Sim simulates none of this: no vibration, no wear. The numbers come from `plant/process.py`

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/40_remaining_useful_life.ipynb`, written by `scripts/make_notebook_40.py`
- `plant/process.py`: `PumpUnit`, `vib_features()`
