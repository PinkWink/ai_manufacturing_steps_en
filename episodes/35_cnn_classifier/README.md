# 35. A CNN Classifier

A network for pictures. A convolutional neural network, CNN, learns from labeled pictures what a sag
and what a pinhole look like, wherever on the panel they are. It is tested on the panels that
defeated the pixel statistics of episode 33: the ones that swing.

- what a convolution is: one small filter, slid over the picture
- a network of convolutions
- training with mini-batches and epochs
- the test, and a table of what was taken for what
- panels that swing
- where the network looks

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed: the pictures of episodes 32 and 33 in `data/images/paint` and `data/images/paint_swing`, and PyTorch from episode 34

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `35_cnn_classifier.ipynb`

## 3. Supervised, this time

| | Pixel statistics, episode 33 | CNN, this episode |
|---|---|---|
| learns from | 227 good pictures | 372 pictures with their labels |
| bad examples | none | 67 sags, 78 pinholes |
| answer | unusual or not | good, sag or pinhole |

- the same pictures and the same split: the first 60 percent to train, the last 248 pictures to test
- the light is taken out as in episode 33: each picture is divided by the brightness in its middle; `prepare()` in `ml/vision.py`

## 4. A convolution

```python
dot = torch.full((5, 5), 1 / 16)
dot[1:4, 1:4] = -1 / 9
answer = nn.functional.conv2d(picture, dot[None, None], padding=2)
```

| Word | Meaning |
|---|---|
| filter, or kernel | a tiny picture of weights, here 5 x 5 |
| convolution | slide the filter over the picture; at each position: how well does the picture fit the filter here? |
| feature map | the result: a picture of answers |

- this filter, written by hand, answers to a dark dot on a brighter surround: it finds every pinhole
- the same 25 weights are used at every position: a dot is found wherever it is
- a CNN learns its filters, with the four steps of episode 34

## 5. The network

```python
def block(inputs, filters):
    return [nn.Conv2d(inputs, filters, kernel_size=3, padding=1),
            nn.BatchNorm2d(filters),
            nn.ReLU(),
            nn.MaxPool2d(2)]

nn.Sequential(*block(1, 16), *block(16, 32), *block(32, 64),
              nn.Conv2d(64, 64, kernel_size=3, padding=1), nn.ReLU(),
              nn.AdaptiveMaxPool2d(1), nn.Flatten(),
              nn.Linear(64, 3))
```

| Layer | What it does |
|---|---|
| `Conv2d(1, 16, 3)` | 16 learned filters of 3 x 3 on the gray picture |
| `BatchNorm2d` | keeps the numbers between the layers in a good range; without it this network does not start to learn |
| `MaxPool2d(2)` | half the size: of every 2 x 2 answers, keep the strongest |
| three blocks | 256 → 128 → 64 → 32 pixels, with 16, 32, 64 filters: later filters see larger shapes |
| `AdaptiveMaxPool2d(1)` | for each of the 64 last filters: its strongest answer, anywhere in the picture |
| `Linear(64, 3)` | three scores: good, sag, pinhole; the highest wins |

- about 60 thousand weights; one fully connected layer of 64 neurons on these pictures would need four million
- "its strongest answer, anywhere" is why the place of a defect does not matter

## 6. Training

| Word | Meaning | Here |
|---|---|---|
| mini-batch | the pictures of one training step | 32 |
| epoch | once through all training pictures | 12 steps |
| `CrossEntropyLoss` | the loss for more than two classes | |

- 30 epochs, about a quarter of a minute on the GPU; on a CPU a few minutes
- both losses fall together

```python
def moved(batch, most=32):
    out = torch.empty_like(batch)
    for i in range(len(batch)):
        down, right = torch.randint(-most, most + 1, (2,)).tolist()
        out[i] = torch.roll(batch[i], (down, right), dims=(1, 2))
    return out
```

- before each training step every picture is shifted by a random number of pixels, up to 32
- the network never sees the same picture twice, and cannot learn where a panel hangs
- changing training pictures in ways that do not change the label is called data augmentation
- without it the network works most of the time; in one of six training runs it called 9 swinging good panels bad

## 7. The test

| Really | Says good | Says sag | Says pinhole |
|---|---|---|---|
| good | 138 | 0 | 0 |
| sag | 1 | 51 | 0 |
| pinhole | 0 | 0 | 58 |

- rows: what the panel is; columns: what the network says; the diagonal is right
- such a table is called a confusion matrix
- training on a GPU is not exactly repeatable: one sag more or less can be missed on your computer

## 8. Panels that swing

| Really | Says good | Says sag | Says pinhole |
|---|---|---|---|
| good | 128 | 0 | 0 |
| sag | 1 | 34 | 0 |
| pinhole | 0 | 0 | 37 |

- the pixel statistics raised an alarm for 79 of these 128 good panels; the network for none, or for one, depending on the training run
- it has not seen these pictures
- a convolution answers to a stripe or a dot at any position, and in training the panel was at a new place in every step

## 9. Where does it look?

- the last layer can be applied at each of the 32 x 32 last positions instead of only at the strongest one
- the result is a map: which places speak for "sag" or "pinhole"
- for a bad panel the map lights up at the marks; for a good panel it stays dark
- a cheap check that the network learned the defect, and not something that happened to come with it

## 10. The price

| | Pixel statistics | CNN |
|---|---|---|
| still panels | 0 false alarms, 109 of 110 found | 0 false alarms, 109 of 110 found |
| swinging panels | 79 false alarms on 128 good panels | 0 or 1 false alarms, 71 or 72 of 72 found |
| says which defect | no | yes |
| needs bad examples | no | yes, with labels |
| a defect it never saw | raises an alarm | has no class for it |

- a classifier knows only the defects it was shown
- in a real plant bad examples are rare, and somebody has to label them
- episode 36 goes back to learning from good panels only, with a network

The trained network is saved as `data/paint_cnn.pt` for the next episodes.

As in episode 32: the pictures are rendered by Isaac Sim, the defects are drawn shapes. These
numbers describe these pictures, not a real paint line.

## 11. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `ml/vision.py`: `load()`, `prepare()`, `paint_cnn()`
- `notebooks/35_cnn_classifier.ipynb`, written by `scripts/make_notebook_35.py`
- `tests/test_vision.py`
