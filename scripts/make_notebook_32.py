"""Write notebooks/32_looking_at_the_images.ipynb (the notebook of episode 32) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 32. Looking at the Images

The paint inspection cell took 620 pictures. Before any model sees them, we look at them ourselves.

1. the list of pictures and their labels
2. a picture is an array of numbers
3. examples of each label
4. what else changes: light, backdrop, position
5. where a defect is
""")

md("## 1. The labels")
code("""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from PIL import Image

FOLDER = Path("../data/images/paint")
labels = pd.read_csv(FOLDER / "labels.csv")
labels.head()
""")
code("""
labels["label"].value_counts()
""")
md("""
Six of ten panels are good. In a real plant bad panels are far rarer, and collecting them takes months.
Here we could ask the simulation for as many as we like. That is the main reason to collect images in a simulator.
""")

md("## 2. A picture is an array")
code("""
def load(name):
    return np.asarray(Image.open(FOLDER / name))

picture = load(labels["file"][0])
picture.shape, picture.dtype, picture.min(), picture.max()
""")
md("""
256 rows, 256 columns, three colors. Each number is a brightness from 0 to 255.
The paint is gray, so the three colors are almost equal; from now on we use their mean: one number per pixel.
""")
code("""
def gray(name):
    return load(name).mean(axis=2)

gray(labels["file"][0])[100:104, 100:108].round(0)
""")

md("## 3. Examples")
code("""
fig, axes = plt.subplots(3, 6, figsize=(10.5, 5.2))
for row, kind in zip(axes, ("good", "sag", "pinhole")):
    for ax, name in zip(row, labels[labels["label"] == kind]["file"][:6]):
        ax.imshow(gray(name), cmap="gray", vmin=0, vmax=255)
        ax.set_xticks([]); ax.set_yticks([])
    row[0].set_ylabel(kind, fontsize=13)
plt.tight_layout()
""")
md("""
- **sag**: paint that ran down. A stripe a little darker than the panel, with a drop at its end
- **pinhole**: small craters. A few dark dots, two to five pixels wide

No two pictures are alike, also among the good ones: the light, the backdrop and the position of the panel change.
""")

md("## 4. What else changes")
code("""
labels["brightness"] = [gray(name)[60:200, 80:176].mean() for name in labels["file"]]      # the middle of the panel

fig, (a, b) = plt.subplots(1, 2, figsize=(12, 3.4))
for kind, part in labels.groupby("label"):
    a.scatter(part["light"], part["brightness"], s=8, label=kind)
a.set_xlabel("light (1.0 = normal)"); a.set_ylabel("brightness of the panel"); a.legend(); a.grid(True)
labels.boxplot("brightness", by="label", ax=b); b.set_title(""); fig.suptitle("")
b.set_ylabel("brightness of the panel");
""")
md("""
The brightness of a picture follows the light, not the label: good and bad panels lie on the same curve.
So the easy idea, "a dark picture is a bad panel", cannot work. We made it that way on purpose.
If all bad panels had been photographed under one lamp setting, a model would learn the lamp and not the defect.
""")
code("""
labels.groupby("backdrop")["label"].value_counts().unstack()
""")

md("## 5. Where a defect is")
code("""
def closeup(kind, size=64):
    name = labels[labels["label"] == kind]["file"].iloc[1]
    g = gray(name)
    panel = g[40:216, 70:186]
    smooth = np.median(panel)
    r, c = np.unravel_index(np.argmax(np.abs(panel - smooth)), panel.shape)     # the pixel that differs most from the panel
    r, c = int(np.clip(r + 40, size // 2, 256 - size // 2)), int(np.clip(c + 70, size // 2, 256 - size // 2))
    return g, g[r - size // 2:r + size // 2, c - size // 2:c + size // 2], (r, c)

fig, axes = plt.subplots(1, 4, figsize=(13, 3.6))
for k, kind in enumerate(("sag", "pinhole")):
    whole, cut, (r, c) = closeup(kind)
    axes[2 * k].imshow(whole, cmap="gray", vmin=0, vmax=255); axes[2 * k].set_title(kind)
    axes[2 * k].add_patch(plt.Rectangle((c - 32, r - 32), 64, 64, fill=False, color="red"))
    axes[2 * k + 1].imshow(cut, cmap="gray"); axes[2 * k + 1].set_title("64 x 64 pixels, contrast stretched")
for ax in axes:
    ax.set_xticks([]); ax.set_yticks([])
""")
md("""
A defect covers a few dozen to a few hundred of the 65536 pixels, and it is only a little darker than the paint around it.
That is the task of part 8: find those pixels, whatever the light is.

- episode 33: with statistics of the pixels
- episodes 34 to 36: with neural networks
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "32_looking_at_the_images.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
