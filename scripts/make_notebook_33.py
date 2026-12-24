"""Write notebooks/33_pixel_statistics.ipynb (the notebook of episode 33) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 33. A Baseline with Pixel Statistics

Before any neural network: how far do we get with a mean and a standard deviation?
The idea is the one of the control chart in episode 28, for every pixel: learn what is normal from good panels,
and raise an alarm when a picture leaves that range.

1. the pictures, and a split
2. the normal picture: mean and standard deviation of every pixel
3. take the light out
4. how unusual is each pixel?
5. one number for a picture, and a threshold
6. the test
7. the limit: a panel that swings
""")

md("## 1. The pictures")
code("""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from PIL import Image

def load(folder):
    folder = Path(folder)
    labels = pd.read_csv(folder / "labels.csv")
    gray = np.stack([np.asarray(Image.open(folder / name)).mean(axis=2) for name in labels["file"]])
    return labels, gray.astype(np.float32)

labels, pictures = load("../data/images/paint")
bad = (labels["label"] != "good").to_numpy()
first = np.arange(len(labels)) < int(len(labels) * 0.6)        # the first 60 percent: to learn from
normal = first & ~bad                                           # of those, only the good panels
pictures.shape, int(normal.sum()), int((~first).sum())
""")
md("""
620 pictures as one array. The method learns from 227 good panels only, and never sees a bad one.
The last 248 pictures are the test.
""")

md("## 2. The normal picture")
code("""
mean, std = pictures[normal].mean(axis=0), pictures[normal].std(axis=0)

fig, (a, b) = plt.subplots(1, 2, figsize=(9, 4.2))
a.imshow(mean, cmap="gray", vmin=0, vmax=255); a.set_title("mean of 227 good panels")
shown = b.imshow(std, cmap="magma"); b.set_title("standard deviation"); plt.colorbar(shown, ax=b)
for ax in (a, b):
    ax.set_xticks([]); ax.set_yticks([])
""")
md("""
Left, the average good panel. Right, how much each pixel varies from one good panel to the next.

- the bright frame: the edge of the panel is not always at the same place
- the middle of the panel varies by about 16 gray levels: that is the lamp, not the paint
""")

md("""
## 3. Take the light out

A brighter lamp makes every pixel of the panel brighter by the same factor.
So we divide each picture by the brightness of its own panel.
""")
code("""
def without_light(pictures):
    middle = np.median(pictures[:, 60:200, 90:166], axis=(1, 2))        # the brightness of the panel in each picture
    return pictures / middle[:, None, None]

flat = without_light(pictures)
mean, std = flat[normal].mean(axis=0), flat[normal].std(axis=0)
ROWS, COLS = slice(40, 216), slice(75, 181)                              # a window that is always on the panel
float(np.median(pictures[normal].std(axis=0)[ROWS, COLS])) / 160, float(np.median(std[ROWS, COLS]))
""")
md("""
Inside the window a good pixel varied by about 10 percent. Without the light it varies by less than 1 percent.
The normal range has become ten times narrower, so a small mark now stands out.
""")

md("## 4. How unusual is each pixel?")
code("""
def unusual(flat):
    return np.abs(flat - mean) / (std + 0.01)          # distance from the mean, in standard deviations

z = unusual(flat)
test = np.flatnonzero(~first)
examples = [test[labels["label"][test] == kind][2] for kind in ("good", "sag", "pinhole")]

fig, axes = plt.subplots(2, 3, figsize=(10, 5.2))
for (top, bottom), i in zip(axes.T, examples):
    top.imshow(pictures[i], cmap="gray", vmin=0, vmax=255); top.set_title(labels["label"][i])
    bottom.imshow(z[i], cmap="magma", vmin=0, vmax=10)
    for ax in (top, bottom):
        ax.add_patch(plt.Rectangle((COLS.start, ROWS.start), COLS.stop - COLS.start, ROWS.stop - ROWS.start, fill=False, color="cyan"))
        ax.set_xticks([]); ax.set_yticks([])
""")
md("""
The lower row shows, for every pixel, how many standard deviations it is away from the normal picture.
The stripe and the dots light up. So does the edge of the panel, in every picture: it moves.
That is why we only look inside the blue window.
""")

