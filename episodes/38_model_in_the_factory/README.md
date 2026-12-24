# 38. Putting the Model Back into the Factory

The networks of part 8 have only seen files so far. In this episode they inspect panels as they come
out of the paint booth: every painted panel is photographed in the cell, and a verdict comes back
while the panel is still there.

- the paint booth of episode 7 feeds the inspection cell of episode 32
- the picture travels over MQTT
- the inspector: the autoencoder raises the alarm, the CNN names the defect
- the verdict in the factory
- a scratch on the running line

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed: `data/paint_cnn.pt` (episode 35), `data/paint_autoencoder.pt` (episode 36) and the pictures of episode 32 in `data/images/paint`

## 2. Where the networks run

```
Isaac Sim (step 38): booth -> cell -> camera ── MQTT: the picture ──> inspector
        ^                                                                │
        └───────────────── MQTT: the verdict <───────────────────────────┘
```

| Program | What it does | Knows the networks? |
|---|---|---|
| the factory, `./scripts/plant step 38` | paints panels, takes a picture of each, shows the verdict | no |
| the inspector, `./scripts/plant inspect` | reads a picture, asks both networks, publishes the verdict | yes |

- the same pattern as in episode 31: the model is one more client of the data layer
- the inspector could run on another computer, with a better graphics card, and the factory would not notice

## 3. Start the factory

```bash
./scripts/plant up mqtt
./scripts/plant step 38
```

- only the paint line runs in this step; set the speed to `x10`
- a panel is painted every 48 s of plant time; 112 s later it reaches the end of the rail and enters the cell
- the panel shows the picture of the camera and what the simulation made of the panel
- the row `Autoencoder` says `no inspector`: nobody answers yet

## 4. Start the inspector

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant inspect
```

```
inspector: autoencoder (alarm above 0.051) and CNN on cuda   waiting for pictures on mqtt://127.0.0.1:1883   Ctrl+C stops
08:02:01  VI-02  panel    1   score 0.034   CNN: good
08:02:49  VI-02  panel    2   score 0.032   CNN: good
```

- one line for each picture: the plant time, the panel, the score of the autoencoder, the answer of the CNN
- at the start the inspector sets the threshold of the autoencoder on the good panels of episode 32, as in episode 36

| Topic | Who publishes | Payload |
|---|---|---|
| `plant/PaintLine/VI-02/camera` | the factory | `{"time": ..., "panel_no": 7, "png": "..."}`: the picture as PNG, in base64 |
| `plant/PaintLine/VI-02/Inspection/Score` | the inspector | `{"time": ..., "value": 0.833, "panel_no": 7, "alarm": true, "cnn": "pinhole"}` |

- a picture of 256 x 256 pixels is about 30 kB: small enough for an MQTT message
- the verdict has the form of a tag, with a `value`: the recorder of episode 15 would store it like any other

## 5. Two networks, one verdict

| Network | Question | Answer |
|---|---|---|
| autoencoder, episode 36 | is this good paint? | a score; an alarm above the threshold |
| CNN, episode 35 | which defect could it be? | good, sag or pinhole |

- an alarm is raised if either of them objects
- the way through of episode 37: the method that needs only good panels decides, the classifier adds a name

## 6. Make bad panels

- in the panel press `Humid air`: the booth now makes pinholes

```
08:06:49  VI-02  panel    7   score 0.833   CNN: pinhole ALARM
08:07:37  VI-02  panel    8   score 1.104   CNN: pinhole ALARM
```

- the picture, `ALARM` and `pinhole` appear in the panel; above the cell a red text shows the verdict
- `Thick film` makes sags; `Nominal` ends both
- panels that were painted before `Nominal` are still on the rail: two or three more alarms follow

## 7. A scratch

- press `Scratch the next panel`

```
08:08:25  VI-02  panel    9   score 0.411   CNN: sag     ALARM
```

| | |
|---|---|
| the simulation made | `SCRATCH` |
| autoencoder | `ALARM` |
| CNN | `sag` |
| the panel counts | `Found, wrong name  1` |

- episode 36 on the running line: the alarm is right, the name is wrong
- what a plant does with such panels: set them aside, look at them, and when there are enough, teach the classifier the new class

## 8. Stop

- `Ctrl + C` in the second terminal: the inspector prints how many pictures it saw and how many alarms it raised
- close the Isaac Sim window

```bash
./scripts/plant down
```

## 9. What is Isaac Sim, and what is not

| On the screen | Where it comes from |
|---|---|
| the pictures of the camera | Isaac Sim: a camera in the cell, rendered with RTX |
| the hall, the booth, the moving panels, the cell | Isaac Sim |
| the defects | shapes we draw on the panel: darker boxes, small dark spheres, thin dark lines |
| which panel gets a defect | the Python process model of the booth, `plant/process.py` (humidity, film thickness); the scratch: a button |
| the verdict | PyTorch, in a program outside Isaac Sim |

- nothing here simulates wet paint
- the networks learned from rendered pictures of drawn defects; this is no statement about a real paint line

## 10. What is still missing for a real line

| Missing | Why it matters |
|---|---|
| a reject | here the verdict is only shown; a real cell moves the panel to a rework lane |
| a record | every picture with its verdict, so that a disputed panel can be looked at again |
| a check of the camera | a dirty lens or a dying lamp looks like a defect on every panel |
| new training | new colors, new parts, new defects: the networks of today are not the networks of next year |

## Code

- `factory/step38_inspection.py`: this step
- `factory/inspect_link.py`: `InspectionLink`, the MQTT side of the factory
- `factory/inspect_panel.py`: the panel
- `ml/camera_link.py`: the two messages
- `ml/inspect.py`: the inspector
- `tests/test_camera_link.py`

Episode 38-1 reads this code.
