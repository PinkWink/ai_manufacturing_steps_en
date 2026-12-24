"""Write notebooks/37_comparing_three_methods.ipynb (the notebook of episode 37) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 37. Comparing the Three Methods

Pixel statistics, a CNN classifier, an autoencoder: three ways to find a bad panel.
Here they meet the same pictures, and we ask the questions that decide which one to use.

1. three methods, one score each
2. three sets of pictures
3. the result
4. the threshold
5. how many labeled pictures does the classifier need?
6. how long does one picture take?
""")

md("## 1. Three methods, one score each")
code("""
import sys
sys.path.insert(0, "..")
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import torch
import torch.nn.functional as F
from torch import nn
from sklearn.metrics import roc_curve, roc_auc_score
from ml import vision

device = "cuda" if torch.cuda.is_available() else "cpu"
sets = {name: vision.load("../data/images/" + folder) for name, folder in
        (("still", "paint"), ("swing", "paint_swing"), ("new defect", "paint_new"))}
labels, pictures = sets["still"]
cut = int(len(labels) * 0.6)
normal = np.flatnonzero((np.arange(len(labels)) < cut) & (labels["label"] == "good").to_numpy())
tests = {"still": np.arange(cut, len(labels)), "swing": np.arange(len(sets["swing"][0])), "new defect": np.arange(len(sets["new defect"][0]))}
{name: dict(sets[name][0]["label"][rows].value_counts()) for name, rows in tests.items()}
""")
md("""
The three sets: still panels (the last 248 pictures of episode 32), panels that swing (episode 33),
and panels with a scratch, a defect no model was trained on (episode 36).

(All pictures are rendered by Isaac Sim; the defects are drawn shapes, not a real paint line.)
""")
code("""
# 1. pixel statistics, episode 33: the most unusual pixel in a fixed window
def flat(p):
    return p / np.median(p[:, 60:200, 90:166], axis=(1, 2))[:, None, None]

mean, std = flat(pictures[normal]).mean(axis=0), flat(pictures[normal]).std(axis=0)

def statistics_score(p):
    return (np.abs(flat(p) - mean) / (std + 0.01))[:, 40:216, 75:181].max(axis=(1, 2))

# 2. the CNN of episode 35: how sure is it that the panel is not good?
cnn = vision.paint_cnn().to(device)
cnn.load_state_dict(torch.load("../" + vision.CNN_FILE))

def cnn_score(p, model=None):
    model = (model or cnn).eval()
    x = vision.prepare(p).to(device)
    with torch.no_grad():
        chance = torch.cat([torch.softmax(model(x[i:i + 50]), dim=1) for i in range(0, len(x), 50)])
    return (1 - chance[:, 0]).cpu().numpy()                    # 1 minus the chance of "good"

# 3. the autoencoder of episode 36: the largest difference on the panel
autoencoder = vision.paint_autoencoder().to(device)
autoencoder.load_state_dict(torch.load("../" + vision.AUTOENCODER_FILE))
autoencoder.eval()

def autoencoder_score(p):
    x = vision.prepare(p).to(device)
    out = []
    with torch.no_grad():
        for i in range(0, len(x), 50):
            difference = F.avg_pool2d((autoencoder(x[i:i + 50]) - x[i:i + 50]).abs(), 3, stride=1, padding=1)[:, 0]
            out.append((difference * vision.panel_mask(x[i:i + 50])).amax(dim=(1, 2)))
    return torch.cat(out).cpu().numpy()

METHODS = {"pixel statistics": statistics_score, "CNN": cnn_score, "autoencoder": autoencoder_score}
scores = {method: {name: fn(sets[name][1]) for name in sets} for method, fn in METHODS.items()}
thresholds = {"pixel statistics": float(np.percentile(scores["pixel statistics"]["still"][normal], 99)),
              "CNN": 0.5,
              "autoencoder": float(np.percentile(scores["autoencoder"]["still"][normal], 99))}
{k: round(v, 3) for k, v in thresholds.items()}
""")
md("""
Each method gives one number for a picture: the higher, the more suspicious. And each has a threshold.
For the two methods that learn from good panels it is set on good panels: 99 of 100 stay below.
The classifier says "bad" when it gives the classes sag and pinhole together more than half.
""")

md("## 2. The result")
code("""
rows = []
for method in METHODS:
    row = {}
    for name, picked in tests.items():
        bad = (sets[name][0]["label"] != "good").to_numpy()[picked]
        alarm = scores[method][name][picked] > thresholds[method]
        row[(name, "false alarms")] = f"{alarm[~bad].sum()} of {(~bad).sum()}"
        row[(name, "found")] = f"{alarm[bad].sum()} of {bad.sum()}"
    rows.append(row)
result = pd.DataFrame(rows, index=list(METHODS))
result.columns = pd.MultiIndex.from_tuples(result.columns)
result
""")
md("""
- **still panels**: all three do the job
- **panels that swing**: the pixel statistics fail; the two networks do not care
- **a new defect**: all three raise the alarm. The table does not show what episode 36 did: the classifier calls the scratch a sag

No method wins every column and every question. Which one is right depends on the line.
""")

