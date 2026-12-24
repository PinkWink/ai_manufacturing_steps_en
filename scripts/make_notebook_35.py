"""Write notebooks/35_cnn_classifier.ipynb (the notebook of episode 35) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 35. A CNN Classifier

A network for pictures. It learns from labeled examples what a sag and what a pinhole look like,
wherever on the panel they are.

1. the pictures and their labels
2. a convolution: one small filter, slid over the picture
3. the network
4. training
5. the test
6. panels that swing
7. where does it look?
""")

md("## 1. The pictures")
code("""
import sys
sys.path.insert(0, "..")
import inspect
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import torch
from torch import nn
from ml import vision

device = "cuda" if torch.cuda.is_available() else "cpu"
labels, pictures = vision.load("../data/images/paint")
x = vision.prepare(pictures)                                             # light taken out, as in episode 33
y = torch.tensor([vision.KINDS.index(kind) for kind in labels["label"]])
cut = int(len(labels) * 0.6)
x_train, y_train, x_test, y_test = x[:cut].to(device), y[:cut].to(device), x[cut:].to(device), y[cut:].to(device)
x.shape, dict(labels["label"][:cut].value_counts()), device
""")
md("""
The same 620 pictures and the same split as in episode 33. But this time the network sees the labels,
also of the bad panels: 67 sags and 78 pinholes among the 372 training pictures. That is **supervised learning**.

(The pictures are rendered by Isaac Sim; the defects are drawn shapes, not a real paint line.)
""")

md("""
## 2. A convolution

A **filter** is a tiny picture of weights, here 5 x 5. A convolution slides it over the whole picture and writes down,
at every position, how well the picture fits the filter there. This filter fits a dark dot on a brighter surround.
""")
code("""
dot = torch.full((5, 5), 1 / 16)                        # a bright surround ...
dot[1:4, 1:4] = -1 / 9                                  # ... minus a dark middle: this filter answers to a dark dot
i = int(np.flatnonzero(labels["label"] == "pinhole")[2])
answer = nn.functional.conv2d(x[i:i + 1], dot[None, None], padding=2)[0, 0]

fig, (a, b, c) = plt.subplots(1, 3, figsize=(11, 3.8))
a.imshow(pictures[i], cmap="gray", vmin=0, vmax=1); a.set_title("a panel with pinholes")
b.imshow(dot, cmap="gray"); b.set_title("the filter, 5 x 5")
c.imshow(answer.clamp(min=0), cmap="magma"); c.set_title("the answer of the filter")
for ax in (a, b, c):
    ax.set_xticks([]); ax.set_yticks([])
""")
md("""
One filter, 25 weights, and it finds every dot, wherever it is: the same weights are used at every position.
(It also answers a little to the edge of the panel.)
A fully connected layer would need separate weights for a dot in every place.

We wrote this filter by hand. A **convolutional neural network**, CNN, learns its filters, with the four steps of episode 34.
""")

md("## 3. The network")
code("""
print(inspect.getsource(vision.paint_cnn))
""")
code("""
torch.manual_seed(0)
model = vision.paint_cnn().to(device)
sum(p.numel() for p in model.parameters()), 256 * 256 * 64
""")
md("""
- three blocks: 16, 32, 64 learned filters of 3 x 3; after each block the picture is half as wide
- `AdaptiveMaxPool2d(1)`: for each of the 64 last filters, only its strongest answer anywhere in the picture
- `Linear(64, 3)`: three scores, for good, sag and pinhole

About 60 thousand weights. A fully connected layer with 64 neurons on these pictures would need four million.
""")

md("## 4. Training")
code("""
def moved(batch, most=32):
    # each picture shifted by a random number of pixels, up to `most` in each direction
    out = torch.empty_like(batch)
    for i in range(len(batch)):
        down, right = torch.randint(-most, most + 1, (2,)).tolist()
        out[i] = torch.roll(batch[i], (down, right), dims=(1, 2))
    return out

loss_fn = nn.CrossEntropyLoss()                         # the loss for more than two classes
optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
curve = []
for epoch in range(30):                                 # an epoch: once through all training pictures
    model.train()
    order = torch.randperm(cut, device=device)
    for start in range(0, cut, 32):                     # 32 pictures at a time: a mini-batch
        batch = order[start:start + 32]
        optimizer.zero_grad()
        loss = loss_fn(model(moved(x_train[batch])), y_train[batch])
        loss.backward()
        optimizer.step()
    model.eval()
    with torch.no_grad():
        curve.append((loss_fn(model(x_train), y_train).item(), loss_fn(model(x_test), y_test).item()))

curve = np.array(curve)
plt.figure(figsize=(8, 3.2))
plt.plot(curve[:, 0], label="training pictures"); plt.plot(curve[:, 1], label="test pictures")
plt.xlabel("epoch"); plt.ylabel("loss"); plt.yscale("log"); plt.legend(); plt.grid(True)
curve[-1].round(3)
""")
md("""
The four steps of episode 34, in mini-batches of 32 pictures. Both losses fall together.

One thing is new: `moved()`. Before each step, every picture of the batch is shifted by a random number of pixels.
The network never sees the same picture twice, and it cannot learn where a panel hangs. Changing the training pictures
in ways that do not change their label is called **data augmentation**. Without it this network works too, most of the time:
now and then a training run without it called some swinging panels bad.
""")

