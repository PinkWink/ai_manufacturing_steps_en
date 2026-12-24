# 30. Random Forest and How to Score a Model

The tree of episode 29 said good or bad. In this episode many trees vote, the answer becomes a
probability, and we decide ourselves where to draw the line between good and bad.

- a random forest: many trees that vote
- a probability instead of yes or no
- the threshold: missed parts against false alarms, and what they cost
- the ROC curve and the area under it
- the model is saved for the factory

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. One day of data

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 24 --backfill-speed 180
```

- the same day as in episode 29; if its data is still in the database, these three commands are not needed
- the shots and the verdicts come from the Python process model, `plant/`. Isaac Sim is not running, and there are no sensors

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `30_random_forest.ipynb`

## 4. A random forest

```python
from sklearn.ensemble import RandomForestClassifier

forest = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=0).fit(X_train, y_train)
```

| | One tree | Random forest |
|---|---|---|
| what it is | one chain of questions | 200 trees |
| how the trees differ | | each tree sees a random part of the training shots, and at each question a random part of the features |
| the answer | good or bad | the share of trees that vote for bad |
| can a person read it | yes | no |

- `min_samples_leaf=5`: a tree may not make a rule for fewer than five shots; that keeps single trees from learning noise by heart
- the price for the better answer: nobody can read 200 trees

## 5. A probability

```python
p_bad = pd.Series(forest.predict_proba(X_test)[:, 1], index=y_test.index)
```

- for each shot a number between 0 and 1: how many of the trees say bad
- most good parts are near 0, most bad parts far to the right; in between they overlap
- we call it a probability; strictly it is a share of votes, and it need not match the real rate of failures

## 6. The threshold

| Threshold | Found | Missed | False alarms | Recall | Precision | Cost |
|---|---|---|---|---|---|---|
| 0.1 | 62 | 7 | 43 | 0.90 | 0.59 | 183 |
| 0.2 | 62 | 7 | 29 | 0.90 | 0.68 | 169 |
| 0.3 | 62 | 7 | 28 | 0.90 | 0.69 | 168 |
| 0.5 | 58 | 11 | 18 | 0.84 | 0.76 | 238 |
| 0.7 | 52 | 17 | 12 | 0.75 | 0.81 | 352 |
| 0.9 | 14 | 55 | 5 | 0.20 | 0.74 | 1105 |

- the model says bad when the probability is at or above the threshold; 0.5 is a habit, not a law
- a lower threshold finds more and cries wolf more
- cost = 20 × missed + 1 × false alarms: a bad part at the customer is far more expensive than a second look at a good part
- with these costs the best threshold is 0.3; with other costs it is another one
- seven bad parts are missed at every threshold: their conditions look like those of good parts, and no model can find them from these six features

| Word | Formula | Question |
|---|---|---|
| recall | found / all bad parts | how many of the bad parts did we catch? |
| precision | found / all alarms | when we raise an alarm, how often is it right? |

## 7. The ROC curve

```python
from sklearn.metrics import roc_curve, roc_auc_score
false_rate, found_rate, _ = roc_curve(y_test, p_bad)
```

- one point for each threshold: to the right the false alarms as a share of the good parts, upward the bad parts found as a share of all bad parts
- a perfect model reaches the top left corner; guessing follows the diagonal
- AUC, the area under the curve: 1.0 is perfect, 0.5 is guessing

| Model | AUC |
|---|---|
| random forest | 0.965 |
| the tree of episode 29 | 0.936 |
| guessing | 0.500 |

- AUC compares models without choosing a threshold; to use a model, a threshold still has to be chosen

## 8. Keep the model

```python
import joblib
joblib.dump(dict(model=forest, features=FEATURES, threshold=THRESHOLD), "../data/defect_model.joblib")
```

- the trained forest, the list of features and the threshold go into one file, `data/defect_model.joblib`
- episode 31 loads this file inside the factory
- a `joblib` file is Python code in disguise: only load model files you made yourself or trust

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `notebooks/30_random_forest.ipynb`, written by `scripts/make_notebook_30.py`
