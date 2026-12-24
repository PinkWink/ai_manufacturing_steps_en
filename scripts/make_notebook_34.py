"""Write notebooks/34_neural_network_basics.ipynb (the notebook of episode 34) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 34. Neural Network Basics

What is inside a neural network, and what does "training" do? We build one from its smallest part,
on a problem small enough to draw: two conditions of a shot, and whether the part is good.

1. PyTorch and the GPU
2. the data: two conditions, good or bad
3. one neuron, trained by hand
4. a network
5. the training curve
6. the same on the GPU
""")

md("## 1. PyTorch and the GPU")
code("""
import time
import numpy as np
import matplotlib.pyplot as plt
import torch
from torch import nn

device = "cuda" if torch.cuda.is_available() else "cpu"
torch.__version__, device, torch.cuda.get_device_name(0) if device == "cuda" else "no GPU: everything below also runs on the CPU"
""")
md("""
PyTorch computes with **tensors**: arrays, like those of NumPy, that can live on the graphics card
and that remember how they were computed. Both properties are what a neural network needs.
""")

md("""
## 2. The data

3000 shots from the process model of the plant. Only two conditions vary, over a wide range:
the mold temperature and the cooling time. The label: is the part bad?
""")
code("""
import sys
sys.path.insert(0, "..")
from plant import process as pm

rng = np.random.default_rng(34)
count = 3000
mold, cooling = rng.uniform(44, 76, count), rng.uniform(18, 36, count)
bad = np.zeros(count, dtype=np.float32)
for i in range(count):
    conditions = dict(pm.INJ_NOMINAL, mold_temp_c=mold[i], cooling_time_s=cooling[i])
    chance = {k: float(p) for k, p in pm.injection_defect_probs(**conditions).items()}
    bad[i] = pm.sample_defect(chance, rng) != "none"

def picture(ax, title):
    ax.scatter(mold[2000::2], cooling[2000::2], c=bad[2000::2], cmap="RdYlGn_r", s=6)
    ax.set_xlabel("mold temperature (degC)"); ax.set_ylabel("cooling time (s)"); ax.set_title(title)

fig, ax = plt.subplots(figsize=(5.2, 4))
picture(ax, "green: good   red: bad")
""")
md("""
Good parts come from one region: the mold warm enough and the cooling long enough.
A model for this data has to draw the border of that region.
""")
code("""
x = torch.tensor(np.column_stack([(mold - 60) / 10, (cooling - 27) / 5]), dtype=torch.float32)     # both inputs around 0, about -2 to 2
y = torch.tensor(bad)
x_train, y_train, x_test, y_test = x[:2000], y[:2000], x[2000:], y[2000:]
x_train.shape, x_test.shape, round(float(y.mean()), 2)
""")

md("""
## 3. One neuron

A neuron multiplies each input by a **weight**, adds a **bias**, and squeezes the sum into a number between 0 and 1:

`output = sigmoid(w1 * x1 + w2 * x2 + b)`

Training means: find the three numbers `w1`, `w2`, `b` for which the outputs fit the labels. Four steps, again and again.
""")
code("""
w = torch.zeros(2, requires_grad=True)          # requires_grad: PyTorch keeps track of what is computed from w
b = torch.zeros(1, requires_grad=True)
loss_fn = nn.BCEWithLogitsLoss()                # the loss for yes or no: small when the output fits the label
history = []
for step in range(300):
    output = x_train @ w + b                    # 1. forward: compute the outputs
    loss = loss_fn(output, y_train)             # 2. the loss: one number that says how wrong they are
    loss.backward()                             # 3. backward: for each weight, in which direction does the loss fall?
    with torch.no_grad():
        w -= 0.5 * w.grad                       # 4. a small step in that direction
        b -= 0.5 * b.grad
        w.grad.zero_(); b.grad.zero_()
    history.append(loss.item())

w.detach(), b.detach(), round(history[0], 3), round(history[-1], 3)
""")
md("""
- `loss.backward()` is **backpropagation**: PyTorch goes backward through the computation and finds the slope of the loss for every weight, the **gradient**
- stepping against the gradient is **gradient descent**; the `0.5` is the **learning rate**
""")
code("""
grid = np.stack(np.meshgrid(np.linspace(44, 76, 200), np.linspace(18, 36, 200)), -1).reshape(-1, 2)
grid_x = torch.tensor(np.column_stack([(grid[:, 0] - 60) / 10, (grid[:, 1] - 27) / 5]), dtype=torch.float32)

def border(ax, model, title):
    with torch.no_grad():
        risk = torch.sigmoid(model(grid_x.to(next(iter(model.parameters())).device if hasattr(model, "parameters") else "cpu"))).cpu().numpy()
    ax.contourf(grid[:, 0].reshape(200, 200), grid[:, 1].reshape(200, 200), risk.reshape(200, 200),
                levels=[0, 0.25, 0.5, 0.75, 1], cmap="RdYlGn_r", alpha=0.5)
    picture(ax, title)

def accuracy(model):
    with torch.no_grad():
        return round(float(((model(x_test) > 0) == (y_test > 0.5)).float().mean()), 3)

neuron = lambda inputs: inputs @ w + b
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
a1.plot(history); a1.set_xlabel("step"); a1.set_ylabel("loss"); a1.grid(True); a1.set_title("the loss falls")
border(a2, neuron, "what one neuron learned")
accuracy(neuron)
""")
md("""
The loss falls, and the neuron is right for about 82 of 100 shots. But look at its border: a straight line.
One neuron can only cut the plane in two. The good region has corners.
""")

