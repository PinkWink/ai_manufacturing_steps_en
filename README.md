# AI for Manufacturing, Step by Step

Code for the PinkLAB video course **AI for Manufacturing, Step by Step**: a home-appliance production
line (injection molding, visual inspection, painting) is built step by step in Isaac Sim, connected
with OPC UA, MQTT and VDA 5050, stored in TimescaleDB, and analyzed in Jupyter notebooks.

The repository grows with the episodes. Each factory step is one file you can run on its own.

## Three layers

| Layer | What | Where |
|---|---|---|
| Factory | equipment and parts move in Isaac Sim | `factory/` |
| Data | OPC UA server, MQTT broker, TimescaleDB, Grafana | `datalayer/` |
| Analysis | notebooks read the database; a model predicts defects | `notebooks/`, `ml/` |

`plant/` holds the process models and the time-stepped simulation that all three layers share.
It is plain Python with NumPy and runs without Isaac Sim.

## Quick start

```bash
./scripts/plant setup            # Python environment for data layer and notebooks
./scripts/plant up               # MQTT broker, TimescaleDB, Grafana (docker, this PC only)
./scripts/plant run --backfill 8 # plant without Isaac Sim: 8 hours of history, then real time
./scripts/plant status
./scripts/plant notebook

./scripts/plant step 4 --speed 5 # the 3D factory of episode 4 (needs Isaac Sim 5.1 in ~/isaacsim)
```

## Factory steps

| Episode | File | What is added |
|---|---|---|
| 3 | `factory/step03_empty_factory.py` | building, lights, floor lines |
| 4 | `factory/step04_injection_machine.py` | one injection molding machine, its cycle, its defects |
| 5 | `factory/step05_three_machines.py` | three machines, the hydraulic unit, the conveyor |
| 6 | `factory/step06_inspection.py` | visual inspection station and reject pusher |
| 7 | `factory/step07_paint_booth.py` | paint booth: the line is complete |
| 8 | `factory/step08_first_server.py` | the machine of episode 4 with a first OPC UA server |
| 9 | `factory/step09_plant_server.py` | the whole plant with the OPC UA server of every value |
| 11 | `factory/step11_alarms.py` | the line of episode 6 with alarms and events |
| 12 | `factory/step12_control.py` | the same line with writable setpoints, methods and handshake signals |
| 17 | `factory/step17_mobile_robot.py` | the line of episode 6 with a mobile robot on a fixed path |
| 18 | `factory/step18_vda5050.py` | step 17; the robot reports its connection and state over VDA 5050 |
| 19 | `factory/step19_orders.py` | the robot waits for VDA 5050 orders and reports their progress |
| 20 | `factory/step20_fleet_control.py` | step 19 with station signals in OPC UA, for the fleet control program |
| 25 | `factory/step25_robot_faults.py` | step 20 with three faults of the robot: blocked, a closed edge, no connection |

## Episodes

Each episode has a guide with its commands and tables.

