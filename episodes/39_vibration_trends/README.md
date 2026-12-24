# 39. Vibration and Degradation Trends

Part 9 is about machines that wear out. The hydraulic unit of episode 5 has a pump, the pump has a
bearing, and long before a bearing fails its vibration changes. This episode reads that change:
from half a second of signal to a trend over a whole life.

- half a second of vibration, from a new and from a worn pump
- four numbers for a window: RMS, peak, crest factor, kurtosis
- the same signal by frequency
- a whole life of a pump, and a trend
- which feature raises its hand first
- three pumps, three lives

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `39_vibration_trends.ipynb`
- no database and no pictures: the notebook asks the Python model of the pump for its vibration

## 3. Where the vibration comes from

- `PumpUnit.window()` in `plant/process.py`: 1024 values of acceleration, 2000 per second, about half a second

| Part of the signal | What it stands for |
|---|---|
| a sine at 24.7 Hz, and a weaker one at twice that | the shaft, 1480 turns per minute |
| a short ring at 620 Hz, 88.3 times per second | a ball rolls over a flaw in the outer ring; the housing rings like a bell |
| noise | everything else |

- as the bearing wears, the rings get stronger; in the last fifth of the life they grow fast
- Isaac Sim does not simulate vibration: this is a Python formula, and no real bearing was measured

## 4. Features

```python
def features(x):
    x = x - x.mean()
    rms = np.sqrt((x ** 2).mean())
    peak = np.abs(x).max()
    crest = peak / rms
    kurtosis = (x ** 4).mean() / (x ** 2).mean() ** 2
    return dict(rms=rms, peak=peak, crest=crest, kurtosis=kurtosis)
```

| Feature | Question | New pump | After 1400 hours |
|---|---|---|---|
| `rms` | how strong is the vibration? | 0.24 g | 0.43 g |
| `peak` | what is the highest value? | 0.66 g | 1.63 g |
| `crest` | how much does the highest value stand out? | 2.7 | 3.8 |
| `kurtosis` | how spiky is the signal? | 2.1 | 3.9 |

- a feature is one number that describes a window; a plant stores features, not raw signals
- kurtosis: 1.5 for a pure sine, about 3 for noise, higher when there are sharp spikes
- a few sharp knocks change the shape of a signal long before they add much to its strength

## 5. By frequency

- the Fourier transform sorts a signal by frequency: `np.fft.rfft`
- both pumps: the peak of the shaft at 24.7 Hz and its double
- the worn pump: a hump around 620 Hz, with teeth 88 Hz apart
- the frequency tells which part is knocking: every bearing has its own numbers, computed from its geometry and the shaft speed

## 6. A whole life

- one window every 5 hours, from the first hour to the last, with a load that changes all the time
- for 1200 hours nothing happens; then within 300 hours everything rises
- with more friction the oil temperature and the motor current rise too
- single windows jump around with the load; the median of five in a row is a trend

## 7. Who raises a hand first?

- limits as in episode 28: mean plus three standard deviations of the first 300 hours

| Feature | First alarm | Hours before the end |
|---|---|---|
| `kurtosis` | 1295 h | 205 |
| `oil_temp_c` | 1325 h | 175 |
| `crest` | 1330 h | 170 |
| `peak` | 1335 h | 165 |
| `rms` | 1375 h | 125 |
| `motor_current_a` | 1410 h | 90 |

- the shape of the signal warns first, the strength 80 hours later, the motor current last
- 200 hours is more than a week of production: time to order a bearing and plan the stop

## 8. Three pumps

| Pump | Lived | "New bearing every 1000 hours" |
|---|---|---|
| 1 | 1500 h | 500 hours too early |
| 2 | 1100 h | in time, by a hair |
| 3 | 1900 h | 900 hours too early |

- the curves have the same shape, at different times
- maintenance by the calendar wastes good parts, or comes too late
- maintenance by condition looks at the machine: episode 40 turns the curves into hours that are left

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/39_vibration_trends.ipynb`, written by `scripts/make_notebook_39.py`
- `plant/process.py`: `PumpUnit`, `vib_features()`
