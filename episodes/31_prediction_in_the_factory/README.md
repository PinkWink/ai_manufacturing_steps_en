# 31. Using the Prediction in the Factory

A model in a notebook helps nobody on the shop floor. In this episode the forest of episode 30 runs
next to the line: for every shot it says how likely the part is bad, a minute before the camera
sees the part. The factory in Isaac Sim shows that risk, and so does the Grafana dashboard.

- the predictor: one more client of the data layer
- the risk as a value on MQTT, like any other tag
- the factory shows it: in the panel and above each machine
- the alarm comes before the inspection
- the same value on the Grafana dashboard

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed from episode 30: the model file `data/defect_model.joblib`
- if it is missing: run the notebook of episode 30 again, or `./scripts/plant train` with a day of data in the database

## 2. Where the model runs

```
Isaac Sim (step 31) ── OPC UA ──> gateway ── MQTT ──> predictor
        ^                                                │
        └──────────────── MQTT: the risk <───────────────┘
```

| Program | What it does | Knows the model? |
|---|---|---|
| the factory, `./scripts/plant step 31` | makes shots, shows the risk | no |
| the gateway, `./scripts/plant gateway` | passes shots on to MQTT, as since episode 14 | no |
| the predictor, `./scripts/plant predict` | reads a shot, asks the forest, publishes the risk | yes |

- the model is not inside Isaac Sim: the predictor is a small program of its own
- it needs nothing but the MQTT broker; the plant, the gateway and the database are not changed
- that is the use of the data layer of part 4: a new program only subscribes and publishes

## 3. Start the factory

```bash
./scripts/plant up mqtt
./scripts/plant step 31
```

- the line of episode 12; set the speed to `x5`
- new in the panel: the row `Predicted` below each machine, still `no prediction`

## 4. Start the gateway and the predictor

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant gateway &
./scripts/plant predict
```

```
predictor: 200 trees, alarm at risk >= 0.3   waiting for shots on mqtt://127.0.0.1:1883   Ctrl+C stops
08:00:59  IMM-01  shot    1   risk 0.01
08:01:18  IMM-02  shot    1   risk 0.00
08:01:37  IMM-03  shot    1   risk 0.01
```

- one line for each finished shot: the plant time, the machine, the shot, the risk
- in Isaac Sim the row `Predicted` and a green text above each machine show the same number

| Topic | Who publishes | Payload |
|---|---|---|
| `plant/InjectionLine/IMM-02/events/shot` | the gateway | the six conditions of the shot |
| `plant/InjectionLine/IMM-02/Prediction/DefectRisk` | the predictor | `{"time": ..., "value": 0.82, "shot_no": 6, "alarm": true}` |

- the topic follows the rule of episode 14: plant, area, equipment, group, tag
- `value` is the share of the 200 trees that vote for bad; `alarm` is true at or above the threshold of episode 30, 0.3

## 5. Make bad parts

- in the panel of Isaac Sim press `IMM-02: cold mold`

```
08:06:03  IMM-02  shot    6   risk 0.82   ALARM
08:06:58  IMM-02  shot    7   risk 0.77   ALARM
08:07:36  VI-01   IMM-02 shot    6   FAIL flow_mark   <- alarm 94 s earlier
```

| When | What happens |
|---|---|
| the shot ends | the predictor publishes the risk; the panel and the text above the machine turn red |
| 94 s of plant time later | the part of that shot reaches the camera; the inspection says `FAIL` |

- the alarm is there one belt ride before the verdict: 144 s for `IMM-01`, 94 s for `IMM-02`, 44 s for `IMM-03`
- in that time the line makes more bad parts; an operator who reacts to the alarm saves them
- the row `Shots` of the panel shows `FLOW MARK` at once: the simulation knows what it made. A real machine does not; there, only the camera finds out
- `IMM-03: short cooling` does the same for the third machine; `Nominal` ends both
- a line with `PASS  <- alarm` is a false alarm, a line with `NO alarm: missed` a bad part the model did not see

## 6. Stop the predictor

- `Ctrl + C` in the second terminal

```
alarms: 76  (72 bad parts found, 4 false alarms)
no alarm: 54  (1 bad parts missed)
```

- the predictor kept the score: every prediction was checked against the inspection of its part
- your numbers differ: they depend on how long the buttons were on

```bash
kill %1
```

- that stops the gateway; then close the Isaac Sim window

## 7. The same value on the dashboard

The plant without Isaac Sim, in real time, with the database and Grafana:

```bash
./scripts/plant up
./scripts/plant run
./scripts/plant predict
```

In a second terminal, after a minute:

```bash
./scripts/plant write IMM-02.Setpoints.MoldTemperature 52
```

- open `http://127.0.0.1:3000`, the dashboard `Appliance Plant`, time range `Last 15 minutes`
- at the bottom there is a new panel: `Predicted defect risk of each shot`
- a point for each shot; the red line is the threshold; the points of `IMM-02` jump above it

| Why it works without new code | |
|---|---|
| the recorder of episode 15 stores every topic `plant/<area>/<equipment>/<group>/<tag>` | so it stores `Prediction/DefectRisk` |
| the panel is one SQL query on the table `tag_values` | `WHERE tag = 'Prediction/DefectRisk'` |

- in real time a machine makes a shot about once a minute: give it three or four minutes
- the factory of step 31 is not used for this part: its plant time starts at a fixed date, not now

## 8. What is Isaac Sim, and what is not

| On the screen | Where it comes from |
|---|---|
| the hall, the machines, the moving parts, the panel, the text above the machines | Isaac Sim |
| temperatures, pressures, shots, which part is bad | the Python process model, `plant/` |
| the verdict of the inspection station | the same Python model: no camera of Isaac Sim looks at the part |
| the risk | scikit-learn, in a program outside Isaac Sim |

- no sensor of Isaac Sim is used in this episode
- the model learned from simulated data: its numbers say nothing about a real molding process

## 9. What is still missing for a real line

| Missing | Why it matters |
|---|---|
| an action | an alarm that nobody acts on changes nothing; who stops the machine, or sets the part aside? |
| a watch on the model | a process drifts: a new resin, a new mold. The score of today is not the score in a month |
| new training | with new data, on a schedule, and a test before the new model replaces the old one |
| safety | a prediction is advice. It must never be the only thing between a fault and a person |

## 10. Stop

- `Ctrl + C` stops the predictor

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `ml/predict.py`: the predictor — `Predictor` makes and checks predictions, `main` is the MQTT part
- `ml/examples.py`, `ml/train.py`: the examples and the training of episode 30 without the notebook
- `factory/risk.py`: `RiskFeed`, the subscriber inside the factory
- `factory/step31_prediction.py`: this step — step 12 plus the feed
- `factory/panels.py`: `LinePanel(risk=...)`, the row `Predicted`
- `datalayer/grafana/dashboards/plant.json`: the new panel
- `tests/test_predict.py`
