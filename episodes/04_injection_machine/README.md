# 4. The Injection Molding Machine

One injection molding machine stands in the empty factory of episode 3. It runs its cycle again
and again, makes one part per cycle, and sometimes makes a bad one.

- the six phases of one cycle
- the six molding conditions we can set
- three defects and the condition behind each of them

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
./scripts/plant step 4
```

- Isaac Sim opens with the factory hall, machine `IMM-01` and a control panel on the right
- the first start takes longer: the building is downloaded from the NVIDIA asset server
- each finished shot prints one line in the terminal

## 3. One cycle

| Phase | Time | What happens |
|---|---|---|
| mold close | 4 s | the moving platen closes the mold |
| inject | 3 s | the screw pushes melt into the cavity, pressure rises |
| hold | holding time (8 s) | holding pressure keeps feeding melt while the part shrinks |
| cool | cooling time (28 s) | the part freezes, the screw goes back and prepares the next shot |
| mold open | 4 s | the mold opens, the part is visible |
| eject | 10 s | the take-out arm lifts the part out and puts it on the table |

- one cycle takes about 57 s at the nominal setpoints
- `Speed` makes plant time run faster: the slider goes up to 20, the buttons jump to `x1`, `x5`, `x10`
- the `View` buttons move the camera: `Machine`, `Mold`, `Part`

## 4. Molding conditions

| Setpoint | Nominal | Unit |
|---|---|---|
| Mold temperature | 60 | degC |
| Melt temperature | 230 | degC |
| Injection pressure | 90 | MPa |
| Holding pressure | 55 | MPa |
| Holding time | 8 | s |
| Cooling time | 28 | s |

- a shot never hits its setpoints exactly: every value scatters a little from shot to shot
- `Expected defect rate` shows what the current setpoints will cost

## 5. Three defects

| Button | Change | Defect | What you see on the part |
|---|---|---|---|
| Short cooling | cooling time 22 s | sink mark | two shallow dents |
| Cold mold | mold temperature 52 degC | flow mark | dark streaks |
| Low pressure | injection pressure 76 MPa, melt 216 degC | short shot | the part is too short |

- press a `Try` button, then watch the next shots in the `Part` view
- `Nominal` puts every setpoint back
- a setpoint applies from the next shot: the shot in the mold keeps its values

## 6. Stop

- close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step04_injection_machine.py`: this step
- `factory/injection.py`: the machine and the part, built from boxes and cylinders
- `factory/panels.py`: the control panel
- `plant/process.py`: conditions → cycle time and defect probability
- `plant/sim.py`: the machine as a state machine that steps through the phases

Episode 4-1 reads this code.
