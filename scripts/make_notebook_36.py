"""Write notebooks/36_autoencoder.ipynb (the notebook of episode 36) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 36. An Autoencoder

Back to learning from good panels only, as in episode 33, but with a network.
An autoencoder learns to rebuild a picture of good paint from a small code. What it cannot rebuild is unusual.

1. good panels only
2. the autoencoder
3. training on small pieces
4. what it rebuilds, and what it does not
5. where is the panel?
6. a score, a threshold, and the test
7. a defect nobody has seen before
""")

md("## 1. Good panels only")
code("""
import sys
sys.path.insert(0, "..")
import inspect
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import torch
import torch.nn.functional as F
from ml import vision

device = "cuda" if torch.cuda.is_available() else "cpu"
labels, pictures = vision.load("../data/images/paint")
x = vision.prepare(pictures).to(device)
cut = int(len(labels) * 0.6)
normal = torch.tensor(np.flatnonzero((np.arange(len(labels)) < cut) & (labels["label"] == "good").to_numpy()), device=device)
len(normal), device
""")
md("""
The same 227 good panels the pixel statistics learned from. No label of a defect is used anywhere in this notebook
until the test. That is **unsupervised learning**.

(The pictures are rendered by Isaac Sim; the defects are drawn shapes, not a real paint line.)
""")

md("## 2. The autoencoder")
code("""
print(inspect.getsource(vision.paint_autoencoder))
""")
md("""
Two halves. The **encoder** makes the picture smaller, three times by half, down to a **code**: 8 numbers for every 8 x 8 pixels.
The **decoder** builds a picture of the full size from the code. The network is trained to give back its own input.

The code is a bottleneck: 64 pixels have to pass through 8 numbers. That is enough for smooth paint, an edge, a gradient of light.
It is not enough for a dot of three pixels.
""")

md("""
## 3. Training on small pieces

227 pictures are few. But good paint looks the same everywhere, so we cut pieces of 64 x 64 pixels at random places:
every training step sees 32 new pieces.
""")
code("""
def pieces(count=32, size=64):
    which = normal[torch.randint(len(normal), (count,), device=device)].tolist()
    top, left = torch.randint(0, 256 - size + 1, (2, count)).tolist()
    return torch.stack([x[i, :, r:r + size, c:c + size] for i, r, c in zip(which, top, left)])

torch.manual_seed(0)
model = vision.paint_autoencoder().to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
curve = []
for step in range(5000):
    batch = pieces()
    optimizer.zero_grad()
    loss = (model(batch) - batch).abs().mean()          # the loss: how far is the rebuilt piece from the piece itself?
    loss.backward()
    optimizer.step()
    curve.append(loss.item())

plt.figure(figsize=(8, 3))
plt.plot(np.convolve(curve, np.ones(50) / 50, mode="valid")); plt.yscale("log")
plt.xlabel("step"); plt.ylabel("loss"); plt.grid(True)
sum(p.numel() for p in model.parameters())
""")
md("""
There is no label in this loop. The target is the input itself.
A network made of convolutions works on a picture of any size: trained on pieces, it can rebuild a whole picture.
""")

md("## 4. What it rebuilds, and what it does not")
code("""
def rebuilt(inputs):
    model.eval()
    with torch.no_grad():
        return torch.cat([model(inputs[i:i + 50]) for i in range(0, len(inputs), 50)])

def difference(inputs):
    return F.avg_pool2d((rebuilt(inputs) - inputs).abs(), 3, stride=1, padding=1)[:, 0]      # smoothed over 3 x 3 pixels

test = np.arange(cut, len(labels))
examples = [int(test[labels["label"][test] == kind][2]) for kind in ("good", "sag", "pinhole")]
fig, axes = plt.subplots(3, 3, figsize=(8.4, 5.2))
for row, i in zip(axes, examples):
    row[0].imshow(x[i, 0].cpu(), cmap="gray", vmin=-3, vmax=1.5); row[0].set_ylabel(labels["label"][i], fontsize=12)
    row[1].imshow(rebuilt(x[i:i + 1])[0, 0].cpu(), cmap="gray", vmin=-3, vmax=1.5)
    row[2].imshow(difference(x[i:i + 1])[0].cpu(), cmap="magma", vmin=0, vmax=0.3)
    for ax in row:
        ax.set_xticks([]); ax.set_yticks([])
for ax, title in zip(axes[0], ("the picture", "rebuilt", "the difference")):
    ax.set_title(title)
plt.tight_layout()
""")
md("""
The middle column is what the autoencoder thinks the picture should look like: a panel without marks.
The stripe and the dots are weaker in it, or missing, so they show up in the difference.

So does the edge of the panel: a sharp edge does not pass through the bottleneck either.
""")