md("""
## 4. A network

Many neurons in layers. Each neuron of the first layer draws its own line; the next layer combines them.
Between the layers stands `ReLU`, which sets negative numbers to zero: without it, layers of lines would still be one line.
""")
code("""
torch.manual_seed(0)
network = nn.Sequential(nn.Linear(2, 16), nn.ReLU(),
                        nn.Linear(16, 16), nn.ReLU(),
                        nn.Linear(16, 1), nn.Flatten(0))
sum(p.numel() for p in network.parameters())
""")
code("""
def train(model, inputs, labels, steps, learning_rate=0.01):
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)      # does step 4 for every weight
    curve = []
    for step in range(steps):
        optimizer.zero_grad()
        loss = loss_fn(model(inputs), labels)
        loss.backward()
        optimizer.step()
        if step % 20 == 0:
            with torch.no_grad():
                curve.append((step, loss.item(), loss_fn(model(x_test.to(inputs.device)), y_test.to(inputs.device)).item()))
    return np.array(curve)

curve = train(network, x_train, y_train, steps=1500)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
a1.plot(curve[:, 0], curve[:, 1], label="training data"); a1.plot(curve[:, 0], curve[:, 2], label="test data")
a1.set_xlabel("step"); a1.set_ylabel("loss"); a1.legend(); a1.grid(True)
border(a2, network, "what the network learned")
accuracy(network)
""")
md("""
The same four steps, now for 337 weights, and the border wraps around the good region: 94 of 100 right.
It cannot get much better: near the border the process itself is a matter of chance.
""")

md("""
## 5. The training curve

The two lines of the chart are the most useful picture in machine learning. What happens with a much bigger
network and only 150 examples?
""")
code("""
torch.manual_seed(0)
big = nn.Sequential(nn.Linear(2, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(), nn.Linear(256, 1), nn.Flatten(0))
big_curve = train(big, x_train[:150], y_train[:150], steps=3000)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
a1.plot(big_curve[:, 0], big_curve[:, 1], label="training data"); a1.plot(big_curve[:, 0], big_curve[:, 2], label="test data")
a1.set_xlabel("step"); a1.set_ylabel("loss"); a1.legend(); a1.grid(True)
border(a2, big, "66 thousand weights, 150 examples")
sum(p.numel() for p in big.parameters()), accuracy(big)
""")
md("""
The training loss falls to zero: the network knows its 150 examples by heart. The test loss rises all the while.
That is **overfitting**, the same as the deep tree of episode 29, and the curve shows the moment it starts.

Its border still looks reasonable. What went wrong is its confidence: it now answers 0 or 1 everywhere,
and where it is wrong, it is wrong without any doubt. The loss counts that; the accuracy does not.

- training loss and test loss fall together: the network is learning
- training loss falls, test loss rises: it is memorizing. Stop, or get more data
""")

md("## 6. The same on the GPU")
code("""
def seconds(where, steps=100):
    torch.manual_seed(0)
    model = nn.Sequential(nn.Linear(2, 2048), nn.ReLU(), nn.Linear(2048, 2048), nn.ReLU(), nn.Linear(2048, 1), nn.Flatten(0)).to(where)
    inputs, labels = x_train.to(where), y_train.to(where)           # the data has to be where the model is
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    start = time.time()
    for step in range(steps):
        optimizer.zero_grad()
        loss_fn(model(inputs), labels).backward()
        optimizer.step()
    if where == "cuda":
        torch.cuda.synchronize()                                    # wait until the graphics card has finished
    return round(time.time() - start, 2)

if device == "cuda":
    seconds("cuda")                                                 # the first call also loads the GPU libraries
{where: seconds(where) for where in dict.fromkeys(["cpu", device])}
""")
md("""
A network with four million weights, 100 training steps. The code is the same; `.to("cuda")` moves the model and the data.
For our small network the GPU makes no difference. For pictures it will.

**Next.** A picture of the paint cell has 65536 inputs, and a defect can be anywhere in it.
A network of this kind would need a weight for every pixel in every place. Episode 35 shows a layer that does not: convolution.
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "34_neural_network_basics.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")
