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
| Analysis | notebooks read the database | `notebooks/` |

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

## Requirements

- Ubuntu 24.04, NVIDIA RTX GPU, Isaac Sim 5.1 (factory layer)
- Docker with the compose plugin (data layer)
- Python 3.12