md("""
## 5. Where is the panel?

The pixel statistics used a fixed window, and failed when the panel moved. This time the window is found in each picture:
the pixels about as bright as the middle, with a margin to the edge.
""")
code("""
print(inspect.getsource(vision.panel_mask))
swing_labels, swing_pictures = vision.load("../data/images/paint_swing")
swing_x = vision.prepare(swing_pictures).to(device)
fig, axes = plt.subplots(1, 4, figsize=(11, 3))
for ax, i in zip(axes, (0, 5, 8, 9)):
    ax.imshow(swing_pictures[i], cmap="gray", vmin=0, vmax=1)
    ax.contour(vision.panel_mask(swing_x[i:i + 1])[0].cpu().numpy(), levels=[0.5], colors="cyan")
    ax.set_xticks([]); ax.set_yticks([])
""")
md("""
The blue line follows the panel wherever it hangs. Inside it, the edge of the panel is 17 pixels away.
The price: a strip of about 10 cm along the edge is not inspected.
""")

md("## 6. A score, a threshold, and the test")
code("""
def score(inputs):
    out = [(difference(inputs[i:i + 50]) * vision.panel_mask(inputs[i:i + 50])).amax(dim=(1, 2)) for i in range(0, len(inputs), 50)]
    return torch.cat(out).cpu().numpy()                    # the largest difference on the panel

scores = score(x)
threshold = float(np.percentile(scores[normal.cpu().numpy()], 99))       # 99 of 100 good training panels stay below

def result(names, values):
    table = pd.DataFrame(dict(label=np.asarray(names), alarm=values > threshold))
    return table.groupby("label")["alarm"].agg(pictures="size", alarms="sum")

round(threshold, 3), result(labels["label"][cut:], scores[cut:])
""")
code("""
result(swing_labels["label"], score(swing_x))
""")
md("""
On still panels and on panels that swing, the autoencoder finds the bad ones, with at most a few false alarms.
The threshold lets one good panel in a hundred through by design.

It never saw a sag or a pinhole. It only knows what good paint looks like.
""")

md("""
## 7. A defect nobody has seen before

150 new pictures: good panels, and panels with a scratch. No model of this course has seen a scratch.
""")
code("""
new_labels, new_pictures = vision.load("../data/images/paint_new")
new_x = vision.prepare(new_pictures).to(device)
cnn = vision.paint_cnn().to(device)
cnn.load_state_dict(torch.load("../" + vision.CNN_FILE))            # the classifier of episode 35
cnn.eval()
with torch.no_grad():
    cnn_says = np.array(vision.KINDS)[torch.cat([cnn(new_x[i:i + 50]).argmax(dim=1) for i in range(0, len(new_x), 50)]).cpu().numpy()]

i = int(np.flatnonzero(new_labels["label"] == "scratch")[0])
fig, (a, b) = plt.subplots(1, 2, figsize=(7, 3.3))
a.imshow(new_pictures[i], cmap="gray", vmin=0, vmax=1); a.set_title(f"a scratch: the CNN says {cnn_says[i]}")
b.imshow((difference(new_x[i:i + 1]) * vision.panel_mask(new_x[i:i + 1]))[0].cpu(), cmap="magma", vmin=0, vmax=0.3); b.set_title("autoencoder: the difference")
for ax in (a, b):
    ax.set_xticks([]); ax.set_yticks([])
result(new_labels["label"], score(new_x)), pd.crosstab(new_labels["label"], pd.Series(cnn_says, name="CNN says"))
""")
md("""
The autoencoder raises an alarm for the scratches: they are not good paint.
The classifier raises an alarm too, but it has to choose one of the names it knows, and calls a scratch a sag.
Somebody who sorts the rejects by that name would look for the wrong cause.
""")
code("""
torch.save(model.state_dict(), "../" + vision.AUTOENCODER_FILE)
vision.AUTOENCODER_FILE
""")
md("""
| The autoencoder | |
|---|---|
| learns from | good pictures only |
| finds | whatever does not look like good paint, also a kind of defect it never saw |
| copes with | a panel that swings, because the window is found in each picture |
| cannot | name the defect; inspect the strip along the edge |
| needs | a threshold, as the pixel statistics did |

An honest remark. On this plain gray paint, a much simpler rule gives nearly the same map: compare each pixel with the
average of its neighbors. The autoencoder is a learned version of "what should be here", and that pays off when a good
surface is not plain: a texture, a seam, a printed mark. Our panels have none of these.

Episode 37 puts the three methods side by side.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "36_autoencoder.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
