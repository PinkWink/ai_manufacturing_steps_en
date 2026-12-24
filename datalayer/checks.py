"""Episode 26 - automatic data checks: the traces of episodes 23 and 24 as rules.

    python -m datalayer.checks                 check the last three hours of the database
    python -m datalayer.checks --hours 1
    ./scripts/plant check

Each check is a function: tables in, a list of findings out. A finding is one line of text.
No finding means the check passed. The checks know nothing about how the faults were made.
"""
import argparse
import sys

import pandas as pd
from sqlalchemy import create_engine

from plant import layout

DATABASE = "postgresql+psycopg://plant:plant@127.0.0.1:5432/plant"
# what is physically possible: tag (and column of a shot record) -> (low, high)
LIMITS = {"MoldTemperature": (10, 120), "MeltTemperature": (150, 320), "Pressure": (0, 200),
          "OilTemperature": (0, 100), "MotorCurrent": (0, 50)}
SHOT_LIMITS = {"mold_temp_c": (10, 120), "melt_temp_c": (150, 320), "inj_pressure_mpa": (0, 200), "hold_pressure_mpa": (0, 200)}
SILENCE_S = 120            # a live value that says nothing for this long
FROZEN_SHOTS = 5           # the same condition in this many shots in a row
JUMP_FACTOR = 3.0          # the level of a tag changes by this factor from one ten minutes to the next
CLOCK_S = 5.0              # an inspection this far from where the belt time puts it


def clock(t):
    return f"{t:%H:%M}"


# ---- the checks ----------------------------------------------------------------------------
def check_limits(live, shots):
    """A value outside what is physically possible."""
    found = []
    for name, rows in live.groupby("name"):
        low, high = LIMITS.get(name.split()[-1], (None, None))
        bad = rows[(rows["value"] < low) | (rows["value"] > high)] if low is not None else rows.iloc[:0]
        if len(bad):
            found.append(f"{name}: {len(bad)} value(s) outside {low} to {high}, e.g. {bad['value'].iloc[0]:g} at {clock(bad['time'].iloc[0])}")
    shots = shots.drop_duplicates(["machine_id", "shot_no"])
    for column, (low, high) in SHOT_LIMITS.items():
        bad = shots[(shots[column] < low) | (shots[column] > high)]
        for machine, rows in bad.groupby("machine_id"):
            found.append(f"shots of {machine}: {column} outside {low} to {high} in {len(rows)} shot(s), from shot {rows['shot_no'].min()}")
    return found


def gaps(live):
    """The longest silence of every tag: name -> (start, end, seconds)."""
    out = {}
    for name, rows in live.groupby("name"):
        rows = rows.reset_index(drop=True)
        step = rows["time"].diff()
        if step.notna().any():
            i = step.idxmax()
            out[name] = (rows["time"][i] - step[i], rows["time"][i], step[i].total_seconds())
    return out


def check_outage(live):
    """Most tags silent over the same time: the link, not a sensor."""
    long = {name: g for name, g in gaps(live).items() if g[2] > SILENCE_S}
    if len(long) > 0.5 * live["name"].nunique():
        start, end = max(g[0] for g in long.values()), min(g[1] for g in long.values())
        if end > start:
            return [f"{len(long)} of {live['name'].nunique()} tags silent from {clock(start)} to {clock(end)}: {(end - start).total_seconds() / 60:.0f} min without data"]
    return []


