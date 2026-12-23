# 5. Three Machines, a Hydraulic Unit and a Conveyor

The single machine of episode 4 becomes a line: three machines, one hydraulic unit that feeds
them, and a conveyor that carries the parts away.

- three injection molding machines, each in a different phase
- the conveyor: every part rides to the end of the belt
- the hydraulic unit: pressure, oil temperature, motor current, vibration
- a worn pump bearing, made on purpose

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line

```bash
./scripts/plant step 5
```

- Isaac Sim opens with the line and a panel named `Injection line` on the right
- each finished shot prints one line in the terminal, now with the machine in front
- start it faster with `./scripts/plant step 5 --speed 5`

## 3. Three machines

| Machine | x (m) | First cycle starts at |
|---|---|---|
| IMM-01 | -10 | 2 s |
| IMM-02 | -6 | 21 s |
| IMM-03 | -2 | 40 s |

- the three machines are the same machine three times: same setpoints, same model
- they start 19 s apart, so they are never in the same phase
- each machine has its own random numbers: the shots scatter differently
- the take-out arm now puts the part on the belt, not on a table

## 4. The conveyor

| Machine | Distance to the end of the belt | Ride |
|---|---|---|
| IMM-01 | 15.9 m | 199 s |
| IMM-02 | 11.9 m | 149 s |
| IMM-03 | 7.9 m | 99 s |

- belt speed: 0.08 m/s
- a part from IMM-01 is on the belt 100 s longer than a part from IMM-03
- this delay matters later: the inspection station sees a part long after its shot was made
- at the end of the belt the parts leave the line into the blue box

## 5. The hydraulic unit

| Value | Nominal | Unit | How often |
|---|---|---|---|
| Pressure | 14 | MPa | every second |
| Oil temperature | 46 | degC | every second |
| Motor current | 12 | A | every second |
| Vibration RMS | about 0.24 | g | every 10 s |
| Vibration kurtosis | about 2 | - | every 10 s |

- one pump, HU-01, feeds all three machines through the pipe along the back
- pressure and current follow the load: they rise a little while machines inject and hold
- the vibration comes from a sensor on the pump bearing: 1024 samples at 2000 Hz, about half a second
- the small ball on the pump is that sensor, and the lamp on the pole shows the same color: green, amber from 0.33 g, red from 0.60 g

## 6. A worn bearing

| Button | Pump age | What you see |
|---|---|---|
| New pump | 0 h | RMS about 0.24 g, kurtosis about 2, lamp green |
| Worn bearing | 1400 h | RMS about 0.4 g, kurtosis about 4, lamp amber |
| Near failure | 1480 h | RMS about 0.7 g, oil 5 degC hotter, current 1.5 A higher, lamp red, the pump shakes |

- the bearing is built to last 1500 h; the damage grows in the last 20 % of that life
- a flaw on the bearing makes a small impact each time a ball passes it: that raises RMS and kurtosis
- more friction: the motor draws more current and the oil gets hotter
- the machines keep making good parts the whole time: this trouble does not show in the product

## 7. Look around and stop

| Button | What you see |
|---|---|
| Line | the whole line |
| Machine | the three machines and the belt, from above |
| Belt | along the belt, from the far end |
| Hydraulic | the hydraulic unit |

- `Speed`: the slider, or the buttons `x1`, `x5`, `x10`
- stop: close the Isaac Sim window, or press `Ctrl + C` in the terminal

## Code

- `factory/step05_three_machines.py`: this step
- `factory/conveyor.py`: the belt and the parts riding on it
- `factory/hydraulic.py`: the hydraulic unit
- `factory/panels.py`: `LinePanel`
- `plant/sim.py`: `Plant` — the machines, the belt and the pump in one clock
- `plant/process.py`: `PumpUnit` — the pump and its bearing
- `plant/layout.py`: positions, belt speed, ride times

Episode 5-1 reads this code.
