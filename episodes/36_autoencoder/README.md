# 36. An Autoencoder

The classifier of episode 35 needed bad examples with labels, and knows only the defects it was
shown. An autoencoder goes back to learning from good panels only. It learns to rebuild a picture
of good paint; what it cannot rebuild is unusual.

- encoder, code, decoder
- training without labels, on small pieces of good panels
- the difference between a picture and its rebuilt version
- a window that is found in each picture
- the test: still panels, swinging panels, and a defect nobody has seen

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed: the pictures of episodes 32 and 33, PyTorch, and the saved network of episode 35, `data/paint_cnn.pt`

## 2. A third set of pictures

```bash
./scripts/plant step 32 --headless --collect 150 --defects scratch --out data/images/paint_new
```

- 150 pictures: good panels, and panels with a scratch; about a minute
- a scratch is one or two thin dark lines at any angle
- no model of this course has seen a scratch

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `36_autoencoder.ipynb`

## 4. The autoencoder

| Part | What it does |
|---|---|
| encoder | three convolutions that each halve the picture: 256 → 128 → 64 → 32 |
| code | 8 numbers for every 8 x 8 pixels |
| decoder | builds a picture of the full size from the code |
| target | the input itself |

- 64 pixels have to pass through 8 numbers: the bottleneck
- enough for smooth paint, an edge, a gradient of light; not enough for a dot of three pixels
- trained on good panels, the network learns to rebuild good paint, and only that
- no label is used: unsupervised learning

## 5. Training on pieces

```python
def pieces(count=32, size=64):
    which = normal[torch.randint(len(normal), (count,), device=device)].tolist()
    top, left = torch.randint(0, 256 - size + 1, (2, count)).tolist()
    return torch.stack([x[i, :, r:r + size, c:c + size] for i, r, c in zip(which, top, left)])

loss = (model(batch) - batch).abs().mean()
```

- 227 good pictures are few; pieces of 64 x 64 pixels at random places give 32 new examples for every step
- the loss: how far is the rebuilt piece from the piece itself?
- 5000 steps, a few seconds on the GPU
- a network made only of convolutions works on a picture of any size: trained on pieces, used on whole pictures

## 6. The difference

| Column | |
|---|---|
| the picture | as the camera took it, light taken out |
| rebuilt | what the autoencoder gives back: a panel without marks, or with weaker ones |
| the difference | where the two disagree: the marks, and the edge of the panel |

- a sharp edge does not pass through the bottleneck either: the edge of the panel always shows in the difference

## 7. Where is the panel?

- `panel_mask()` in `ml/vision.py`: the pixels about as bright as the middle of the picture, small holes closed, and 17 pixels away from the edge
- found in each picture, so it follows a panel that swings
- the pixel statistics of episode 33 failed for the lack of exactly this
- the price: a strip of about 10 cm along the edge is not inspected

## 8. The test

- score: the largest difference on the panel
- threshold: 99 of 100 good training panels stay below it

| Still panels | Pictures | Alarms |
|---|---|---|
| good | 138 | 3 |
| pinhole | 58 | 58 |
| sag | 52 | 52 |

| Swinging panels | Pictures | Alarms |
|---|---|---|
| good | 128 | 1 |
| pinhole | 37 | 37 |
| sag | 35 | 35 |

- it never saw a sag or a pinhole
- a few false alarms belong to the method: the threshold lets one good panel in a hundred through by design
- your numbers differ by a few panels: training on a GPU is not exactly repeatable

## 9. A defect nobody has seen

| 49 panels with a scratch | |
|---|---|
| autoencoder | 49 alarms |
| CNN of episode 35 | 48 alarms: 45 times "sag", 3 times "pinhole" |

- the autoencoder: a scratch is not good paint
- the classifier raises an alarm too, but it has to choose one of the names it knows
- somebody who sorts the rejects by that name looks for the wrong cause

## 10. An honest remark

| The autoencoder | |
|---|---|
| learns from | good pictures only |
| finds | whatever does not look like good paint, also a new kind of defect |
| copes with | a panel that swings |
| cannot | name the defect; inspect the strip along the edge |
| needs | a threshold |

- on this plain gray paint a much simpler rule gives nearly the same map: compare each pixel with the average of its neighbors
- the autoencoder is a learned version of "what should be here"; that pays off when a good surface is not plain: a texture, a seam, a printed mark
- our panels have none of these, and we say so rather than claim more than the pictures show

As in episode 32: the pictures are rendered by Isaac Sim, the defects are drawn shapes. These
numbers describe these pictures, not a real paint line.

## 11. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `ml/vision.py`: `paint_autoencoder()`, `panel_mask()`
- `notebooks/36_autoencoder.ipynb`, written by `scripts/make_notebook_36.py`
- `factory/paint_inspection.py`, `factory/step32_collect_images.py`: the scratch, and the option `--defects`
