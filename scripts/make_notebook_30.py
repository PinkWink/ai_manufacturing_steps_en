"""Write notebooks/30_random_forest.ipynb (the notebook of episode 30) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 30. Random Forest and How to Score a Model

One tree is easy to read, and easy to fool. Many trees that vote are steadier.
And a model that gives a probability lets us choose how careful we want to be.

1. the same examples as in episode 29
2. a random forest
3. a probability instead of yes or no
4. the threshold: missed parts against false alarms
5. the ROC curve
6. keep the model
""")

md("## 1. The examples")
code("""
import sys
sys.path.insert(0, "..")
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine
from plant import layout

plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True
engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
shots = pd.read_sql("SELECT * FROM shots ORDER BY time", engine).drop_duplicates(["machine_id", "shot_no"])
inspections = pd.read_sql("SELECT * FROM inspections ORDER BY time", engine).drop_duplicates(["station_id", "inspect_no"])
belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
shots["expected"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
data = pd.merge_asof(shots.sort_values("expected"), inspections.sort_values("time")[["time", "machine_id", "result"]],
                     left_on="expected", right_on="time", by="machine_id", direction="nearest",
                     tolerance=pd.Timedelta("5s"), suffixes=("", "_inspection")).dropna(subset=["result"])

FEATURES = ["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
X, y = data[FEATURES], (data["result"] == "fail").astype(int)
cut = int(len(data) * 2 / 3)
X_train, y_train, X_test, y_test = X.iloc[:cut], y.iloc[:cut], X.iloc[cut:], y.iloc[cut:]
len(X_train), len(X_test), int(y_test.sum())
""")

md("""
## 2. A random forest

A random forest is many decision trees. Each tree sees a random part of the training shots, and at each question
only a random part of the features. So the trees differ, and their mistakes differ. The forest lets them vote.
""")
code("""
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

tree = DecisionTreeClassifier(max_depth=3, random_state=0).fit(X_train, y_train)
forest = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=0).fit(X_train, y_train)
len(forest.estimators_)
""")

md("""
## 3. A probability

The forest does not only say good or bad. It says how many of its trees vote for bad: a number between 0 and 1.
""")
code("""
p_bad = pd.Series(forest.predict_proba(X_test)[:, 1], index=y_test.index)
ax = p_bad[y_test == 0].plot.hist(bins=20, alpha=0.6, label="really good", logy=True)
p_bad[y_test == 1].plot.hist(bins=20, alpha=0.6, label="really bad", ax=ax)
ax.set_xlabel("probability of bad, says the forest"); ax.legend();
""")
md("""
Most good parts get a probability near 0. Most bad parts are far to the right. In between they overlap:
no line separates them without mistakes. (The vertical axis is logarithmic, or the good parts would hide everything.)
""")

md("""
## 4. The threshold

We say "bad" when the probability is above a **threshold**. The usual 0.5 is only a habit.
For each threshold, count the four cases.
""")
code("""
def score(p, y, threshold):
    says_bad = p >= threshold
    found, missed = int((says_bad & (y == 1)).sum()), int((~says_bad & (y == 1)).sum())
    false_alarms = int((says_bad & (y == 0)).sum())
    return dict(threshold=threshold, found=found, missed=missed, false_alarms=false_alarms,
                recall=round(found / (found + missed), 2), precision=round(found / max(found + false_alarms, 1), 2))

table = pd.DataFrame([score(p_bad, y_test, t) for t in (0.1, 0.2, 0.3, 0.5, 0.7, 0.9)]).set_index("threshold")
table
""")
md("""
A low threshold finds more bad parts and raises more false alarms. A high one is rarely wrong and misses many.
Seven bad parts are missed even at 0.1: their conditions look exactly like those of good parts. No model can find
them from these six features.

Which threshold is right is not a question of statistics. It depends on what a mistake costs.

Say a missed bad part costs 20 (it reaches the customer) and a false alarm costs 1 (somebody looks at a good part).
""")
code("""
table["cost"] = 20 * table["missed"] + 1 * table["false_alarms"]
table[["found", "missed", "false_alarms", "cost"]], table["cost"].idxmin()
""")

md("""
## 5. The ROC curve

One picture for all thresholds at once. For each threshold one point:
to the right, the share of good parts with a false alarm; upward, the share of bad parts found.
""")
code("""
from sklearn.metrics import roc_curve, roc_auc_score

p_tree = tree.predict_proba(X_test)[:, 1]
fig, ax = plt.subplots(figsize=(5.2, 4.3))
for name, p in (("forest", p_bad), ("tree of episode 29", p_tree)):
    false_rate, found_rate, _ = roc_curve(y_test, p)
    ax.plot(false_rate, found_rate, label=f"{name}: {roc_auc_score(y_test, p):.3f}")
ax.plot([0, 1], [0, 1], color="gray", linestyle="--", label="guessing: 0.500")
ax.set_xlabel("false alarms / good parts"); ax.set_ylabel("found / bad parts"); ax.legend(title="area under the curve");
""")
md("""
A perfect model goes straight up to the top left corner. Guessing follows the dashed line.
The area under the curve, AUC, puts that into one number: 1.0 is perfect, 0.5 is guessing.
The forest is above the single tree almost everywhere.
""")

md("""
## 6. Keep the model

Training took a second; we do not want to repeat it for every shot. We save the forest, with the threshold we chose.
Episode 31 loads this file inside the factory.
""")
code("""
import joblib

THRESHOLD = float(table["cost"].idxmin())
joblib.dump(dict(model=forest, features=FEATURES, threshold=THRESHOLD), "../data/defect_model.joblib")
THRESHOLD
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "30_random_forest.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
