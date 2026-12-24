# 25. Mobile Robot Faults

The third kind of fault is on the shop floor itself. Something stands on the path of the robot, its
map does not agree with the map of the fleet control, and for a while it has no radio. We let all
three happen, keep a logbook of the VDA 5050 messages, and read the story from the logbook.

- a logbook: every VDA 5050 message as one line of JSON
- the robot is blocked: `fieldViolation`, and an order that takes too long
- orders are rejected: `NO_ROUTE_TO_TARGET`, again and again
- the connection is lost: `CONNECTION_BROKEN`, and a robot that drives on

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line with a robot that has faults

```bash
./scripts/plant up mqtt
./scripts/plant step 25
```

- the line, the stations and the robot of episode 20; set the speed to `x5`
- a full pallet is replaced by itself in this step: today is about the robot

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
rm -f data/fleet_log.jsonl
./scripts/plant vda log &
./scripts/plant fleet
```

- `vda log` writes every message of `vda5050/v3/#` into `data/fleet_log.jsonl`; `&` runs it in the background
- the logbook appends to its file, so remove the file of an earlier run first
- `fleet` is the fleet control program of episode 20

| Fault | When, in plant time after the start | What happens |
|---|---|---|
| a pallet stands on the path | from 7 min on, the next time the robot drives, for 90 s | the robot stands on its edge |
| the edge `N3 -> N4` is missing in the map of the robot | from 15 min on, for 7 min | orders over that edge are rejected |
| no radio | from 28 min 20 s on, for 2 min | the robot loses its connection, and drives on |

- the terminal of Isaac Sim prints `fault on : ...` and `fault off: ...`
- after the first fault, set the speed to `x10`; the three faults take about 31 minutes of plant time

What is real here and what is not:

| | |
|---|---|
| the pallet on the path | a box that is drawn in front of the robot; the robot stops because a flag is set in its Python model. No scanner of Isaac Sim detects the box |
| `safetyState.fieldViolation` | the field of VDA 5050 for a violated protective field; here it repeats that flag |
| the missing edge | removed from a Python list, the map of the robot |
| the lost connection | the socket of the robot's MQTT client is closed by our code; the broker and the network are not touched |
| the robot | the Python model of episode 17, as before |

## 3. Watch the three faults

| In Isaac Sim | In the terminal of the fleet control |
|---|---|
| a red crate appears in front of the robot; it stands for 90 seconds of plant time | nothing: the order just takes longer |
| the robot stays at Park while totes pile up at Pick | `TR-0007 rejected: NO_ROUTE_TO_TARGET`, every ten seconds |
| the robot drives as always | `MR-01 is CONNECTION_BROKEN: no orders`, later `MR-01 is ONLINE` |

- the fleet control waits ten seconds after a rejected order before it tries again
- when the last fault is over, stop the fleet control with `Ctrl + C`, and the logbook with `kill %1`

## 4. Read the logbook

```bash
./scripts/plant notebook
```

- open `25_mobile_robot_faults.ipynb`

```python
log = pd.read_json("../data/fleet_log.jsonl", lines=True)
states = log[log["topic"] == "state"].copy()
states["left"] = states["nodeStates"].str.len()
states["blocked"] = states["safetyState"].str["fieldViolation"]
states["error"] = states["errors"].apply(lambda errors: errors[-1]["errorType"] if errors else "")
```

- `lines=True`: one JSON object per line
- a state message has lists and objects inside; `.str.len()` and `.str["..."]` pull single things out of them

## 5. An order that took too long

```python
active = states[states["orderId"] != ""]
orders = pd.DataFrame({"start": active.groupby("orderId")["received"].min(),
                       "end": active[active["left"] == 0].groupby("orderId")["received"].min()})
orders["seconds"] = (orders["end"] - orders["start"]).dt.total_seconds()
```

- the time from the first state of an order to the first state with no node left
- two orders take more than twice as long as the others
- in the first one, a state says `blocked` true, `driving` false, with nodes left and no action running: the robot stood
- the fleet control did nothing wrong, and nothing was rejected; only the duration shows it

## 6. Orders that never started

```python
sent = log[log["topic"] == "order"][["received", "orderId"]]
rejected = sent[~sent["orderId"].isin(set(states["orderId"]))]
```

- an order the robot took shows up in a state; four orders never do
- the state says why, in `errors`: `NO_ROUTE_TO_TARGET`
- the robot and the fleet control must have the same map; here they did not, for seven minutes

## 7. Minutes without a word

```python
log[log["topic"] == "connection"][["received", "connectionState", "headerId"]]
```

| `connectionState` | Said by |
|---|---|
| `ONLINE` | the robot |
| `CONNECTION_BROKEN` | the broker: the last will of episode 18 |
| `ONLINE` | the robot, when it is back |

- the second long order is the one that was running when the connection broke
- the last state before the gap has three nodes left; the first state after it has none, and both actions are finished
- the robot kept its order and drove on, as VDA 5050 asks; the fleet control was blind for that time

| Fault | In the logbook | Found by |
|---|---|---|
| blocked | `fieldViolation` true, standing on an edge with nodes left | the duration of each order |
| rejected orders | an order with no state; `errors` in the state | orders sent against orders taken |
| lost connection | `CONNECTION_BROKEN`; a jump in the progress | the topic `connection` |

## 8. Stop

- close the browser tab, `Ctrl + C` twice in the terminal of the notebook
- close the Isaac Sim window
- `./scripts/plant down`

## Code

- `factory/step25_robot_faults.py`: this step
- `fleet/robot_faults.py`: `RobotFault`, `ROBOT_FAULTS`, `FaultyTransport`, `FaultyClient`, `RobotFaults`
- `fleet/logbook.py`: the command `./scripts/plant vda log`
- `fleet/dispatch.py`: after a rejected order the fleet control waits `RETRY_S`, ten seconds
- `notebooks/25_mobile_robot_faults.ipynb`, written by `scripts/make_notebook_25.py`
- `tests/test_fleet.py`

Episode 23-1 reads the fault code.
