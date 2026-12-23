# 7. The Paint Booth

The last station of the plant: a paint booth. Panels hang from an overhead rail, pass two spray
guns and leave painted. With it the line is complete.

- the booth PB-01: rail, spray guns, glass front
- four conditions of painting, and their nominal values
- two paint defects, sag and pinhole, and the condition behind each
- the whole plant in one window

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the plant

```bash
./scripts/plant step 7
```

- the line of episode 6, plus the paint booth at the far end
- the panel on the right now belongs to the booth; the injection line has two summary rows at the bottom
- the terminal prints one line for each painted panel

## 3. The booth

| What | Value |
|---|---|
| Booth | x = 11.5 m to 15.5 m, a glass wall at the front |
| Rail speed | 0.06 m/s |
| Spray guns | two, at x = 12.9 m |
| One panel every | 48 s |
| Ride on the rail | 10 m, 167 s |

- the panels are outer panels of the appliance: sheet metal with a gray primer
- they are a separate flow: the booth is not fed by the conveyor of the molded parts
- a panel turns white at the guns: that is the moment it counts as painted

## 4. Four conditions

| Setpoint | Nominal | Unit | Scatter from panel to panel |
|---|---|---|---|
| Booth temperature | 24 | degC | 0.6 |
| Booth humidity | 55 | % | 2.5 |
| Paint viscosity | 22 | s | 0.8 |
| Film thickness | 38 | um | 2.5 |

- viscosity is measured with a flow cup: the seconds a cup of paint needs to run out
- film thickness is the dry paint layer, in micrometers
- as in molding, a panel never gets its setpoints exactly

## 5. Two defects

| Defect | What you see | What causes it |
|---|---|---|
| Sag | paint that ran down, with a drop at the end | film thicker than 42 um, viscosity below 20.5 s, booth colder than 22 degC |
| Pinhole | tiny dark craters | humidity above 62 %, booth hotter than 26 degC, film thicker than 44 um |

- at the nominal setpoints: about 0.3 % sag and 0.2 % pinhole
- `Expected sag` and `Expected pinhole` in the panel show what the current setpoints will cost

## 6. Try it

| Button | Change | Expected |
|---|---|---|
| Humid air | booth humidity 75 % | pinhole about 79 % |
| Thick film | film thickness 52 um | sag about 66 % |
| Nominal | every setpoint back | below 1 % |

- a new setpoint applies to the next panel that reaches the guns
- watch the painted panels in the `Exit` view
- the sliders work as well: move one and watch the expected values

## 7. Look around and stop

| Button | What you see |
|---|---|
| Overview | the whole plant |
| Paint | the booth from the front |
| Guns | through the glass, at the spray guns |
| Exit | the painted panels as they leave |

- stop: close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step07_paint_booth.py`: this step, the whole plant
- `factory/paint.py`: the booth and the panels
- `factory/panels.py`: `PaintPanel`
- `plant/process.py`: `paint_defect_probs`, `make_panel`, `expected_paint_defects`
- `plant/sim.py`: `Plant.step` — one panel every 48 s

Episode 7-1 reads this code.
