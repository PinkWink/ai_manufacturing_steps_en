# 34. Neural Network Basics

The pixel statistics of episode 33 could not cope with a panel that moves. The models that can are
neural networks. Before we use one on pictures, this episode builds one from its smallest part, on
a problem small enough to draw.

- PyTorch, tensors, and the GPU
- one neuron, trained by hand: forward, loss, backward, step
- a network of layers
- the training curve, and overfitting
- the same code on the GPU

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
./scripts/plant setup
```

- `setup` runs once more: it installs PyTorch, about 3 GB with the libraries for an NVIDIA graphics card
- without an NVIDIA card everything in this episode still runs, on the CPU

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `34_neural_network_basics.ipynb`
- no pictures and no database in this episode: the notebook makes its own data

## 3. The data

- 3000 shots from the Python process model of the plant, `plant/process.py`
- two conditions vary: mold temperature 44 to 76 degC, cooling time 18 to 36 s
- the label: is the part bad?
- good parts come from one region: the mold warm enough, the cooling long enough
- 2000 shots to train, 1000 to test

## 4. One neuron

```
output = sigmoid(w1 * x1 + w2 * x2 + b)
```

| Word | Meaning |
|---|---|
| weight, `w1`, `w2` | how much each input counts |
| bias, `b` | shifts the result |
| sigmoid | squeezes any number into the range 0 to 1 |
| training | finding the weights and the bias for which the outputs fit the labels |

```python
for step in range(300):
    output = x_train @ w + b            # 1. forward
    loss = loss_fn(output, y_train)     # 2. the loss
    loss.backward()                     # 3. backward
    with torch.no_grad():
        w -= 0.5 * w.grad               # 4. a step
        b -= 0.5 * b.grad
        w.grad.zero_(); b.grad.zero_()
```

| Step | What happens | Word |
|---|---|---|
| 1 | compute the outputs from the inputs | forward pass |
| 2 | one number that says how wrong the outputs are | loss |
| 3 | for every weight: in which direction does the loss fall? | backpropagation, gradient |
| 4 | move every weight a little in that direction | gradient descent; `0.5` is the learning rate |

- `requires_grad=True` tells PyTorch to remember how a result was computed from `w`; `backward()` uses that memory
- the loss falls from 0.69 to 0.44, and the neuron is right for 82 of 100 test shots
- its border is a straight line: one neuron can only cut the plane in two

## 5. A network

```python
network = nn.Sequential(nn.Linear(2, 16), nn.ReLU(),
                        nn.Linear(16, 16), nn.ReLU(),
                        nn.Linear(16, 1), nn.Flatten(0))
```

| Part | Meaning |
|---|---|
| `nn.Linear(2, 16)` | a layer of 16 neurons, each with 2 inputs |
| `nn.ReLU()` | sets negative numbers to zero; without it, layers of lines would still be one line |
| `nn.Linear(16, 1)` | one output |
| 337 | the number of weights and biases |

```python
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
for step in range(steps):
    optimizer.zero_grad()
    loss = loss_fn(model(inputs), labels)
    loss.backward()
    optimizer.step()
```

- the same four steps; the optimizer does step 4 for every weight
- the border wraps around the good region: 94 of 100 test shots right
- it cannot get much better: near the border the process model itself rolls dice

## 6. The training curve

| Training loss | Test loss | Meaning |
|---|---|---|
| falls | falls | the network is learning |
| falls | rises | it is memorizing its examples: overfitting |

- a network with 66 thousand weights and only 150 examples: the training loss reaches zero, the test loss rises from 0.4 to 1.4
- its border still looks reasonable, but it answers 0 or 1 everywhere: where it is wrong, it is wrong without any doubt
- the loss counts that, the accuracy does not
- remedy: stop earlier, a smaller network, or more data

## 7. The GPU

```python
model = model.to("cuda")
inputs, labels = x_train.to("cuda"), y_train.to("cuda")
```

| 100 training steps, four million weights | Seconds |
|---|---|
| CPU | 7.8 |
| GPU, RTX 5060 Ti | 0.44 |

- the model and the data have to be in the same place
- for the small network of step 5 the GPU makes no difference; for pictures it will
- your numbers depend on your processor and your graphics card

Where the data of this episode comes from: the shots are made by the Python process model,
`plant/process.py`. Isaac Sim is not running, and there are no sensors.

## 8. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/34_neural_network_basics.ipynb`, written by `scripts/make_notebook_34.py`
- `requirements.txt`: `torch`
