# 3. An Empty Factory

Before any machine moves in, we start the building and agree on where things are.

- the factory hall: building, lights, floor lines
- units and axes that every later episode uses
- the place of each piece of equipment, marked on the floor

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

Start here if you do not have the repository yet:

```bash
cd ~
git clone https://github.com/PinkWink/ai_manufacturing_steps_en.git
cd ai_manufacturing_steps_en
```

## 2. Run the factory

```bash
./scripts/plant step 3
```

- Isaac Sim opens with the factory hall and a panel named `Factory hall` on the right
- the first start takes longer: the building is downloaded from the NVIDIA asset server
- the building is the NVIDIA sample asset `Simple_Warehouse`; the wall on the camera side is hidden so we can look in

## 3. Units and axes

| What | Value |
|---|---|
| Length | meter |
| Up | +Z |
| The line runs along | +X |
| Machines stand toward | +Y |
| Time | plant seconds |

- the origin `(0, 0, 0)` is on the floor, on the center line of the conveyor
- the three bars at the origin are 2 m long: red = X, green = Y, blue = Z
- plant seconds are the time of the simulated plant: with `--speed 5` they run five times faster than the clock on the wall

## 4. Places on the floor

| Name | x (m) | y (m) | Arrives in |
|---|---|---|---|
| IMM-01 | -10.9 to -9.1 | 1.5 to 7.2 | episode 4 |
| IMM-02 | -7.0 to -5.0 | 1.5 to 7.2 | episode 5 |
| IMM-03 | -3.0 to -1.1 | 1.5 to 7.2 | episode 5 |
| HU-01 | -13.9 to -12.1 | 4.6 to 6.2 | episode 5 |
| Conveyor | -11.6 to 6.2 | -0.5 to 0.5 | episode 5 |
| Inspection | 0.7 to 2.3 | -1.1 to 1.1 | episode 6 |
| Paint booth | 11.5 to 15.5 | -0.6 to 2.6 | episode 7 |

- IMM = injection molding machine, HU = hydraulic unit
- parts flow in the +X direction: molding → conveyor → inspection → paint booth
- the cyan outlines and the axes belong to this step only; later steps put the real equipment there
- the two yellow lines are the edges of the safety aisle

## 5. Look around

| Button | What you see |
|---|---|
| Overview | the whole line from the open side of the building |
| Floor | along the line, from the molding end |
| Plan | the molding area from above |
| Origin | the axes from close up |

| Mouse, in the viewport | Camera |
|---|---|
| wheel | closer, farther |
| Alt + left drag | turn around the point you look at |
| middle drag | slide sideways and up, down |
| right drag | look around from where you stand |

- a `View` button always brings you back

## 6. Stop

- close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step03_empty_factory.py`: this step
- `factory/app.py`: starts Isaac Sim, camera, labels, the main loop
- `factory/hall.py`: the building, the lights, the aisle lines
- `factory/floorplan.py`: the axes and the outlines
- `factory/shapes.py`: boxes, cylinders, lights and materials
- `plant/layout.py`: where the equipment stands

Episode 3-1 reads this code.
