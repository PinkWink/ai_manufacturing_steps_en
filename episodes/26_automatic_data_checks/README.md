# 26. Automatic Data Checks

In episodes 23 and 24 we found six faults by hand, one notebook cell at a time. Nobody does that
every morning. In this episode the same traces become eight rules, and one command runs them all.

- eight checks, each one a small function
- a clean run: every check passes
- a run with all six faults: every check finds its trace
- what the checks cannot tell

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Check clean data

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 3
```

- three hours without faults, as in episode 21; wait about three minutes

```bash
./scripts/plant check
```

```
checked the last 3 h: 122648 live values of 20 tags, 567 shots, 567 inspections   (times in UTC)
  ok    limits      a value that cannot be
  ok    silence     one tag says nothing
  ok    frozen      the same value again and again
  ok    jump        a level that changes by a factor
  ok    outage      every tag silent at once
  ok    counter     a counter that jumps
  ok    duplicates  the same key twice
  ok    clock       an order of events that cannot be
8 of 8 checks passed
```

- `check` reads the last three hours from the database and runs eight checks; `--hours 1` looks at the last hour only
- a check passes when it finds nothing

## 3. The eight checks

| Check | Rule | Episode |
|---|---|---|
| `limits` | a value outside what is physically possible, e.g. a mold temperature outside 10 to 120 degC | 23 |
| `silence` | one live tag without a new value for more than 120 s, while the others talk | 23 |
| `frozen` | exactly the same measured condition in 5 shots in a row | 23 |
| `jump` | the ten-minute level of a tag changes by a factor of 3 or more, and stays | 23 |
| `outage` | more than half of the tags silent over the same time | 24 |
| `counter` | a shot number that jumps by more than one | 24 |
| `duplicates` | the same machine and shot number, or the same inspection number, twice | 24 |
| `clock` | inspections more than 5 s away from where the belt time puts them | 24 |

- every rule has a number in it: 120 s, 5 shots, a factor of 3, 5 s. They are at the top of `datalayer/checks.py`
- too strict, and a check cries wolf every day; too loose, and it misses the fault. The numbers come from looking at good data first

## 4. Check data with faults

```bash
./scripts/plant reset
./scripts/plant up mqtt db
./scripts/plant run --backfill 3 --faults all
```

- `--faults all`: the three sensor faults of episode 23 and the three network faults of episode 24, in one run
- wait about three minutes

```bash
./scripts/plant check
```

```
checked the last 3 h: 117728 live values of 20 tags, 607 shots, 609 inspections   (times in UTC)
  FAIL  limits      a value that cannot be
          IMM-03 MoldTemperature: 1 value(s) outside 10 to 120, e.g. 3276.7 at 02:30
          shots of IMM-03: mold_temp_c outside 10 to 120 in 6 shot(s), from shot 95
  FAIL  silence     one tag says nothing
          IMM-01 MeltTemperature: silent for 36 min, 01:30 to 02:06
  FAIL  frozen      the same value again and again
          shots of IMM-01: melt_temp_c = 231.93 in 31 shots in a row, until shot 69
          shots of IMM-03: mold_temp_c = 3276.7 in 6 shots in a row, until shot 100
  FAIL  jump        a level that changes by a factor
          HU-01 Pressure: level 13.9 -> 139 at about 03:10, factor 9.96
  FAIL  outage      every tag silent at once
          20 of 20 tags silent from 01:36 to 01:42: 6 min without data
  FAIL  counter     a counter that jumps
          shots of IMM-01: 7 shot(s) missing before shot 45 at 01:43
          shots of IMM-02: 6 shot(s) missing before shot 44 at 01:43
          shots of IMM-03: 6 shot(s) missing before shot 44 at 01:43
  FAIL  duplicates  the same key twice
          shots: 57 row(s) are a second copy of the same machine_id + shot_no
          inspections: 57 row(s) are a second copy of the same station_id + inspect_no
  FAIL  clock       an order of events that cannot be
          inspections are -18 s from where the belt time puts them, from about 03:00 on
0 of 8 checks passed, 8 failed
```

- every finding says where, when and how much: enough to go and look
- one fault can trip two checks: the broken wire is found by `limits`, and its six equal shot records by `frozen`
- two faults can hide in each other: during the outage all tags are silent, and `silence` reports only the tag that is silent for much longer than the others

```bash
echo $?
```

- the command ends with exit code 1 when a check failed, and 0 when all passed: a script or a scheduler can act on it

## 5. What the checks cannot tell

| | |
|---|---|
| a machine that runs cold | passes: in both runs `IMM-02` had a cold mold for almost an hour, and no check fails. The data was true; the process was not good. That is the job of episodes 27 to 30 |
| a wrong value inside the limits | passes, unless it freezes or jumps |
| a fault nobody thought of | passes: a rule finds only what somebody wrote down |
| why | a check says what the data looks like, not what broke |

- a data check answers one question: can this data be trusted? It comes before every other analysis

Where the data and the faults come from, as in episodes 23 and 24:

| | |
|---|---|
| the values | the Python process model; Isaac Sim is not running, and there are no sensors |
| the faults | Python code: `plant/faults.py` and `datalayer/gateway_faults.py` (episode 23-1) |
| the checks | know nothing about that code: they only read the database |

## 6. Stop

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `datalayer/checks.py`: the eight checks, their limits, and the command
- `tests/test_checks.py`: each check on a few rows made by hand
