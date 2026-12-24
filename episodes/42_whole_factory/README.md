# 42. The Whole Factory, End to End

The last episode. Every piece of the course runs at the same time: the factory in Isaac Sim, the
data layer, the mobile robot with its fleet control, and three models that watch the line. Then we
look back at what we built, and at what it is not.

- one step with the whole factory
- four helper programs, started with one command
- a walk through the plant: a risk, an order, a worn bearing, a verdict
- the course on one page
- what is real, and what is a model

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed from earlier episodes: `data/defect_model.joblib` (30), `data/paint_cnn.pt` (35), `data/paint_autoencoder.pt` (36), the pictures of episode 32

## 2. Start the factory

```bash
./scripts/plant up mqtt
./scripts/plant step 42
```

- the injection line, the conveyor and its inspection, the hydraulic unit, the mobile robot, the paint booth, the paint inspection cell
- one OPC UA server for all of it
- the panel says `not heard` three times: the programs outside Isaac Sim are not running yet

## 3. Start the helpers

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant helpers
tail -f data/logs/predict.log data/logs/fleet.log data/logs/inspect.log
```

| Helper | From episode | Reads | Writes |
|---|---|---|---|
| gateway | 14 | OPC UA: values, events, alarms | MQTT topics `plant/...` |
| predictor | 31 | MQTT: every shot | MQTT: the risk of a bad part |
| fleet control | 20 | OPC UA: station signals; MQTT: the state of the robot | MQTT: VDA 5050 orders |
| inspector | 38 | MQTT: pictures of the paint camera | MQTT: a verdict |

- `helpers` starts the four programs in the background, with their output in `data/logs/`
- `tail -f` shows three of the logs as they grow; `Ctrl + C` ends the watching, not the helpers
- the panel in Isaac Sim turns to `running` as each helper is heard

## 4. A walk through the plant

| View | Do | See | Episodes |
|---|---|---|---|
| `Line` | press `IMM-02: cold mold` | the risk above the machine turns red, before the camera sees the part | 4 to 6, 29 to 31 |
| `Path` | wait | a full tote: the fleet control sends an order, the robot drives | 17 to 20 |
| `All` | press `Worn bearing` | the vibration of the hydraulic unit turns red | 5, 39, 40 |
| `Cell` | press `Humid air`, then `Scratch` | a picture, an alarm, a name | 7, 32 to 38 |

- `Nominal` and `New pump` put things back
- everything you see happens at once, and no program waits for another: they only share a broker and a server

## 5. Stop

- `Ctrl + C` in the second terminal ends the `tail`

```bash
./scripts/plant stop
```

- close the Isaac Sim window

```bash
./scripts/plant down
```

## 6. The course on one page

| Part | Episodes | What we built |
|---|---|---|
| 1 | 1, 2 | the plan, and the tools |
| 2 | 3 to 7 | the factory: molding machines, conveyor, inspection, hydraulic unit, paint booth |
| 3 | 8 to 12 | OPC UA: a server, tags, subscriptions, alarms, methods |
| 4 | 13 to 16 | MQTT, a gateway, TimescaleDB, Grafana |
| 5 | 17 to 20 | a mobile robot, VDA 5050, a fleet control |
| 6 | 21 to 26 | reading data, faults in sensors, links and robots, automatic checks |
| 7 | 27 to 31 | OEE, control charts, a decision tree, a forest, the prediction on the line |
| 8 | 32 to 38 | pictures: a baseline, a CNN, an autoencoder, real-time inspection |
| 9 | 39 to 42 | vibration, remaining useful life, process conditions, and this episode |

## 7. What is real, and what is a model

| | Where it comes from |
|---|---|
| the hall, the machines, the motion, the panels, the camera pictures | Isaac Sim |
| temperatures, pressures, defects, vibration, wear | Python formulas in `plant/`, chosen by us |
| OPC UA, MQTT, VDA 5050, TimescaleDB, Grafana | the real protocols and the real software |
| pandas, scikit-learn, PyTorch | the real libraries, on simulated data |

- the software around the plant is what a real plant uses; the plant itself is a model
- no number in this course is a statement about a real machine, a real process or a real product
- what carries over is the way of working: name the data, move it, check it, look at it, model it, and test the model before trusting it

## Code

- `factory/step42_whole_factory.py`: this step
- `factory/factory_panel.py`: the panel
- `scripts/plant`: the command `helpers`
