"""Write notebooks/40_remaining_useful_life.ipynb (the notebook of episode 40) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 40. Remaining Useful Life

Episode 39 ended with an alarm: this bearing has started to wear. The next question is the one a planner asks:
how many hours are left? A model that answers with a number is a **regression** model.

1. many pumps, from the first hour to the last
2. what to predict: hours that are left
3. a model that gives a number
4. how good is it?
5. when to change the bearing: three plans
""")

md("""
## 1. Many pumps

To learn how pumps die, a model needs pumps that died: histories from the first hour to the failure.
40 pumps, each with its own life between 900 and 2100 hours. As in episode 39, they come from the Python model of the pump.
""")
code("""
import sys
sys.path.insert(0, "..")
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from plant import process as pm

plt.rcParams["axes.grid"] = True
NAMES = ["rms", "kurtosis", "crest", "peak", "oil_temp_c", "motor_current_a"]

def life(number, life_h, every_h=5.0):
    pump, rows = pm.PumpUnit(seed=1000 + number, life_h=life_h), []
    for age in np.arange(0.0, life_h, every_h):
        pump.age_h = age
        f = pm.vib_features(pump.window())
        rows.append(dict(pump=number, age_h=age, left_h=life_h - age, **{k: float(v) for k, v in f.items()},
                         **pump.values(pump.rng.uniform(0.75, 1.25))))
    history = pd.DataFrame(rows)
    history[NAMES] = history[NAMES].rolling(5, min_periods=1).median()        # the trend of episode 39
    return history

rng = np.random.default_rng(40)
lives = rng.uniform(900, 2100, 40).round()
fleet = pd.concat([life(n, h) for n, h in enumerate(lives)], ignore_index=True)
fleet.shape, lives[:8]
""")

md("""
## 2. What to predict

For every row we know, looking back, how many hours the pump had left: `left_h`. That is the label.
But for most of its life a pump shows nothing: a healthy bearing at 200 hours looks like a healthy bearing at 800 hours.
""")
code("""
fig, (a, b) = plt.subplots(1, 2, figsize=(12, 3.4))
for number in (0, 1, 2):
    one = fleet[fleet["pump"] == number]
    a.plot(one["left_h"], one["kurtosis"], label=f"pump {number}: lived {lives[number]:.0f} h")
a.set_xlim(900, 0); a.set_xlabel("hours left"); a.set_ylabel("kurtosis, trend"); a.legend()
CAP = 300.0
fleet["target"] = fleet["left_h"].clip(upper=CAP)
one = fleet[fleet["pump"] == 0]
b.plot(one["age_h"], one["left_h"], label="hours left"); b.plot(one["age_h"], one["target"], label="what the model learns")
b.set_xlabel("age of pump 0 (hours)"); b.legend();
""")
md("""
Left: seen from the end, the three pumps of different age follow the same curve. The signal tells the hours left, not the age.
And it tells nothing until about 300 hours before the end.

So we do not ask the model for the impossible. Right: everything above 300 hours becomes "300 or more".
Nobody can tell a healthy bearing how long it will live.
""")

md("""
## 3. A model that gives a number

The random forest of episode 30, as a **regressor**: each tree gives a number, the forest takes the mean.
Thirty pumps to learn from, ten that the model has never seen.
""")
code("""
from sklearn.ensemble import RandomForestRegressor

train, test = fleet[fleet["pump"] < 30], fleet[fleet["pump"] >= 30].copy()
model = RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=0).fit(train[NAMES], train["target"])
test["predicted"] = model.predict(test[NAMES])
pd.Series(model.feature_importances_, index=NAMES).sort_values(ascending=False).round(3)
""")

md("## 4. How good is it?")
code("""
fig, (a, b) = plt.subplots(1, 2, figsize=(12, 3.4))
for number in (30, 31, 32):
    one = test[test["pump"] == number]
    a.plot(one["left_h"], one["predicted"], label=f"pump {number}")
a.plot([CAP, 0], [CAP, 0], color="black", linestyle="--", label="the truth")
a.set_xlim(600, 0); a.set_xlabel("hours really left"); a.set_ylabel("hours left, says the model"); a.legend()
last = test[test["left_h"] <= CAP]
error = last["predicted"] - last["left_h"]
b.hist(error, bins=40); b.set_xlabel("error in the last 300 hours (hours)")
round(float(error.abs().mean()), 1), round(float(np.percentile(error.abs(), 90)), 1)
""")
md("""
Left: three pumps the model never saw. Far from the end it says "300 or more". Then it follows the dashed line down.
Right: its error in the last 300 hours. The first number is the **mean absolute error**; nine of ten predictions are closer than the second.

For a classifier we counted right and wrong. For a regressor we ask: how far off, in hours?
""")

md("""
## 5. When to change the bearing

A prediction is worth what it changes. Three plans for the ten test pumps. Changing a bearing needs 48 hours of notice:
the part, the crew, a gap in production.
""")
code("""
NOTICE = 48.0

def by_calendar(history, every_h=900.0):
    return every_h                                               # change at a fixed age, whatever the pump says

def by_alarm(history):
    limit = train[train["age_h"] < 300]["kurtosis"].mean() + 3 * train[train["age_h"] < 300]["kurtosis"].std()
    over = history[(history["kurtosis"] > limit) & (history["age_h"] >= 300)]
    return over["age_h"].min() + NOTICE if len(over) else np.inf   # order at the first alarm of episode 39

def by_prediction(history, margin_h=100.0):
    low = history[history["predicted"] < NOTICE + margin_h]
    return low["age_h"].min() + NOTICE if len(low) else np.inf     # order when the model says: about 150 hours left

rows = []
for name, plan in (("by the calendar, every 900 h", by_calendar), ("by the calendar, every 1300 h", lambda h: by_calendar(h, 1300.0)),
                   ("at the first alarm", by_alarm), ("by the predicted hours", by_prediction)):
    wasted, failed = [], 0
    for number, history in test.groupby("pump"):
        changed_at = plan(history)
        if changed_at >= lives[number]:
            failed += 1                                           # too late: the pump failed first
        else:
            wasted.append(lives[number] - changed_at)
    rows.append(dict(plan=name, failures=failed, hours_wasted_per_pump=round(float(np.mean(wasted)), 0) if wasted else None))
pd.DataFrame(rows).set_index("plan")
""")
md("""
- **by the calendar**: a short interval throws away hundreds of good hours on every pump; a longer one lets the short-lived pumps fail
- **at the first alarm**: no failure, but the alarm comes early, so good hours are wasted
- **by the predicted hours**: the change is planned for when it is needed

The margin of 100 hours is there because the model is off by tens of hours. A prediction without its error is half an answer.

Where the numbers come from: forty pump lives from the Python model in `plant/process.py`, with a wear curve we chose:
every pump wears in the same way. Real bearings fail in more than one way, and run-to-failure histories are rare
and expensive: nobody lets forty pumps die to collect them.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "40_remaining_useful_life.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
