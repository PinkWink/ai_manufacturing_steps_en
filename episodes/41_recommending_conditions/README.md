# 41. Recommending Process Conditions

Until now the models watched the plant. This one makes a proposal: at which conditions should the
molding machine run? Two goals pull against each other, few defects and a short cycle, and a model
helps to find the settings that give the most of both.

- four knobs, two goals
- an experiment: shots at other settings
- a model of the risk of a bad part
- many candidates and their trade-off: the Pareto front
- a recommendation, and a trial run to check it

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Open the notebook

```bash
./scripts/plant notebook
```

- open `41_recommending_conditions.ipynb`
- no database: the notebook asks the Python process model of the molding machine, `plant/process.py`

## 3. Where we stand

| Knob | Nominal | Window of the experiment |
|---|---|---|
| mold temperature | 60 degC | 52 to 68 |
| holding pressure | 55 MPa | 46 to 66 |
| holding time | 8 s | 6 to 10 |
| cooling time | 28 s | 22 to 32 |

- cycle time = 21 fixed seconds + holding time + cooling time: 57 s at the nominal setting
- at the nominal setting about 0.7 percent of the parts are bad: 62.7 good parts per hour
- shorter holding and cooling gives more parts per hour, until the parts get sink marks

## 4. An experiment

- the data of normal production sits at the nominal setting: it cannot tell what happens elsewhere
- 3000 shots, each at a random setting inside the window
- 43 percent of them are bad: an experiment goes where production never would
- in a real plant that is scrap and machine time; planning such experiments well is a craft of its own, design of experiments

## 5. A model of the risk

```python
model = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, random_state=0).fit(trials[KNOBS], trials["bad"])
```

- the forest of episode 30; this time the inputs are settings, the things we can choose
- turning one knob at a time shows what the model learned: the cliffs at a cold mold, low holding pressure, short cooling
- the nominal cooling time stands two seconds away from its cliff: there is room

## 6. Two goals

| Word | Meaning |
|---|---|
| candidate | a setting we could run: 20000 random ones |
| trade-off | to get more of one goal, give up some of the other |
| Pareto front | the candidates for which no other one is both faster and safer |

- there is no single best setting, only a best one for each level of risk we accept
- which risk to accept is not the model's choice: it belongs to the people who know what a bad part costs

## 7. A recommendation, and a check

- accepted: one bad part in a hundred, as predicted; wanted: the shortest cycle

| Setting | Mold | Holding pressure | Holding time | Cooling | Cycle | Bad parts, trial run | Good parts per hour |
|---|---|---|---|---|---|---|---|
| nominal | 60.0 | 55.0 | 8.0 | 28.0 | 57.0 s | 0.69 % | 62.7 |
| the fastest candidate | 60.8 | 59.2 | 6.9 | 26.1 | 54.0 s | 1.28 % | 65.8 |
| the middle of the 50 fastest | 62.0 | 61.7 | 7.0 | 26.6 | 54.6 s | 0.79 % | 65.4 |

- the trial run: 20000 shots at each setting in the process model, not the prediction
- the recommendation is the last row: two and a half seconds per part, about 4 percent more good parts per hour, at nearly the same share of bad parts
- the single fastest candidate was chosen because the model liked it; among 20000 candidates the winner is often one where the model is too hopeful
- never run a recommendation without a trial: the model has only seen 3000 shots

## 8. What this is not

- the "plant" is the Python process model: a few formulas with sharp cliffs. Isaac Sim does not simulate molding
- a real process has more knobs, they interact, and the machine of today is not the machine of next month
- a recommendation goes to a process engineer, not straight to the machine
- the method carries over: experiment, model, trade-off, trial

## 9. Stop

- close the browser tab, then `Ctrl + C` twice in the terminal of the notebook

## Code

- `notebooks/41_recommending_conditions.ipynb`, written by `scripts/make_notebook_41.py`
- `plant/process.py`: `injection_defect_probs()`, `make_shot()`, `expected_defect_rate()`
