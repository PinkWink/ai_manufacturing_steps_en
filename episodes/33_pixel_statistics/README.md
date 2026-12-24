# 33. A Baseline with Pixel Statistics

Before a neural network, the simplest thing that could work: a mean and a standard deviation for
every pixel. The method learns from good panels only what a normal picture looks like, and raises
an alarm when a picture leaves that range. It is the bar that the networks of the next episodes
have to clear.

- the normal picture: mean and standard deviation of every pixel
- taking the light out
- a map of how unusual each pixel is
- one score for a picture, and a threshold
- the test: 248 pictures
- the limit: a panel that swings

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed from episode 32: the 620 pictures in `data/images/paint`

## 2. A second set of pictures

```bash
./scripts/plant step 32 --headless --collect 200 --swing 3 --out data/images/paint_swing
```

- 200 more pictures, in a folder of their own; about a minute and a half
- `--swing 3`: the panel moves and turns three times as far as before, up to 12 cm and 7.5 degrees
- this set is not for learning: it is the hard test at the end

## 3. Open the notebook

```bash
./scripts/plant notebook
```

- open `33_pixel_statistics.ipynb`

## 4. The idea

| Control chart, episode 28 | Here |
|---|---|
| one measured value | every pixel of the picture: 65536 values |
| center line and limits from a quiet time | mean and standard deviation from good panels |
| a point outside the limits | a pixel far from its mean |

- the method never sees a bad panel: it only learns what is normal
- that is called anomaly detection

| Split | Pictures | Used for |
|---|---|---|
| the first 60 percent, good panels only | 227 | mean and standard deviation, and the threshold |
| the last 40 percent | 248 | the test |

## 5. Take the light out

```python
def without_light(pictures):
    middle = np.median(pictures[:, 60:200, 90:166], axis=(1, 2))
    return pictures / middle[:, None, None]
```

- a brighter lamp makes every pixel of the panel brighter by the same factor
- dividing a picture by the brightness of its own panel removes that factor

| Standard deviation of a good pixel inside the window | |
|---|---|
| as photographed | about 10 percent |
| without the light | less than 1 percent |

- the normal range is ten times narrower: a small mark now stands out

## 6. How unusual is a pixel, and a picture

```python
def unusual(flat):
    return np.abs(flat - mean) / (std + 0.01)

def score(flat):
    return unusual(flat)[:, ROWS, COLS].max(axis=(1, 2))
```

- `unusual`: the distance of each pixel from its mean, in standard deviations; a picture of the same size, a map
- the `0.01` keeps a pixel that never varies from raising an alarm at the smallest change
- the edge of the panel lights up in every map, because the panel never hangs at exactly the same place
- so only a window is used that is always on the panel: rows 40 to 216, columns 75 to 181
- `score`: the most unusual pixel in the window, one number for a picture
- threshold: 99 of 100 good training panels stay below it; here about 2.3 (it differs a little from run to run: the renderer adds noise)

## 7. The test

| Label | Pictures | Alarms |
|---|---|---|
| good | 138 | 0 |
| pinhole | 58 | 58 |
| sag | 52 | 51 |

- no false alarm, and 109 of 110 bad panels found
- the one it misses has its only mark outside the window
- no training, no GPU, no bad examples

## 8. The limit

| Panels that swing, `paint_swing` | Pictures | Alarms |
|---|---|---|
| good | 128 | 79 |
| pinhole | 37 | 37 |
| sag | 35 | 35 |

- six of ten good panels raise an alarm
- the edge of the panel has moved into the window; to this method an edge in the wrong place is as unusual as a defect
- the method rests on one assumption: a good picture looks the same every time, pixel for pixel

| The baseline | |
|---|---|
| needs | good pictures only |
| gives | a map that shows where the picture is unusual |
| costs | a mean and a standard deviation |
| breaks | when a good picture may look different: position, angle, something new in the window |
| cannot | say what kind of defect it is |

- a real cell answers with mechanics: it holds the panel still, and this method is then hard to beat
- the other answer is a model that learns what a defect looks like, wherever it is: episodes 34 to 36

As in episode 32: the pictures are rendered by Isaac Sim, the defects are drawn shapes. The numbers
of this page describe these pictures, not a real paint line.

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/33_pixel_statistics.ipynb`, written by `scripts/make_notebook_33.py`
- `factory/step32_collect_images.py`: the option `--swing`
