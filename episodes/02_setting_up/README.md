# 2. Setting Up: Isaac Sim, the Repository and Jupyter

One PC with an NVIDIA GPU is enough for the whole course. In this episode we prepare it and
check that every piece works.

- Isaac Sim 5.1, unpacked into `~/isaacsim`
- the repository of the course
- a Python environment for the notebooks and, later, the data layer
- three checks: the GPU, the 3D factory, a notebook

## 1. What you need

| What | We use | Note |
|---|---|---|
| Operating system | Ubuntu 24.04 | |
| GPU | NVIDIA GeForce RTX 5060 Ti, 16 GB | any recent NVIDIA RTX card; see the Isaac Sim requirements |
| Free disk space | about 35 GB | Isaac Sim takes 21 GB unpacked, the download 9 GB |
| Python | 3.12 | comes with Ubuntu 24.04 |
| Isaac Sim | 5.1.0 | has its own Python inside |

- Docker is needed from part 4 on (MQTT, TimescaleDB); we install it there

## 2. Check the GPU

```bash
nvidia-smi
```

- you should see the name of your GPU and a driver version
- no table: install the NVIDIA driver first (Ubuntu: `Software & Updates` → `Additional Drivers`)

## 3. Install Isaac Sim 5.1

```bash
sudo apt install -y git unzip wget python3-venv
```

```bash
cd ~
wget https://download.isaacsim.omniverse.nvidia.com/isaac-sim-standalone-5.1.0-linux-x86_64.zip
```

```bash
mkdir ~/isaacsim
unzip isaac-sim-standalone-5.1.0-linux-x86_64.zip -d ~/isaacsim
```

```bash
cat ~/isaacsim/VERSION; echo
```

- the file has 8.8 GB; the download takes a while
- `~/isaacsim` is where the course expects Isaac Sim
- another folder works too: set `ISAACSIM_PATH` to it

## 4. Get the repository

```bash
cd ~
git clone https://github.com/PinkWink/ai_manufacturing_steps_en.git
cd ai_manufacturing_steps_en
```

| Folder | What is in it |
|---|---|
| `plant/` | the simulation of the plant, plain Python |
| `factory/` | the 3D factory in Isaac Sim, one file per step |
| `datalayer/` | OPC UA, MQTT, the database (from part 3 on) |
| `notebooks/` | the Jupyter notebooks |
| `episodes/` | one guide for each episode |
| `scripts/plant` | one command for everything |

## 5. The Python environment

```bash
./scripts/plant setup
```

- creates `.venv` in the repository and installs NumPy, pandas, Matplotlib, JupyterLab and the packages of the data layer
- Isaac Sim does not use this environment: it brings its own Python
- setup also puts the OPC UA package for Isaac Sim's Python into `.isaac_packages` (used from episode 8 on); the Isaac Sim folder itself is not changed

## 6. The plant command

```bash
./scripts/plant
```

| Command | What it does |
|---|---|
| `./scripts/plant step 3` | runs the 3D factory of episode 3 |
| `./scripts/plant notebook` | opens JupyterLab |
| `./scripts/plant setup` | the Python environment, once |
| `up`, `run`, `stop`, `status` | the data layer, from part 4 on |

## 7. Check the 3D factory

```bash
./scripts/plant step 3
```

- the first start takes a few minutes: Isaac Sim builds its caches and downloads the building
- you should see the empty factory hall of episode 3
- close the window to stop

## 8. Check a notebook

```bash
./scripts/plant notebook
```

- JupyterLab opens in the browser
- open `02_check_the_setup.ipynb` and run every cell: `Run` → `Run All Cells`
- a table of shots and a picture with three lines: the environment is ready
- stop JupyterLab with `Ctrl + C`, twice, in the terminal

## If something goes wrong

| What you see | What to do |
|---|---|
| `nvidia-smi: command not found` | install the NVIDIA driver, restart |
| `No such file or directory: .../isaacsim/python.sh` | Isaac Sim is not in `~/isaacsim`: move it, or set `ISAACSIM_PATH` |
| `No .venv yet` | run `./scripts/plant setup` |
| `ensurepip is not available` during setup | `sudo apt install -y python3-venv`, then setup again |
| the Isaac Sim window stays black for minutes at the first start | wait: the shader cache is built once |

## Files

- `scripts/plant`: the command
- `requirements.txt`: the packages of the Python environment
- `notebooks/02_check_the_setup.ipynb`: the check notebook
- `scripts/make_notebook_02.py`: writes that notebook