| Episode | Guide |
|---|---|
| 2 | [Setting Up: Isaac Sim, the Repository and Jupyter](episodes/02_setting_up/README.md) |
| 3 | [An Empty Factory](episodes/03_empty_factory/README.md) |
| 4 | [The Injection Molding Machine](episodes/04_injection_machine/README.md) |
| 5 | [Three Machines, a Hydraulic Unit and a Conveyor](episodes/05_three_machines/README.md) |
| 6 | [The Visual Inspection Station](episodes/06_inspection/README.md) |
| 7 | [The Paint Booth](episodes/07_paint_booth/README.md) |
| 8 | [OPC UA and Our First Server](episodes/08_first_server/README.md) |
| 9 | [Designing Tags for the Whole Line](episodes/09_designing_tags/README.md) |
| 10 | [Read and Subscribe](episodes/10_read_and_subscribe/README.md) |
| 11 | [Alarms and Events](episodes/11_alarms_and_events/README.md) |
| 12 | [Control Signals](episodes/12_control_signals/README.md) |
| 13 | [MQTT Basics](episodes/13_mqtt_basics/README.md) |
| 14 | [Topic Design and Events](episodes/14_topic_design/README.md) |
| 15 | [Storing Data in TimescaleDB](episodes/15_timescaledb/README.md) |
| 16 | [A Live Dashboard with Grafana](episodes/16_grafana/README.md) |
| 17 | [A Mobile Robot on a Fixed Path](episodes/17_mobile_robot/README.md) |
| 18 | [VDA 5050 in Brief](episodes/18_vda5050/README.md) |
| 19 | [Orders and State](episodes/19_orders_and_state/README.md) |
| 20 | [A Small Fleet Control Program](episodes/20_fleet_control/README.md) |
| 21 | [Reading Factory Data in a Notebook](episodes/21_reading_factory_data/README.md) |
| 22 | [Looking at the Process](episodes/22_looking_at_the_process/README.md) |
| 23 | [Equipment Faults](episodes/23_equipment_faults/README.md) |
| 24 | [Communication Faults](episodes/24_communication_faults/README.md) |
| 25 | [Mobile Robot Faults](episodes/25_mobile_robot_faults/README.md) |
| 26 | [Automatic Data Checks](episodes/26_automatic_data_checks/README.md) |
| 27 | [OEE](episodes/27_oee/README.md) |
| 28 | [SPC Control Charts](episodes/28_spc_control_charts/README.md) |
| 29 | [First Model: A Decision Tree](episodes/29_decision_tree/README.md) |
| 30 | [Random Forest and How to Score a Model](episodes/30_random_forest/README.md) |
| 31 | [Using the Prediction in the Factory](episodes/31_prediction_in_the_factory/README.md) |
| 32 | [Collecting Training Images from the Factory](episodes/32_collecting_training_images/README.md) |
| 33 | [A Baseline with Pixel Statistics](episodes/33_pixel_statistics/README.md) |
| 34 | [Neural Network Basics](episodes/34_neural_network_basics/README.md) |
| 35 | [A CNN Classifier](episodes/35_cnn_classifier/README.md) |
| 36 | [An Autoencoder](episodes/36_autoencoder/README.md) |
| 37 | [Comparing the Three Methods](episodes/37_comparing_three_methods/README.md) |
| 38 | [Putting the Model Back into the Factory](episodes/38_model_in_the_factory/README.md) |
| 39 | [Vibration and Degradation Trends](episodes/39_vibration_trends/README.md) |
| 40 | [Remaining Useful Life](episodes/40_remaining_useful_life/README.md) |
| 41 | [Recommending Process Conditions](episodes/41_recommending_conditions/README.md) |
| 42 | [The Whole Factory, End to End](episodes/42_whole_factory/README.md) |

## Requirements

- Ubuntu 24.04, NVIDIA RTX GPU, Isaac Sim 5.1 (factory layer)
- Docker with the compose plugin (data layer)
- Python 3.12

## License

Noncommercial use only.

| What | License |
|---|---|
| the code: every `.py`, `.sql`, `.yml`, `.json` and shell file, and the code cells of the notebooks | [PolyForm Noncommercial 1.0.0](LICENSE) |
| the guides: `README.md`, `episodes/`, the text cells of the notebooks | [CC BY-NC 4.0](LICENSE-docs.md) |

- you may use, change and share everything here for learning, teaching, research and other noncommercial purposes
- commercial use needs a separate agreement with PinkLAB
- versions of this repository up to commit `53bab67` were published under the MIT license; that license still applies to those versions
- `fleet/schemas/` holds JSON schemas of VDA 5050, copied from its repository; they are under the MIT license of the VDA, see `fleet/schemas/LICENSE.txt`
- the factory building is the NVIDIA sample asset `Simple_Warehouse`; it is loaded from the NVIDIA asset server and is not part of this repository
