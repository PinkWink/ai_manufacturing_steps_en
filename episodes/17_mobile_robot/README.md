# 17. A Mobile Robot on a Fixed Path

Part 5 adds transport. Good parts collect in a tote at the end of the line, and a mobile robot
carries each full tote to a pallet. In this episode the robot drives on a fixed path: a graph of
nodes and edges.

- the robot MR-01, the tote and the pallet
- the path as a graph: six nodes, seven edges
- one job: five tasks
- call the robot by hand

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line with the robot

```bash
./scripts/plant step 17
```

- the injection line of episode 6, and a robot in the aisle in front of it
- set the speed to `x5`
- the terminal prints a line when the robot picks a tote up and when it delivers it

## 3. What is new on the floor

| Thing | Where | What it does |
|---|---|---|
| Tote | on a stand at the end of the belt | collects good parts; full with 6 |
| Robot `MR-01` | waits at `Park` | carries one tote at a time, at 1.0 m/s |
| Path | cyan lines on the floor | where the robot may drive |
| Pallet | at `Drop` | the delivered totes |

- failed parts never reach the tote: the pusher of episode 6 takes them off the belt

## 4. The path is a graph

| Node | x (m) | y (m) | Place |
|---|---|---|---|
| `N1` | 6.9 | -1.7 | Pick |
| `N2` | 6.9 | -3.4 | |
| `N3` | 6.9 | -5.8 | |
| `N4` | -14.0 | -5.8 | |
| `N5` | -14.0 | -3.4 | Drop |
| `N6` | -3.0 | -3.4 | Park |

| Edge | Length (m) | Edge | Length (m) |
|---|---|---|---|
| `N1 -> N2` | 1.7 | `N4 -> N5` | 2.4 |
| `N2 -> N1` | 1.7 | `N5 -> N6` | 11.0 |
| `N2 -> N3` | 2.4 | `N6 -> N2` | 9.9 |
| `N3 -> N4` | 20.9 | | |

- a node is a place with coordinates; an edge says: from this node the robot may drive to that node
- edges have a direction: the big loop is one-way, only the short piece between `N1` and `N2` goes both ways
- the robot never leaves the edges; a route is a list of nodes, e.g. Pick to Drop: `N1, N2, N3, N4, N5`
- from `N3` there is no edge back to `N2`: the way to `N2` is once around the loop

## 5. One job

| Task | What happens | Time |
|---|---|---|
| drive to `N1` | from Park: `N6, N2, N1` | 11.6 m |
| load | the full tote goes onto the robot, an empty one starts to fill | 5 s |
| drive to `N5` | `N1, N2, N3, N4, N5` | 27.4 m |
| unload | the tote goes onto the pallet | 5 s |
| drive to `N6` | back to Park | 11.0 m |

- a job starts when a full tote waits at Pick and the robot is idle
- one job: 50 m of driving and 10 s of handling, about a minute; a tote fills in about two minutes

## 6. Try it

| Button | What it does |
|---|---|
| `Call the robot now` | starts a job at once; the robot takes the tote as it is, even with 2 parts |
| `Path`, `Pick`, `Drop`, `Top` | camera views; `Top` shows the graph from above |

## 7. What this robot is, and what it is not

- the robot is moved by a small Python model in `plant/transport.py`: it advances along the current edge by speed times time
- Isaac Sim draws the robot at that position. There is no physics, no motor, no localization, and the lidar on top is only a shape: Isaac Sim measures nothing here
- that is enough for this course: we need the logistics — who carries what, when — not the driving

## 8. Stop

- close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step17_mobile_robot.py`: this step
- `plant/layout.py`: `PATH_NODES`, `PATH_EDGES`
- `plant/transport.py`: `Graph`, `Transport`
- `factory/vehicle.py`: the robot, the path, the tote and the pallet in 3D
- `factory/transport_panel.py`: the panel
- `tests/test_transport.py`: routes, and one job from Park to Park

Episode 17-1 reads this code.
