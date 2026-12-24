# 32. Collecting Training Images from the Factory

Part 8 is about pictures: finding paint defects with a camera. A model needs many pictures of good
and of bad panels before it can learn anything. In this episode the factory gets a paint inspection
cell, and we take 620 pictures in it, each with its label.

- a closed cell behind the paint booth: one panel, two lamps, one camera
- why the cell is closed
- what we change from picture to picture: the panel, the light, the backdrop
- 620 pictures and a file of labels
- a first look at the pictures in a notebook

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Open the cell

```bash
./scripts/plant step 32
```

- the hall, the paint booth of episode 7, and behind it a dark box: the paint inspection cell `VI-02`
- the plant does not run in this step: the cell is a photo studio
- the panel on the right shows the picture of the camera, 256 x 256 pixels

| Button | What it does |
|---|---|
| `Open`, `Close` | takes away two walls, or puts them back |
| `Inside` | the view from behind the camera |
| `Good`, `Sag`, `Pinhole` | a new panel of that kind |
| `Dim`, `Normal`, `Bright` | the two lamps: 0.6, 1.0 and 1.4 times the normal brightness |
| `Dark`, `Gray`, `Light` | the wall behind the panel |
| `Everything at random` | a new panel, light and backdrop: what the collection does for every picture |

## 3. What is in the cell

- press `Open`, then `Inside`

| Part | |
|---|---|
| the panel | one painted outer panel, 0.75 m x 1.2 m, on a hook |
| two lamps | long lamps left and right of the camera, turned toward the panel |
| the camera | 2.6 m in front of the panel; it sees 1.45 m x 1.45 m |
| the backdrop | the wall behind the panel |
| the walls | matte black inside |

- with the walls open, the light of the hall falls on the panel: look at the picture of the camera
- press `Close`: only the two lamps are left
- an inspection cell is closed for that reason: the picture must not depend on the weather or on the lamp above the next machine

## 4. Two kinds of defects

| Label | What it is | In the picture |
|---|---|---|
| `good` | nothing wrong | an even gray |
| `sag` | paint that ran down before it dried | one to three stripes, a little darker, with a drop at the end |
| `pinhole` | small craters, from solvent or moisture that broke through the film | two to eight dark dots, two to five pixels wide |

- press `Sag` a few times: every panel has other stripes, in other places
- the same for `Pinhole`
- a good panel is not always the same either: its tone, its position and its angle change a little

## 5. What else changes

| Changed | Range | Why |
|---|---|---|
| brightness of the lamps | 0.6 to 1.4 | lamps age, and get replaced |
| left lamp against right lamp | 0.75 to 1.25 | one side is never exactly as bright as the other |
| backdrop | dark, gray, light | what stands behind the panel must not matter |
| position of the panel | 4 cm left or right, up or down | a hanging panel swings |
| angle of the panel | 2.5 degrees | |

- a model learns whatever separates the labels in its pictures
- if every bad panel were photographed under a dim lamp, the model would learn "dim means bad"
- so everything that must not matter is changed at random, for good and bad panels alike
- this is called domain randomization

## 6. Take pictures

- press `Close`, then `20` in the row `Take`
- the panel counts: `Pictures stored  20`; close the Isaac Sim window

Without the window, 600 more:

```bash
./scripts/plant step 32 --headless --collect 600
```

```
   40 pictures   last: 000039_good.png  light 0.93  backdrop gray
   ...
stored in .../data/images/paint: 365 good, 119 sag, 136 pinhole
```

- about five minutes; one picture takes a third of a second
- six of ten panels are good, the others are sag or pinhole, half and half
- a second run goes on after the pictures that are there

```bash
ls data/images/paint | head -4
head -4 data/images/paint/labels.csv
```

| File | |
|---|---|
| `000003_sag.png` | a picture: its number and its label |
| `labels.csv` | one row for each picture: file, label, light, balance, backdrop, shift_x, shift_z, angle, marks |

- the label is known because we made the panel: the simulation does the labeling
- `data/` is not part of the repository: your pictures stay on your computer
- to start again: `rm -r data/images/paint`

## 7. Look at the pictures

```bash
./scripts/plant notebook
```

- open `32_looking_at_the_images.ipynb`

| Part of the notebook | What it shows |
|---|---|
| the labels | 365 good, 136 pinhole, 119 sag |
| a picture is an array | 256 x 256 x 3 numbers from 0 to 255 |
| examples | six pictures of each label |
| what else changes | the brightness of a picture follows the light, not the label |
| where a defect is | a close-up: a few dozen to a few hundred pixels, a little darker |

## 8. What is Isaac Sim, and what is not

| On the screen | Where it comes from |
|---|---|
| the pictures of the camera | Isaac Sim: a camera in the scene, rendered with RTX |
| the hall, the booth, the cell, the lamps | Isaac Sim |
| the defects | shapes we draw on the panel: darker boxes and drops for sag, dark flattened spheres for pinholes |
| which panel gets which defect | a random number in our Python code |

- nothing here simulates wet paint: no flow, no drying, no solvent
- real defects look different and vary more; a model trained on these pictures alone will not work on a real line
- what carries over is the method: a closed cell, changed conditions, labeled pictures

One thing about the renderer:

- the real-time renderer blends each frame with the frames before it
- a picture taken right after the panel changed shows a faint ghost of the panel before
- `capture()` in `factory/paint_inspection.py` moves the camera away for a moment before each picture; the renderer then starts fresh

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `factory/paint_inspection.py`: the cell — `PaintInspectionCell` with `randomize()` and `capture()`
- `factory/collect.py`: `Collector`, the files and the labels
- `factory/collect_panel.py`: the panel
- `factory/step32_collect_images.py`: this step
- `notebooks/32_looking_at_the_images.ipynb`, written by `scripts/make_notebook_32.py`
- `tests/test_collect.py`

Episode 38-1 reads this code.
