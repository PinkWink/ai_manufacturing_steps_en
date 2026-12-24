"""Write notebooks/29_decision_tree.ipynb (the notebook of episode 29) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 29. First Model: A Decision Tree

Can we tell from the conditions of a shot whether the part will fail, before it reaches the camera?
We let a program learn that from examples.

1. examples: the conditions of a shot, and the verdict of the inspection
2. features and label
3. training data and test data
4. a decision tree, and how to read it
5. how good is it?
6. a tree that learns too much
""")

md("""
## 1. Examples

One example is one shot: its six conditions, and whether the part passed. The verdict comes from the inspection
station, so we join the two tables with the belt time, as in episode 22.
""")
code("""
import sys
sys.path.insert(0, "..")
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine
from plant import layout

engine = create_engine("postgresql+psycopg://plant:plant@127.0.0.1:5432/plant")
shots = pd.read_sql("SELECT * FROM shots ORDER BY time", engine).drop_duplicates(["machine_id", "shot_no"])
inspections = pd.read_sql("SELECT * FROM inspections ORDER BY time", engine).drop_duplicates(["station_id", "inspect_no"])

belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
shots["expected"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
data = pd.merge_asof(shots.sort_values("expected"), inspections.sort_values("time")[["time", "machine_id", "result", "defect_type"]],
                     left_on="expected", right_on="time", by="machine_id", direction="nearest",
                     tolerance=pd.Timedelta("5s"), suffixes=("", "_inspection")).dropna(subset=["result"])
len(shots), len(data)
""")

md("""
## 2. Features and label

- **features**: what the model may look at. Here the six conditions of the shot
- **label**: what it should predict. Here 1 if the part failed, 0 if it passed

Learning from examples that carry the right answer is called **supervised learning**.
""")
code("""
FEATURES = ["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
X = data[FEATURES]
y = (data["result"] == "fail").astype(int)
y.value_counts(), round(y.mean(), 3)
""")
md("""
Only about one part in twenty fails. Remember this number: a model that always says "good" is right 95 times out of 100.
""")

md("""
## 3. Training data and test data

A model can learn its examples by heart. So we never judge it on the examples it learned from.
We train on the first two thirds of the time, and test on the last third: the model has to work on parts it has not seen.
""")
code("""
cut = int(len(data) * 2 / 3)
X_train, y_train = X.iloc[:cut], y.iloc[:cut]
X_test, y_test = X.iloc[cut:], y.iloc[cut:]
len(X_train), int(y_train.sum()), len(X_test), int(y_test.sum())
""")

md("""
## 4. A decision tree

A decision tree asks one question after the other, each about one feature: is the cooling time below 25 seconds?
It learns from the training data which questions separate bad parts from good ones.
""")
code("""
from sklearn.tree import DecisionTreeClassifier, plot_tree

tree = DecisionTreeClassifier(max_depth=3, random_state=0)
tree.fit(X_train, y_train)

plt.figure(figsize=(13, 4.3))
plot_tree(tree, feature_names=FEATURES, class_names=["good", "bad"], filled=True, impurity=False, fontsize=8);
""")
md("""
Read it from the top. Each box has a question; to the left is yes, to the right is no.
`samples` is how many training shots arrive in the box, `value` how many of them are good and bad.
The tree found by itself what we found by hand in episode 22: short cooling, a cold mold, low holding pressure.
""")
code("""
pd.Series(tree.feature_importances_, index=FEATURES).sort_values(ascending=False).round(3)
""")

md("## 5. How good is it?")
code("""
predicted = tree.predict(X_test)
accuracy = (predicted == y_test).mean()
always_good = (y_test == 0).mean()
round(accuracy, 3), round(always_good, 3)
""")
md("""
The accuracy looks high, but "always good" is almost as high. Accuracy is a poor measure when one class is rare.
Count the four cases instead:
""")
code("""
table = pd.crosstab(y_test.map({0: "really good", 1: "really bad"}), pd.Series(predicted, index=y_test.index).map({0: "says good", 1: "says bad"}))
table
""")
code("""
found = table.loc["really bad", "says bad"] / table.loc["really bad"].sum()
right = table.loc["really bad", "says bad"] / table["says bad"].sum()
round(found, 2), round(right, 2)
""")
md("""
- the first number: of the parts that really failed, how many did the tree find? (**recall**)
- the second: when the tree says bad, how often is it right? (**precision**)

Episode 30 is about these numbers.
""")

md("""
## 6. A tree that learns too much

Our tree may ask three questions in a row. What if we let it ask as many as it wants?
""")
code("""
rows = []
for depth in (1, 2, 3, 5, 8, None):
    t = DecisionTreeClassifier(max_depth=depth, random_state=0).fit(X_train, y_train)
    recall = lambda X_, y_: (t.predict(X_)[y_ == 1] == 1).mean()
    rows.append(dict(depth=str(depth), leaves=t.get_n_leaves(), found_in_training=round(recall(X_train, y_train), 2), found_in_test=round(recall(X_test, y_test), 2)))
pd.DataFrame(rows).set_index("depth")
""")
md("""
The deepest tree finds every bad part of the training data: it has learned them by heart, noise and all.
On the test data it is not better. That is **overfitting**, and the reason we keep test data apart.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "29_decision_tree.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
