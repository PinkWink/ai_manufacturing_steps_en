from datetime import datetime, timedelta, timezone

import numpy as np

from ml.predict import Predictor
from plant import layout

T0 = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
FEATURES = ["mold_temp_c", "cooling_time_s"]


class ColdMoldIsBad:
    """A stand-in for the forest: the risk is high when the mold is cold."""

    def predict_proba(self, rows):
        risk = np.where(rows["mold_temp_c"] < 55.0, 0.9, 0.05)
        return np.column_stack([1 - risk, risk])


def shot(machine, number, mold, at_s):
    return dict(time=(T0 + timedelta(seconds=at_s)).isoformat(), machine_id=machine, shot_no=number, mold_temp_c=mold, cooling_time_s=28.0)


def inspection(machine, result, at_s):
    return dict(time=(T0 + timedelta(seconds=at_s)).isoformat(), machine_id=machine, result=result, defect_type="flow_mark" if result == "fail" else "none")


def test_alarm_at_the_threshold():
    predictor = Predictor(ColdMoldIsBad(), FEATURES, threshold=0.3)
    good, bad = predictor.on_shot(shot("IMM-01", 1, 60.0, 0)), predictor.on_shot(shot("IMM-01", 2, 52.0, 30))
    assert not good["alarm"] and bad["alarm"] and bad["risk"] == 0.9 and bad["shot_no"] == 2


def test_inspection_finds_its_shot():
    predictor = Predictor(ColdMoldIsBad(), FEATURES, threshold=0.3)
    ride = {m: layout.travel_time_s(m) for m in ("IMM-01", "IMM-03")}
    predictor.on_shot(shot("IMM-01", 1, 60.0, 0))
    predictor.on_shot(shot("IMM-03", 1, 52.0, 5))                    # nearer to the camera: inspected first
    predictor.on_shot(shot("IMM-01", 2, 52.0, 30))
    p, bad, lead = predictor.on_inspection(inspection("IMM-03", "fail", 5 + ride["IMM-03"] + 0.4))
    assert (p["machine_id"], p["shot_no"], bad) == ("IMM-03", 1, True) and lead == ride["IMM-03"]
    p, bad, _ = predictor.on_inspection(inspection("IMM-01", "pass", ride["IMM-01"] - 0.3))
    assert (p["shot_no"], bad) == (1, False)
    p, bad, _ = predictor.on_inspection(inspection("IMM-01", "pass", 30 + ride["IMM-01"]))
    assert (p["shot_no"], bad) == (2, False)
    assert predictor.score == dict(alarm_bad=1, alarm_good=1, quiet_bad=0, quiet_good=1)


def test_part_from_before_the_start():
    predictor = Predictor(ColdMoldIsBad(), FEATURES, threshold=0.3)
    ride = layout.travel_time_s("IMM-02")
    assert predictor.on_inspection(inspection("IMM-02", "pass", 10)) is None          # no prediction was made for it
    predictor.on_shot(shot("IMM-02", 7, 60.0, 100))
    predictor.on_shot(shot("IMM-02", 8, 60.0, 130))
    p, _, _ = predictor.on_inspection(inspection("IMM-02", "pass", 130 + ride))      # the part of shot 7 never came
    assert p["shot_no"] == 8 and predictor.waiting["IMM-02"] == []
