"""Write notebooks/41_recommending_conditions.ipynb (the notebook of episode 41) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 41. Recommending Process Conditions

So far our models have watched the plant: predict a defect, find a flaw, count the hours.
This one makes a proposal: which conditions should the molding machine run at?
Two goals pull against each other: few defects, and a short cycle.

1. where we stand
2. an experiment: 3000 shots at other settings
3. a model of the risk
4. many candidates, two goals
5. a recommendation, and a check
""")

md("## 1. Where we stand")
code("""
import sys
sys.path.insert(0, "..")
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from plant import process as pm

plt.rcParams["axes.grid"] = True

def cycle_s(setting):
    return pm.FIXED_CYCLE_S + setting["hold_time_s"] + setting["cooling_time_s"]        # 21 s are fixed

def trial_run(setting, shots=20000):
    # the defect rate of many shots at this setting: here the process model stands in for the plant
    return pm.expected_defect_rate({**pm.INJ_NOMINAL, **setting}, n=shots)

def summary(name, setting):
    rate = trial_run(setting)
    return dict(setting=name, **{k: round(float(setting[k]), 1) for k in KNOBS}, cycle_s=round(float(cycle_s(setting)), 1),
                bad_percent=round(100 * rate, 2), good_parts_per_hour=round(3600 / float(cycle_s(setting)) * (1 - rate), 1))

KNOBS = ["mold_temp_c", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
nominal = {k: pm.INJ_NOMINAL[k] for k in KNOBS}
pd.DataFrame([summary("nominal", nominal)]).set_index("setting")
""")
md("""
Four knobs: mold temperature, holding pressure, holding time, cooling time. The cycle is 21 fixed seconds plus the
holding time and the cooling time. Shorter holding and cooling means more parts per hour, until the parts get sink marks.

Somebody set the nominal values once, with a safe distance to trouble. Is the distance right?
""")

md("""
## 2. An experiment

The data of normal production cannot answer that: it all sits at the nominal setting.
To learn what happens elsewhere, somebody has to try elsewhere. 3000 shots, each at a random setting inside a window.
""")
code("""
WINDOW = dict(mold_temp_c=(52.0, 68.0), hold_pressure_mpa=(46.0, 66.0), hold_time_s=(6.0, 10.0), cooling_time_s=(22.0, 32.0))
rng = np.random.default_rng(41)

def random_settings(count):
    return pd.DataFrame({k: rng.uniform(low, high, count) for k, (low, high) in WINDOW.items()})

trials = random_settings(3000)
trials["bad"] = [pm.make_shot("IMM-01", i, {**pm.INJ_NOMINAL, **row._asdict()}, rng).defect != "none"
                 for i, row in enumerate(trials[KNOBS].itertuples(index=False))]
round(float(trials["bad"].mean()), 2)
""")
md("""
Almost half of these shots are bad: an experiment goes where production never would.
In a real plant that is scrap and machine time, and the reason to plan experiments carefully.
Here the shots come from the Python process model, and cost nothing.
""")

md("## 3. A model of the risk")
code("""
model = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, random_state=0).fit(trials[KNOBS], trials["bad"])

fig, axes = plt.subplots(1, 4, figsize=(13, 3.2), sharey=True)
for ax, knob in zip(axes, KNOBS):
    sweep = pd.DataFrame({k: np.full(60, nominal[k]) for k in KNOBS})
    sweep[knob] = np.linspace(*WINDOW[knob], 60)
    ax.plot(sweep[knob], model.predict_proba(sweep[KNOBS])[:, 1])
    ax.axvline(nominal[knob], color="gray", linestyle="--"); ax.set_xlabel(knob)
axes[0].set_ylabel("risk of a bad part");
""")
md("""
The forest of episode 30, trained on settings instead of measurements. Each chart turns one knob and keeps the others nominal.
The dashed line is the nominal value.

The model has found the cliffs: a cold mold, low holding pressure, short holding, short cooling.
And it shows the room: the nominal cooling time stands two seconds away from its cliff.
""")

md("## 4. Many candidates, two goals")
code("""
candidates = random_settings(20000)
candidates["risk"] = model.predict_proba(candidates[KNOBS])[:, 1]
candidates["cycle_s"] = cycle_s(candidates)

best = candidates.sort_values("cycle_s")
front = best[best["risk"] <= best["risk"].cummin()]            # no other candidate is both faster and safer

fig, ax = plt.subplots(figsize=(9, 3.8))
ax.scatter(candidates["cycle_s"], 100 * candidates["risk"], s=2, color="lightgray")
ax.plot(front["cycle_s"], 100 * front["risk"], color="tab:red", label="the best trade-offs")
ax.scatter([cycle_s(nominal)], [100 * model.predict_proba(pd.DataFrame([nominal]))[0, 1]], color="black", zorder=3, label="nominal")
ax.set_xlabel("cycle time (s)"); ax.set_ylabel("predicted bad parts (%)"); ax.set_ylim(0, 20); ax.legend();
""")
md("""
Every gray dot is a setting we could run. To the left it is faster, further down it is safer.
The red line is the edge: the settings for which no other one is both faster and safer. It is called the **Pareto front**.

There is no single best setting, only a best one for each level of risk we accept.
That choice is not the model's: it belongs to the people who know what a bad part costs.
""")

md("""
## 5. A recommendation, and a check

We accept one bad part in a hundred, as predicted, and want the shortest cycle.
""")
code("""
allowed = candidates[candidates["risk"] <= 0.01].sort_values("cycle_s")
fastest = allowed.iloc[0][KNOBS].to_dict()                       # the single fastest candidate
careful = allowed.head(50)[KNOBS].median().to_dict()             # the middle of the 50 fastest

pd.DataFrame([summary("nominal", nominal), summary("the fastest candidate", fastest), summary("the middle of the 50 fastest", careful)]).set_index("setting")
""")
md("""
`bad_percent` in this table is not the prediction. It is a trial run: 20000 shots at each setting.

- the recommendation, the last row, saves about two and a half seconds per part at nearly the same share of bad parts: about 4 percent more good parts per hour
- the single fastest candidate looks best on paper. It was chosen because the model liked it, and among 20000 candidates
  the winner is often one where the model is too hopeful. The middle of the 50 fastest is the more honest choice
- never run a recommendation without a trial: the model has only seen 3000 shots

What this is not. The "plant" here is the Python process model, `plant/process.py`: a few formulas with sharp cliffs.
Isaac Sim does not simulate molding. A real process has more knobs, they interact, and the machine of today is not
the machine of next month. The method carries over: experiment, model, trade-off, trial.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "41_recommending_conditions.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
