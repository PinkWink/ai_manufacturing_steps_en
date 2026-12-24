"""Train the defect model of episode 30 without the notebook, and save it.

    python -m ml.train            ./scripts/plant train

Needs shots and inspections in the database, e.g. from  ./scripts/plant run --backfill 24 --backfill-speed 180
"""
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

from . import examples

COST_MISSED, COST_FALSE_ALARM = 20, 1          # the example costs of episode 30
THRESHOLDS = (0.1, 0.2, 0.3, 0.5, 0.7, 0.9)


def cost(p_bad, y, threshold):
    says_bad = p_bad >= threshold
    return COST_MISSED * int((~says_bad & (y == 1)).sum()) + COST_FALSE_ALARM * int((says_bad & (y == 0)).sum())


def main():
    X, y = examples.load()
    if len(X) < 300 or y.sum() < 10:
        print(f"only {len(X)} examples with {int(y.sum())} failed parts: too few. Run a day first:\n"
              "  ./scripts/plant run --backfill 24 --backfill-speed 180")
        return
    cut = int(len(X) * 2 / 3)                                     # train on the first two thirds of the time
    forest = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=0).fit(X.iloc[:cut], y.iloc[:cut])
    p_bad = forest.predict_proba(X.iloc[cut:])[:, 1]
    threshold = min(THRESHOLDS, key=lambda t: cost(p_bad, y.iloc[cut:], t))
    joblib.dump(dict(model=forest, features=examples.FEATURES, threshold=threshold), examples.MODEL_FILE)
    print(f"trained on {cut} shots, tested on {len(X) - cut}: AUC {roc_auc_score(y.iloc[cut:], p_bad):.3f}, threshold {threshold}")
    print(f"saved {examples.MODEL_FILE}")


if __name__ == "__main__":
    main()