def check_silence(live):
    """One tag silent while the others talk: a stuck or dead sensor."""
    all_gaps = gaps(live)
    long = {name: g for name, g in all_gaps.items() if g[2] > SILENCE_S}
    if len(long) > 0.5 * len(all_gaps):                       # an outage: only what is longer than the common silence counts
        common = sorted(g[2] for g in long.values())[len(long) // 2]
        long = {name: g for name, g in long.items() if g[2] > common + SILENCE_S}
    return [f"{name}: silent for {g[2] / 60:.0f} min, {clock(g[0])} to {clock(g[1])}" for name, g in sorted(long.items())]


def check_frozen(shots):
    """Exactly the same measured condition in many shots in a row."""
    found = []
    shots = shots.drop_duplicates(["machine_id", "shot_no"]).sort_values("time").reset_index(drop=True)
    for machine, rows in shots.groupby("machine_id"):
        for column in ("mold_temp_c", "melt_temp_c", "inj_pressure_mpa", "hold_pressure_mpa"):
            same = rows[column].diff() == 0
            run = same.groupby((~same).cumsum()).cumsum()        # length of the run of repeats that ends at each shot
            if len(run) and run.max() + 1 >= FROZEN_SHOTS:
                last = run.idxmax()
                found.append(f"shots of {machine}: {column} = {rows[column][last]:g} in {int(run.max()) + 1} shots in a row, until shot {rows['shot_no'][last]}")
    return found


def check_jump(live):
    """The level of a tag changes by a large factor and stays: another unit, another scaling."""
    found = []
    for name, rows in live.groupby("name"):
        level = rows.set_index("time")["value"].resample("10min").median().dropna()
        level = level[level.abs() > 1.0]
        ratio = (level / level.shift()).dropna()
        big = ratio[(ratio > JUMP_FACTOR) | (ratio < 1 / JUMP_FACTOR)]
        if len(big) and len(level[big.index[0]:]) >= 2:           # it stays: at least two windows at the new level
            t = big.index[0]
            found.append(f"{name}: level {level.shift()[t]:.3g} -> {level[t]:.3g} at about {clock(t)}, factor {big.iloc[0]:.3g}")
    return found


def check_counter(shots):
    """A counter that jumps: something in between was not stored."""
    found = []
    unique = shots.drop_duplicates(["machine_id", "shot_no"]).sort_values("time").reset_index(drop=True)
    for machine, rows in unique.groupby("machine_id"):
        step = rows["shot_no"].diff()
        for i in step[step > 1].index:
            found.append(f"shots of {machine}: {int(step[i]) - 1} shot(s) missing before shot {rows['shot_no'][i]} at {clock(rows['time'][i])}")
    return found


def check_duplicates(shots, inspections):
    """The same key twice."""
    found = []
    for table, rows, key in (("shots", shots, ["machine_id", "shot_no"]), ("inspections", inspections, ["station_id", "inspect_no"])):
        twice = int(rows.duplicated(key).sum())
        if twice:
            found.append(f"{table}: {twice} row(s) are a second copy of the same {' + '.join(key)}")
    return found


def check_clock(shots, inspections):
    """An inspection has to come one belt time after its shot."""
    shots = shots.drop_duplicates(["machine_id", "shot_no"]).copy()
    inspections = inspections.drop_duplicates(["station_id", "inspect_no"])
    if shots.empty or inspections.empty:
        return []
    belt_time = pd.to_timedelta(shots["machine_id"].map(layout.travel_time_s), unit="s")
    shots["expected"] = (shots["time"] + belt_time).astype(shots["time"].dtype)
    joined = pd.merge_asof(inspections.sort_values("time"), shots.sort_values("expected"), left_on="time", right_on="expected",
                           by="machine_id", direction="nearest", suffixes=("_inspection", "_shot"))
    joined["late_s"] = (joined["time_inspection"] - joined["expected"]).dt.total_seconds()
    median = joined.groupby(pd.Grouper(key="time_inspection", freq="30min"))["late_s"].median().dropna()
    off = median[median.abs() > CLOCK_S]
    return [f"inspections are {off.iloc[0]:+.0f} s from where the belt time puts them, from about {clock(off.index[0])} on"] if len(off) else []


CHECKS = (("limits", "a value that cannot be"), ("silence", "one tag says nothing"), ("frozen", "the same value again and again"),
          ("jump", "a level that changes by a factor"), ("outage", "every tag silent at once"), ("counter", "a counter that jumps"),
          ("duplicates", "the same key twice"), ("clock", "an order of events that cannot be"))


def run(live, shots, inspections):
    """All checks: name -> list of findings."""
    return dict(limits=check_limits(live, shots), silence=check_silence(live), frozen=check_frozen(shots), jump=check_jump(live),
                outage=check_outage(live), counter=check_counter(shots), duplicates=check_duplicates(shots, inspections),
                clock=check_clock(shots, inspections))


def read(hours, database=DATABASE):
    engine = create_engine(database)
    since = f"time > now() - interval '{float(hours)} hours'"
    live = pd.read_sql(f"SELECT time, equipment, tag, value FROM tag_values WHERE value IS NOT NULL AND tag LIKE 'Process/%%' AND {since} ORDER BY time", engine)
    live["name"] = live["equipment"] + " " + live["tag"].str.replace("Process/", "")
    shots = pd.read_sql(f"SELECT * FROM shots WHERE {since} ORDER BY time", engine)
    inspections = pd.read_sql(f"SELECT * FROM inspections WHERE {since} ORDER BY time", engine)
    return live, shots, inspections


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hours", type=float, default=3.0, help="how far back to look")
    args = p.parse_args()
    try:
        live, shots, inspections = read(args.hours)
    except Exception as error:
        print(f"no database: {str(error).splitlines()[0]}\nstart it first: ./scripts/plant up mqtt db")
        return 2
    print(f"checked the last {args.hours:g} h: {len(live)} live values of {live['name'].nunique()} tags, {len(shots)} shots, "
          f"{len(inspections)} inspections   (times in UTC)")
    results = run(live, shots, inspections)
    for name, what in CHECKS:
        found = results[name]
        print(f"  {'FAIL' if found else 'ok  '}  {name:<11} {what}")
        for line in found:
            print(f"          {line}")
    failed = sum(bool(found) for found in results.values())
    print(f"{len(CHECKS) - failed} of {len(CHECKS)} checks passed" + ("" if not failed else f", {failed} failed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
