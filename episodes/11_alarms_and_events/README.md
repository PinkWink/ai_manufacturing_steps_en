# 11. Alarms and Events

A value tells how the plant is. An event tells that something happened. In this episode the server
watches a few values, and when one crosses a limit it sends an event: an alarm.

- data changes and events: the difference
- the events the server already sends: shots, inspections
- a limit alarm, and an alarm with two stages
- the deadband
- an alarm as an event and as a tag

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line

```bash
./scripts/plant step 11
```

- the line of episode 6: three machines, the hydraulic unit, the conveyor, the inspection
- the paint booth is left out, so the panel has room for the buttons of the pump
- set the speed to `x5`

## 3. Events

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant events
```

```
waiting for events: ShotFinished, PartInspected, PanelPainted, PlantAlarm   Ctrl+C stops
08:00:58  ShotFinished   IMM-01  shot 1   cycle 56.1 s   mold 59.2 degC
08:01:19  ShotFinished   IMM-02  shot 1   cycle 57.7 s   mold 58.8 degC
08:02:21  PartInspected  VI-01   part 1 from IMM-03   pass   none
```

| | Data change (episode 10) | Event |
|---|---|---|
| What it is | the new value of one tag | a message that something happened |
| Fields | value, status, timestamp | as many as the event type defines, all sent together |
| Where a client subscribes | at each tag | at one object: here `AppliancePlant` |
| Afterwards | the tag still holds the value | gone: only clients that were listening have it |

- a shot has nine values; as an event they arrive in one piece, and no client has to collect them
- every event has `Time`, `SourceName`, `Message` and `Severity`; an event type adds its own fields

| Event type | When | Own fields |
|---|---|---|
| `ShotFinished` | a machine finished a shot | machine, shot number, the conditions of the shot |
| `PartInspected` | a part passed the camera | station, number, machine, result, defect type |
| `PanelPainted` | a panel passed the guns (not in this step) | booth, number, conditions, result |
| `PlantAlarm` | an alarm changed its state | equipment, alarm, state, value, limit |

## 4. A limit alarm

Press `IMM-02: cold mold` in the panel. With the next shot the terminal shows:

```
08:02:15  PlantAlarm     IMM-02  MoldTemperatureLow  Alarm    severity 800   mold temperature below 56 degC: 50.99 degC
```

- a limit alarm has one limit: the mold temperature must not be below 56 degC
- `Nominal` brings the setpoint back to 60 degC; an event with the state `Normal` follows

| Severity | Meaning in this course |
|---|---|
| 100 | back to normal |
| 500 | warning: plan a check |
| 800 | alarm: act now |

- OPC UA defines severity as a number from 1 to 1000; the plant decides what its numbers mean

## 5. An alarm with two stages

The pump of the hydraulic unit wears out. Its vibration has two limits.

| Button | Vibration RMS | Event |
|---|---|---|
| `Worn bearing` | about 0.42 g | `VibrationHigh  Warning`, above 0.33 g |
| `Near failure` | about 0.71 g | `VibrationHigh  Alarm`, above 0.60 g — and `OilTemperatureHigh  Alarm`, above 50 degC |
| `New pump` | about 0.23 g | both back to `Normal` |

- the warning comes long before the alarm: time to order a bearing and plan the stop
- the vibration is measured every 10 s of plant time, so an event can take a few seconds

## 6. The deadband

| Alarm | Limit | Deadband | Back to normal |
|---|---|---|---|
| `MoldTemperatureLow` | below 56 degC | 2 degC | above 58 degC |
| `OilTemperatureHigh` | above 50 degC | 1 degC | below 49 degC |
| `VibrationHigh` | above 0.33 g, 0.60 g | 0.03 g | below 0.30 g, 0.57 g |

- a measured value is noisy: near its limit it would cross the limit again and again
- without a deadband every crossing is an event; operators call that a chattering alarm
- with a deadband the alarm ends only when the value is clearly back

## 7. Only the alarms, and the state now

```bash
./scripts/plant events PlantAlarm
```

- an event type after `events`: only events of that type

An event is gone once it is sent. A client that connects later asks for the state:

```bash
./scripts/plant read HU-01.Alarms.VibrationHigh IMM-02.Alarms.MoldTemperatureLow
```

```
HU-01.Alarms.VibrationHigh         Warning   Good   plant time 08:01:20
IMM-02.Alarms.MoldTemperatureLow     Alarm   Good   plant time 08:02:15
```

- each alarm is also a tag in a group `Alarms`: `Normal`, `Warning` or `Alarm`
- the timestamp is the moment the alarm entered this state
- the terminal of Isaac Sim prints one line for each change as well

## 8. Stop

- `Ctrl + C` in the second terminal, then close the Isaac Sim window

## What this is not

- OPC UA has a complete alarm model, Alarms and Conditions: alarms that an operator acknowledges, confirms and shelves
- this course uses the two simple parts of it: an event for each change, and a tag for the state

## Code

- `factory/step11_alarms.py`: this step — step 6 plus the server
- `datalayer/alarms.py`: the rules and `AlarmMonitor`; plain Python
- `datalayer/alarm_server.py`: `AlarmServer`, the plant server with the group `Alarms` and the event type `PlantAlarm`
- `datalayer/client.py`: `events`
- `tests/test_alarms.py`: two stages and the deadband

Episode 12-1 reads this code.