md("## 5. One number for a picture")
code("""
def score(flat):
    return unusual(flat)[:, ROWS, COLS].max(axis=(1, 2))          # the most unusual pixel in the window

scores = score(flat)
threshold = float(np.percentile(scores[normal], 99))

plt.figure(figsize=(9, 3))
plt.hist(scores[normal], bins=30); plt.axvline(threshold, color="red")
plt.xlabel("score of the 227 good panels we learned from"); plt.grid(True)
round(threshold, 2)
""")
md("""
The score of a picture is its most unusual pixel. Good panels score between 0.5 and 2.5.
We put the threshold where 99 of 100 good panels stay below it: that is all the tuning there is.
""")

md("## 6. The test")
code("""
def result(labels, scores, rows):
    table = pd.DataFrame(dict(label=labels["label"][rows], alarm=scores[rows] > threshold))
    return table.groupby("label")["alarm"].agg(pictures="size", alarms="sum")

result(labels, scores, ~first)
""")
code("""
missed = np.flatnonzero(~first & bad & (scores <= threshold))
fig, axes = plt.subplots(1, 2, figsize=(7, 3.4))
i = missed[0]
axes[0].imshow(pictures[i], cmap="gray", vmin=0, vmax=255); axes[0].set_title(f"missed: {labels['file'][i]}")
axes[1].imshow(z[i], cmap="magma", vmin=0, vmax=10); axes[1].set_title(f"score {scores[i]:.1f}")
for ax in axes:
    ax.add_patch(plt.Rectangle((COLS.start, ROWS.start), COLS.stop - COLS.start, ROWS.stop - ROWS.start, fill=False, color="cyan"))
    ax.set_xticks([]); ax.set_yticks([])
len(missed)
""")
md("""
No false alarm on 138 good panels, and all but one of the 110 bad panels found.
The one it misses has its only mark outside the window.

For a mean and a standard deviation, that is a strong result. It is the bar for the networks of the next episodes.
""")

md("""
## 7. The limit

Everything rests on one assumption: a good panel looks the same in every picture, pixel for pixel.
The second folder has 200 panels that swing three times as far.
""")
code("""
swing_labels, swing = load("../data/images/paint_swing")
swing_scores = score(without_light(swing))
result(swing_labels, swing_scores, np.ones(len(swing), bool))
""")
code("""
i = int(np.flatnonzero((swing_labels["label"] == "good") & (swing_scores > threshold))[0])
moved = np.hypot(swing_labels["shift_x"], swing_labels["shift_z"]) * 100
fig, (a, b, c) = plt.subplots(1, 3, figsize=(12, 3.6))
a.imshow(swing[i], cmap="gray", vmin=0, vmax=255); a.set_title(f"a good panel, moved by {moved[i]:.0f} cm")
b.imshow(unusual(without_light(swing[i:i + 1]))[0], cmap="magma", vmin=0, vmax=10); b.set_title(f"score {swing_scores[i]:.0f}")
for ax in (a, b):
    ax.add_patch(plt.Rectangle((COLS.start, ROWS.start), COLS.stop - COLS.start, ROWS.stop - ROWS.start, fill=False, color="cyan"))
    ax.set_xticks([]); ax.set_yticks([])
good = swing_labels["label"] == "good"
c.scatter(moved[good], swing_scores[good], s=10); c.axhline(threshold, color="red"); c.set_yscale("log")
c.set_xlabel("good panels: moved by (cm)"); c.set_ylabel("score"); c.grid(True)
round(float(moved[i]), 1)
""")
md("""
Most good panels raise an alarm now. The edge of the panel has moved into the window, and to this method
an edge in the wrong place is as unusual as a defect.

| The baseline | |
|---|---|
| needs | good pictures only: no bad examples, no labels for defects |
| gives | a map that shows where the picture is unusual |
| costs | a mean and a standard deviation: no training, no GPU |
| breaks | when a good picture may look different: position, angle, a new backdrop inside the window |
| cannot | say what kind of defect it is |

A real cell answers with mechanics: it holds the panel still. The other answer is a model that learns
what a defect looks like, wherever it is. That is the rest of part 8.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "33_pixel_statistics.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
