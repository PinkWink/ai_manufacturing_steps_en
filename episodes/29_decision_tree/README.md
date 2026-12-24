# 29. First Model: A Decision Tree

Until now we looked at the data ourselves. In this episode a program learns from it: given the
conditions of a shot, will the part fail? The first model is the simplest one that can be read by a
person, a decision tree.

- examples: shots with the verdict of the inspection
- features, label, supervised learning
- training data and test data
- a decision tree with three questions, and how to read it
- accuracy is not enough when failures are rare
- overfitting

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
./scripts/plant setup
```

- `setup` runs once more: it adds `scikit-learn`, the library with the decision tree

## 2. One day of data

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 24 --backfill-speed 180
```

- a model needs more examples than a chart: 24 hours, about 4500 shots
- `--backfill-speed 180` produces them at 180 times the speed: about eight minutes
- as always: the shots and the verdicts come from the Python process model, `plant/`. Isaac Sim is not running, and there are no sensors

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `29_decision_tree.ipynb`

## 4. Examples, features, label

| Word | Meaning | Here |
|---|---|---|
| example | one row the model learns from | one shot |
| feature | a value the model may look at | the six conditions of the shot |
| label | what the model should predict | 1 if the part failed, 0 if it passed |
| supervised learning | learning from examples that carry the right answer | the verdict of the inspection is the answer |

- the label comes from the inspection station; the join of episode 22 attaches it to its shot
- about 4580 examples, 227 of them failed: 5 percent

```python
FEATURES = ["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
X = data[FEATURES]
y = (data["result"] == "fail").astype(int)
```

## 5. Training data and test data

```python
cut = int(len(data) * 2 / 3)
X_train, y_train = X.iloc[:cut], y.iloc[:cut]
X_test, y_test = X.iloc[cut:], y.iloc[cut:]
```

| | Shots | Failed |
|---|---|---|
| training data: the first two thirds of the time | 3053 | 158 |
| test data: the last third | 1527 | 69 |

- a model is never judged on the examples it learned from: it could have learned them by heart
- the split is by time: the model is tried on parts made after its training, as it would be used

## 6. The tree

```python
from sklearn.tree import DecisionTreeClassifier, plot_tree

tree = DecisionTreeClassifier(max_depth=3, random_state=0)
tree.fit(X_train, y_train)
```

- `max_depth=3`: at most three questions in a row
- `fit` is the learning: the tree chooses, question by question, the feature and the value that separate bad parts from good ones best

How to read a box of the picture:

| In the box | Meaning |
|---|---|
| `cooling_time_s <= 25.48` | the question; yes goes left, no goes right |
| `samples = 3053` | training shots that arrive in this box |
| `value = [2895, 158]` | how many of them are good, and bad |
| `class = good` | what the tree says for a shot that ends here |

| The tree learned | We found by hand, in episode 22 |
|---|---|
| cooling time under 25.5 s: mostly bad | short cooling gives sink marks |
| mold temperature under 53.7 degC: mostly bad | a cold mold gives flow marks |
| holding pressure under 49.3 MPa: mostly bad | low holding pressure gives sink marks |

- nobody told the tree these limits; it found them in about 3000 examples

## 7. How good is it?

| | Says good | Says bad |
|---|---|---|
| really good | 1435 | 23 |
| really bad | 14 | 55 |

| Measure | Value | Meaning |
|---|---|---|
| accuracy | 0.976 | right in 1490 of 1527 shots |
| accuracy of "always good" | 0.955 | a model that knows nothing |
| recall | 0.80 | of 69 bad parts it found 55 |
| precision | 0.71 | of 78 alarms, 55 were right |

- when failures are rare, accuracy says little: saying "good" every time already gives 0.955
- recall and precision look at the bad parts; episode 30 is about them

## 8. Overfitting

| Depth | Leaves | Bad parts found, training | Bad parts found, test |
|---|---|---|---|
| 1 | 2 | 0.47 | 0.46 |
| 2 | 4 | 0.58 | 0.72 |
| 3 | 8 | 0.80 | 0.80 |
| 5 | 23 | 0.84 | 0.68 |
| 8 | 43 | 0.90 | 0.71 |
| no limit | 79 | 1.00 | 0.71 |

- the tree without a limit finds every bad part of the training data: it learned them by heart, noise and all
- on the test data it is worse than the small tree
- that is overfitting, and the reason for the test data

What this model is not:

- it predicts from conditions that are measured at the shot; a condition nobody measures cannot be used
- it learned from one day of a simulated plant with three kinds of trouble. A real process has more causes and fewer clean examples
- the numbers on your computer are almost the same as here: the plant model uses fixed random seeds; the counts can differ by a shot or two

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `notebooks/29_decision_tree.ipynb`, written by `scripts/make_notebook_29.py`
- `requirements.txt`: `scikit-learn`
