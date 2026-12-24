# 37. Comparing the Three Methods

Pixel statistics, a CNN classifier, an autoencoder. Each had its own episode and its own test. Here
they meet the same pictures, and we ask the questions that decide which one to use on a line.

- three methods, one score and one threshold each
- three sets of test pictures
- the result in one table
- what a threshold can do, and what it cannot
- how many labeled pictures the classifier needs
- which method for which line

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

- needed: the three folders of pictures (`paint`, `paint_swing`, `paint_new`) and the two saved networks, `data/paint_cnn.pt` and `data/paint_autoencoder.pt`, of episodes 32 to 36

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `37_comparing_three_methods.ipynb`

## 3. One score each

| Method | Score of a picture | Threshold |
|---|---|---|
| pixel statistics, episode 33 | the most unusual pixel in a fixed window | 99 of 100 good training panels stay below |
| CNN, episode 35 | 1 minus the chance it gives to "good" | 0.5 |
| autoencoder, episode 36 | the largest difference on the panel | 99 of 100 good training panels stay below |

- a higher score means more suspicious; above the threshold, the panel is set aside
- with one score per method, the same tools work for all three: a table, an ROC curve

## 4. Three sets of pictures

| Set | Pictures | What is in it |
|---|---|---|
| still | 248 | the last pictures of episode 32: good, sag, pinhole |
| swing | 200 | episode 33: the panel moves and turns three times as far |
| new defect | 150 | episode 36: good panels, and panels with a scratch |

- no method was trained on any of these pictures

## 5. The result

| | Still: false alarms | Still: found | Swing: false alarms | Swing: found | New defect: false alarms | New defect: found |
|---|---|---|---|---|---|---|
| pixel statistics | 0 of 138 | 109 of 110 | 78 of 128 | 72 of 72 | 2 of 101 | 49 of 49 |
| CNN | 0 of 138 | 108 of 110 | 0 of 128 | 72 of 72 | 0 of 101 | 48 of 49 |
| autoencoder | 3 of 138 | 110 of 110 | 1 of 128 | 72 of 72 | 1 of 101 | 49 of 49 |

- still panels: all three do the job
- panels that swing: the pixel statistics fail, the two networks do not care
- a new defect: all three raise an alarm; the classifier calls the scratch a sag (episode 36)
- your numbers differ by a few panels: the pictures and the trained networks are not exactly the same on every computer

## 6. The threshold

- the ROC curve of episode 30, for still and swinging panels together
- the two networks hug the top left corner: a wide range of thresholds works
- for the pixel statistics no threshold helps: good panels that swing score as high as bad ones
- a threshold trades one mistake for the other; it cannot repair a score that does not separate

| Area under the curve | |
|---|---|
| pixel statistics | 0.79 |
| CNN | 1.00 |
| autoencoder | 1.00 |

## 7. How many labeled pictures?

| Training pictures | Bad among them | The classifier |
|---|---|---|
| 8 | 3 | useless |
| 16 | 4 | a matter of luck: another training run, another result |
| 40 | 17 | works |
| 372 | 145 | works |

- far fewer than one would expect, and the reason is the pictures: every drawn sag looks like every other
- real defects vary much more; a real classifier needs many more examples of each kind
- the pixel statistics and the autoencoder need no bad panel at all
- on the first day of a new product there are good panels, and no labeled defects

## 8. Which one?

| Question | Pixel statistics | CNN | Autoencoder |
|---|---|---|---|
| needs labeled bad panels | no | yes | no |
| panel held still | works | works | works |
| panel moves | fails | works | works, with the window found in each picture |
| a new kind of defect | alarm | alarm, with a wrong name | alarm |
| names the defect | no | yes | no |
| shows where | yes | with an extra step | yes |
| training | none | a GPU helps | a GPU helps |
| one picture | 0.1 ms | 0.3 ms | 0.5 ms |

- a common way through: start with a method that needs only good panels; it runs from the first day and collects the rejects
- when enough rejects are labeled, a classifier can name them
- the cheapest improvement is often not a model: hold the panel still, close the cell, keep the lamps the same

What this comparison does not show: the pictures are rendered by Isaac Sim and the defects are drawn
shapes. Real paint has texture, reflections and defects of every size. The ranking of methods on a
real line can be different; the questions to ask are the same.

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/37_comparing_three_methods.ipynb`, written by `scripts/make_notebook_37.py`
- `ml/vision.py`