md("""
## 3. The threshold

A threshold is a choice, as in episode 30. The ROC curve shows every choice at once.
Here for the hardest mix: still and swinging panels together.
""")
code("""
def together(method):
    values = np.concatenate([scores[method][name][tests[name]] for name in ("still", "swing")])
    bad = np.concatenate([(sets[name][0]["label"] != "good").to_numpy()[tests[name]] for name in ("still", "swing")])
    return bad, values

fig, ax = plt.subplots(figsize=(5.6, 4.3))
for method in METHODS:
    bad, values = together(method)
    false_rate, found_rate, _ = roc_curve(bad, values)
    ax.plot(false_rate, found_rate, label=f"{method}: {roc_auc_score(bad, values):.3f}")
ax.set_xlabel("false alarms / good panels"); ax.set_ylabel("found / bad panels"); ax.set_xlim(-0.02, 0.6); ax.grid(True)
ax.legend(title="area under the curve");
""")
md("""
The two networks hug the top left corner: there is a wide range of thresholds that works.
For the pixel statistics no threshold helps: the good panels that swing score as high as the bad ones.
A threshold can trade one mistake for the other. It cannot repair a score that does not separate.
""")

md("""
## 4. How many labeled pictures?

The classifier learned from 372 labeled pictures, 145 of them bad. In a plant, a bad panel with a label is the expensive part.
We train the same network again with fewer pictures: the first 8, 16 and 40.
""")
code("""
def train_cnn(count, epochs=30, seed=0):
    torch.manual_seed(seed)
    model = vision.paint_cnn().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    x = vision.prepare(pictures[:count]).to(device)
    y = torch.tensor([vision.KINDS.index(k) for k in labels["label"][:count]], device=device)
    for epoch in range(epochs * 372 // count):                   # the same number of training steps for every size
        model.train()
        order = torch.randperm(count, device=device)
        for start in range(0, count, 32):
            batch = order[start:start + 32]
            if len(batch) < 2:
                continue
            moved = torch.stack([torch.roll(x[i], torch.randint(-32, 33, (2,)).tolist(), dims=(1, 2)) for i in batch.tolist()])
            optimizer.zero_grad()
            nn.functional.cross_entropy(model(moved), y[batch]).backward()
            optimizer.step()
    return model

learning = []
for count in (8, 16, 40, 372):
    model = train_cnn(count)
    row = dict(pictures=count, bad=int((labels["label"][:count] != "good").sum()))
    for name in ("still", "swing"):
        picked = tests[name]
        bad = (sets[name][0]["label"] != "good").to_numpy()[picked]
        alarm = cnn_score(sets[name][1][picked], model) > 0.5
        row[name + ": false alarms"], row[name + ": missed"] = int(alarm[~bad].sum()), int((~alarm[bad]).sum())
    learning.append(row)
pd.DataFrame(learning).set_index("pictures")
""")
md("""
With 8 pictures, 3 of them bad, the classifier is useless. With 16 the result is a matter of luck: train it again and it changes.
From about 40 pictures on it works.

That is far fewer than one would expect, and the reason is our pictures: every drawn sag looks like every other.
Real defects vary much more, and a real classifier needs many more examples of each kind.
The pixel statistics and the autoencoder needed no bad panel at all. On the first day of a new product there are
good panels, and no labeled defects: that is often what decides.
""")

md("## 5. How long does one picture take?")
code("""
def milliseconds(fn, repeats=3):
    one = sets["still"][1][:100]
    fn(one)                                                     # the first call warms up
    start = time.time()
    for _ in range(repeats):
        fn(one)
    if device == "cuda":
        torch.cuda.synchronize()
    return round((time.time() - start) / repeats / len(one) * 1000, 2)

pd.Series({method: milliseconds(fn) for method, fn in METHODS.items()}, name="ms per picture")
""")
md("""
All three are far faster than a painted panel moves: time is not what separates them here.

## Which one?

| Question | Pixel statistics | CNN | Autoencoder |
|---|---|---|---|
| needs labeled bad panels | no | yes; here 40 pictures were enough, real defects need far more | no |
| panel held still | works | works | works |
| panel moves | fails | works | works, with the window found in each picture |
| a new kind of defect | alarm | alarm, with a wrong name | alarm |
| names the defect | no | yes | no |
| shows where | yes | with an extra step | yes |
| training | none | a GPU helps | a GPU helps |

A common way through: start with a method that needs only good panels. It runs from the first day and collects
the rejects. When enough of them are labeled, a classifier can name them. And the cheapest improvement of all is
often not a model: hold the panel still, close the cell, keep the lamps the same.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "37_comparing_three_methods.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