md("## 5. The test")
code("""
def predict(inputs):
    model.eval()
    with torch.no_grad():
        return torch.cat([model(inputs[i:i + 100].to(device)).argmax(dim=1) for i in range(0, len(inputs), 100)]).cpu().numpy()

def table(true, predicted):
    names = np.array(vision.KINDS)
    return pd.crosstab(pd.Series(names[true], name="really"), pd.Series(names[predicted], name="network says")).reindex(index=names, columns=names, fill_value=0)

table(y[cut:].numpy(), predict(x[cut:]))
""")
md("""
Rows: what the panel really is. Columns: what the network says. Everything on the diagonal is right.
It finds the bad panels as well as the pixel statistics did, and it also says which defect it is.
""")

md("""
## 6. Panels that swing

The second set of episode 33: panels that move and turn three times as far.
The pixel statistics raised an alarm for 79 of the 128 good ones. The network has not seen these pictures.
""")
code("""
swing_labels, swing_pictures = vision.load("../data/images/paint_swing")
swing_y = np.array([vision.KINDS.index(kind) for kind in swing_labels["label"]])
swing_says = predict(vision.prepare(swing_pictures))
table(swing_y, swing_says)
""")
md("""
The network does not care where the panel hangs. A convolution answers to a stripe or a dot at any position,
and in training the panel was at a new place in every step.
""")

md("## 7. Where does it look?")
code("""
def looked_at(picture_x, kind):
    # the score for `kind` minus the score for good, at each of the 32 x 32 last positions
    model.eval()
    with torch.no_grad():
        features = model[:-3](picture_x.to(device))[0]                       # 64 filters, 32 x 32 answers each
        scores = torch.einsum("khw,ck->chw", features, model[-1].weight)       # the last layer, applied at every position
    k = vision.KINDS.index(kind)
    return (scores[k] - scores[0]).cpu().numpy()

fig, axes = plt.subplots(2, 3, figsize=(10, 5.2))
swing_x = vision.prepare(swing_pictures)
chosen = [int(np.flatnonzero(swing_labels["label"] == kind)[1]) for kind in ("sag", "pinhole", "good")]
maps = [looked_at(swing_x[i:i + 1], kind) for i, kind in zip(chosen, ("sag", "pinhole", "pinhole"))]
strongest = max(m.max() for m in maps[:2])                                   # one scale for all three maps
for column, (i, m) in enumerate(zip(chosen, maps)):
    axes[0, column].imshow(swing_pictures[i], cmap="gray", vmin=0, vmax=1)
    axes[0, column].set_title(f"{swing_labels['label'][i]}: the network says {vision.KINDS[swing_says[i]]}")
    axes[1, column].imshow(m, cmap="magma", vmin=0, vmax=strongest)
    for ax in axes[:, column]:
        ax.set_xticks([]); ax.set_yticks([])
""")
md("""
The bright spots of the lower row are the places that made the network say sag or pinhole: the marks themselves.
For the good panel there is no such place. Looking at this map is a cheap check that a network learned
the defect, and not something else that happened to come with it.
""")
code("""
torch.save(model.state_dict(), "../" + vision.CNN_FILE)
vision.CNN_FILE
""")
md("""
The trained network is saved for the next episodes.

| | Pixel statistics, episode 33 | CNN |
|---|---|---|
| learns from | 227 good pictures | 372 pictures with labels, 145 of them bad |
| still panels | 0 false alarms, 109 of 110 found | the table of part 5 |
| swinging panels | 79 false alarms on 128 good panels | the table of part 6 |
| says which defect | no | yes |
| a defect it never saw | raises an alarm | has no class for it |

The last row is the price. A classifier knows only the defects it was shown. Episode 36 goes back to learning from good panels only, with a network.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "35_cnn_classifier.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
