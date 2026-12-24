import pandas as pd

from datalayer import checks

T0 = pd.Timestamp("2026-01-01 08:00", tz="UTC")


def live_rows(name, values, step_s=1.0, start=0.0):
    return pd.DataFrame(dict(time=[T0 + pd.Timedelta(seconds=start + i * step_s) for i in range(len(values))], name=name, value=values))


def shot_rows(machine, numbers, melt=None, mold=None, cycle_s=57.0):
    return pd.DataFrame(dict(time=[T0 + pd.Timedelta(seconds=n * cycle_s) for n in numbers], machine_id=machine, shot_no=numbers,
                             mold_temp_c=mold if mold is not None else [60.0 + 0.1 * (n % 9) for n in numbers], melt_temp_c=melt or [230.0 + 0.1 * (n % 7) for n in numbers],
                             inj_pressure_mpa=[90.0 + 0.1 * (n % 5) for n in numbers], hold_pressure_mpa=[55.0 + 0.1 * (n % 3) for n in numbers]))


def test_limits():
    live = pd.concat([live_rows("IMM-01 MoldTemperature", [60.0, 61.0, 3276.7]), live_rows("HU-01 VibrationRms", [0.2, 900.0])])
    shots = shot_rows("IMM-03", [1, 2, 3], mold=[60.0, 3276.7, 3276.7])
    found = checks.check_limits(live, shots)
    assert len(found) == 2 and "IMM-01 MoldTemperature" in found[0] and "2 shot(s)" in found[1]      # a tag without limits is not judged


def test_silence_and_outage():
    talk = [60.0 + 0.01 * i for i in range(600)]
    quiet = pd.concat([live_rows("IMM-01 MeltTemperature", talk[:100]), live_rows("IMM-01 MeltTemperature", talk[:100], start=500.0)])
    live = pd.concat([quiet, live_rows("IMM-02 MeltTemperature", talk), live_rows("IMM-03 MeltTemperature", talk)])
    assert len(checks.check_silence(live)) == 1 and checks.check_outage(live) == []          # one tag: a sensor
    everyone = pd.concat([pd.concat([live_rows(n, talk[:100]), live_rows(n, talk[:100], start=500.0)]) for n in ("A x", "B x", "C x")])
    assert len(checks.check_outage(everyone)) == 1 and checks.check_silence(everyone) == []  # all tags: the link


def test_frozen_jump_counter_duplicates():
    frozen = shot_rows("IMM-01", list(range(1, 21)), melt=[230.0 + 0.1 * n for n in range(8)] + [231.93] * 12)
    assert "12 shots in a row" in checks.check_frozen(frozen)[0] and checks.check_frozen(shot_rows("IMM-02", list(range(1, 21)))) == []
    pressure = live_rows("HU-01 Pressure", [14.0] * 1800 + [140.0] * 1800)
    assert "factor 10" in checks.check_jump(pressure)[0] and checks.check_jump(live_rows("HU-01 Pressure", [14.0] * 3600)) == []
    holes = shot_rows("IMM-01", [1, 2, 3, 10, 11])
    assert "6 shot(s) missing before shot 10" in checks.check_counter(holes)[0]
    twice = pd.concat([shot_rows("IMM-01", [1, 2, 3]), shot_rows("IMM-01", [2, 3])])
    inspections = pd.DataFrame(dict(time=[T0], station_id="VI-01", inspect_no=[1], machine_id="IMM-01"))
    assert checks.check_duplicates(twice, inspections) == ["shots: 2 row(s) are a second copy of the same machine_id + shot_no"]
    assert checks.check_counter(twice) == []                                                 # a copy is not a hole


def test_clock():
    from plant import layout

    shots = shot_rows("IMM-01", list(range(1, 80)))
    belt = pd.Timedelta(seconds=layout.travel_time_s("IMM-01"))
    good = pd.DataFrame(dict(time=shots["time"] + belt, station_id="VI-01", inspect_no=shots["shot_no"], machine_id="IMM-01"))
    assert checks.check_clock(shots, good) == []
    late = good.copy()
    late.loc[40:, "time"] -= pd.Timedelta(seconds=20)
    assert "-20 s" in checks.check_clock(shots, late)[0]
