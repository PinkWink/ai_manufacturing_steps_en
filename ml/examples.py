"""Examples for the defect model: one shot with its six conditions and the verdict of the inspection."""
import pandas as pd

from plant import layout

DATABASE = "postgresql+psycopg://plant:plant@127.0.0.1:5432/plant"
MODEL_FILE = "data/defect_model.joblib"
FEATURES = ["mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa", "hold_time_s", "cooling_time_s"]
MATCH_S = 5.0                     # a part is inspected one belt ride after its shot, give or take this


def load(database=DATABASE):
    """Shots joined with their inspection, as in the notebooks of episodes 22, 29 and 30. Returns (X, y)."""
    from sqlalchemy import create_engine
    engine = create_engine(database)
    shots = pd.read_sql("SELECT * FROM shots ORDER BY time", engine).drop_duplicates(["machine_id", "shot_no"])
    inspections = pd.read_sql("SELECT * FROM inspections ORDER BY time", engine).drop_duplicates(["station_id", "inspect_no"])
    belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
    shots["expected"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
    data = pd.merge_asof(shots.sort_values("expected"), inspections.sort_values("time")[["time", "machine_id", "result"]],
                         left_on="expected", right_on="time", by="machine_id", direction="nearest",
                         tolerance=pd.Timedelta(seconds=MATCH_S), suffixes=("", "_inspection")).dropna(subset=["result"])
    return data[FEATURES], (data["result"] == "fail").astype(int)
