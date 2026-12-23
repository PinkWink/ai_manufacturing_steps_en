# 6. The Visual Inspection Station

A camera looks at every part that rides by, decides pass or fail, and a pusher takes the failed
parts off the belt.

- the station VI-01: camera, lights, two lamps
- the reject pusher and the red bin
- trouble on one machine, and how long it takes until the station notices
- what the station knows about a part, and what it does not know

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line

```bash
./scripts/plant step 6
```

- the line of episode 5, plus the yellow frame over the belt: the inspection station `VI-01`
- the terminal now has two kinds of lines: one for each shot, one for each inspected part

## 3. The station

| Piece | Where | What it does |
|---|---|---|
| Camera | x = 1.5 m, 1.9 m above the floor | looks straight down at the belt |
| Light bars | beside the lens | even light on the part |
| Lamps | on top of the frame | green = pass, red = fail, for 1.5 s |
| Pusher | x = 3.6 m | shoves a failed part off the belt |
| Red bin | below the chute | collects the failed parts |
| Blue box | end of the belt | collects the good parts |

- a part is inspected at the moment it passes x = 1.5 m
- a failed part rides on for 26 s, 2.1 m, and is pushed off at x = 3.6 m
- the station in this course always judges correctly; a real one also makes mistakes

## 4. Look around

| Button | What you see |
|---|---|
| Line | the whole line |
| Inspection | the station from close up |
| Part | the part under the camera, from close up |
| Reject | the pusher, the chute and the red bin |

## 5. Trouble on one machine

| Button | Machine | Change | Defect |
|---|---|---|---|
| IMM-03: short cooling | IMM-03 | cooling time 22 s | sink mark |
| IMM-02: cold mold | IMM-02 | mold temperature 52 degC | flow mark |
| Nominal | all | every setpoint back to nominal | - |

- press a button and watch the `Setpoints` row of that machine in the panel
- the shot in the mold keeps its old values; the next one is the first bad shot
- the lamp of the station turns red only when that part arrives at x = 1.5 m

## 6. The delay

| Machine | Distance to the camera | Shot to inspection |
|---|---|---|
| IMM-01 | 11.5 m | 144 s |
| IMM-02 | 7.5 m | 94 s |
| IMM-03 | 3.5 m | 44 s |

- the station sees a bad part from IMM-01 more than two minutes after the shot
- in that time the machine has made two more parts with the same trouble

## 7. What the station knows

| It knows | It does not know |
|---|---|
| the time of the inspection | the shot number |
| the machine the part came from | the molding conditions of that shot |
| pass or fail, and the kind of defect | |

- a line in the terminal: `VI-01   part  14  from IMM-03  ->  FAIL  sink_mark`
- to find the shot that made a failed part, we must go back in time by the ride on the belt
- episode 22 does exactly that with the recorded data

## 8. Stop

- close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step06_inspection.py`: this step
- `factory/inspection.py`: the station, the pusher and the bins
- `plant/sim.py`: `Plant.step` — when a part is inspected, when it leaves the belt
- `plant/layout.py`: `INSPECT_X`, `REJECT_X`, `travel_time_s`
- `factory/panels.py`: `LinePanel`

Episode 6-1 reads this code.
