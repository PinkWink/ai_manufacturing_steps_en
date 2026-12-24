# 19. Orders and State

In episode 18 the robot reported its state, but it still decided by itself when to drive. Now it
waits. It drives when an order arrives, and its state says how far it has come.

- an order: nodes, edges and actions in one sequence
- send an order by hand and watch the state
- orders the robot rejects
- cancel an order
- base and horizon

VDA 5050 version 3.0.1, as in episode 18.

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line with a robot that waits

```bash
./scripts/plant up mqtt
./scripts/plant step 19
```

- set the speed to `x5`
- in the terminal: `VDA 5050 3.0.1: waiting for orders on vda5050/v3/PinkLAB/MR-01/order`
- later: `a tote is full: 1 waiting at Pick` — and the robot stays at `Park`
- the button `Call the robot now` of episode 17 does nothing in this step

## 3. An order

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant vda order T1 N6 N2 N1:pick N2 N3 N4 N5:drop N6 --show
```

```
vda5050/v3/PinkLAB/MR-01/order
  headerId 0   version "3.0.1"   manufacturer "PinkLAB"   serialNumber "MR-01"
  orderId "T1"   orderUpdateId 0
  sequenceId
     0  node N6       released true
     1    edge N6-N2    released true
     2  node N2       released true
     3    edge N2-N1    released true
     4  node N1       released true   actions: pick (HARD)
     5    edge N1-N2    released true
     6  node N2       released true
     7    edge N2-N3    released true
     8  node N3       released true
     9    edge N3-N4    released true
    10  node N4       released true
    11    edge N4-N5    released true
    12  node N5       released true   actions: drop (HARD)
    13    edge N5-N6    released true
    14  node N6       released true
```

- `--show` prints the order as a short table and does not send it; `--json` prints the whole message
- the command builds the order from an `orderId` and a list of nodes; `N1:pick` puts the action `pick` on that node

| Part | Meaning |
|---|---|
| `orderId` | the name of this order; the state of the robot repeats it |
| `orderUpdateId` | 0 for a new order; counts up when the order is extended |
| `nodes`, `edges` | two lists in the message; one `sequenceId` runs through both |
| `sequenceId` | nodes are even, edges are odd: edge 3 connects node 2 and node 4 |
| `released` | the robot may drive this node or edge |
| `actions` | what the robot does on a node; here `pick` or `drop` |
| `blockingType` `HARD` | the robot stands still, and does nothing else, while the action runs |

- the order says where to drive, node by node: the fleet control plans the route, the robot follows it
- `N2` is in the order twice: the `sequenceId` tells the two visits apart
- the first node is where the robot stands: it counts as reached at once

## 4. Send it and watch

```bash
./scripts/plant vda &
./scripts/plant vda order T1 N6 N2 N1:pick N2 N3 N4 N5:drop N6
```

```
09:32:09  MR-01/order      #0   T1  update 0  N6 N2 N1:pick N2 N3 N4 N5:drop N6
09:32:09  MR-01/state      #2   T1  N6 left 7  driving   empty   pick WAITING, drop WAITING
09:32:11  MR-01/state      #3   T1  N2 left 6  driving   empty   pick WAITING, drop WAITING
09:32:12  MR-01/state      #4   T1  N1 left 5  standing  empty   pick RUNNING, drop WAITING
09:32:13  MR-01/state      #5   T1  N1 left 5  driving   loaded  pick FINISHED, drop WAITING
09:32:13  MR-01/state      #6   T1  N2 left 4  driving   loaded  pick FINISHED, drop WAITING
09:32:14  MR-01/state      #7   T1  N3 left 3  driving   loaded  pick FINISHED, drop WAITING
09:32:18  MR-01/state      #8   T1  N4 left 2  driving   loaded  pick FINISHED, drop WAITING
09:32:18  MR-01/state      #9   T1  N5 left 1  standing  loaded  pick FINISHED, drop RUNNING
09:32:19  MR-01/state      #10  T1  N5 left 1  driving   empty   pick FINISHED, drop FINISHED
09:32:22  MR-01/state      #11  T1  N6 left 0  standing  empty   pick FINISHED, drop FINISHED
T1: finished
```

- `&` runs the watcher of episode 18 in the background: the terminal stays free for commands
- wait until a tote is full, then send the order
- the command sends the order and then reads the state until the robot has ended the order: `T1: finished`
- with an order, a state line shows: the `orderId`, the last node, how many nodes are left, driving or standing, loaded or empty, and the actions

| In the state message | Meaning |
|---|---|
| `orderId`, `orderUpdateId` | the order the robot works on; kept after the order is finished |
| `lastNodeId`, `lastNodeSequenceId` | the last node it reached |
| `nodeStates`, `edgeStates` | the nodes and edges still ahead; a node is removed when the robot reaches it |
| `actionStates` | one entry for each action of the order, with its `actionStatus` |

| `actionStatus` | Meaning |
|---|---|
| `WAITING` | the robot has not reached the node of this action yet |
| `RUNNING` | the action runs |
| `FINISHED` | done |
| `FAILED` | not done: e.g. `pick` with no tote there, or the order was canceled |

- the robot is idle when `nodeStates` and `edgeStates` are empty and every action is `FINISHED` or `FAILED`
- only an idle robot takes a new order
- the fleet control gets no answer to an order: it reads the state

The standard has three more values: `INITIALIZING`, `PAUSED` and `RETRIABLE`. This robot does not use them.

## 5. Orders the robot rejects

```bash
./scripts/plant vda order T2 N6 N5
```

```
09:33:40  MR-01/order      #1   T2  update 0  N6 N5
09:33:40  MR-01/state      #12  T1  N6 left 0  standing  empty   pick FINISHED, drop FINISHED
                                error: WARNING NO_ROUTE_TO_TARGET
T2: rejected: NO_ROUTE_TO_TARGET
```

- there is no edge from `N6` to `N5`: the path is one-way there
- the robot keeps the `orderId` `T1` and adds an entry to `errors`
- the error stays in the state until the robot accepts a new order

| `errorType` | The order |
|---|---|
| `VALIDATION_FAILURE` | has missing fields, or its nodes and edges do not form one sequence |
| `START_NODE_OUT_OF_RANGE` | does not start where the robot stands |
| `NO_ROUTE_TO_TARGET` | uses an edge that does not exist |
| `INVALID_ORDER_ACTION` | has an action the robot cannot do |
| `OTHER_ORDER_ACTIVE` | arrives while another order is still running |
| `OUTDATED_ORDER_UPDATE`, `SAME_ORDER_UPDATE_ID` | repeats the `orderId` with an old or the same `orderUpdateId` |

- these names and the level `WARNING` come from the standard
- the standard has more error types; this robot reports only these, and `NO_ORDER_TO_CANCEL` and `INVALID_INSTANT_ACTION` below

## 6. Cancel an order

```bash
./scripts/plant vda order T3 N6 N2 N3 N4 N5 N6 --no-wait; sleep 3; ./scripts/plant vda cancel
```

```
09:34:17  MR-01/order      #2   T3  update 0  N6 N2 N3 N4 N5 N6
09:34:17  MR-01/state      #13  T3  N6 left 5  driving   empty
T3: sent
09:34:19  MR-01/state      #14  T3  N2 left 4  driving   empty
09:34:19  MR-01/state      #15  T3  N3 left 3  driving   empty
09:34:20  MR-01/instantActions #0   cancelOrder
09:34:20  MR-01/state      #16  T3  N3 left 3  driving   empty
                                instant: cancelOrder RUNNING
09:34:24  MR-01/state      #17  T3  N4 left 0  standing  empty
                                instant: cancelOrder FINISHED
cancelOrder: FINISHED
```

- `--no-wait`: the command returns at once, so the next one can run while the robot drives
- `cancelOrder` is an instant action: it goes to the topic `instantActions`, not into an order
- the robot is on the edge from `N3` to `N4`; it follows a fixed path, so it stops at the next node
- `cancelOrder` is `RUNNING` until the robot stands; then `nodeStates` and `edgeStates` are empty, and it is `FINISHED`
- actions of the order that still waited would be reported as `FAILED`
- the `orderId` stays `T3`
- the watcher prints the lines `instant:` and `error:` only when they change
- `cancelOrder` with no order to cancel: the action is `FAILED`, and the error is `NO_ORDER_TO_CANCEL`

The robot stands at `N4` now. A new order has to start there:

```bash
./scripts/plant vda order T4 N4 N5 N6
```

## 7. Base and horizon

Every node and edge of our orders is released. A real fleet control often releases only a part:

| | `released` | Meaning |
|---|---|---|
| base | `true` | the robot may drive this far |
| horizon | `false` | the plan after that: not allowed yet |

- the robot stops at the last node of the base, if nothing more comes
- the fleet control extends the base with an order update: the same `orderId`, `orderUpdateId` one higher
- this is how a fleet control handles traffic: a robot gets an edge only when it is free
- the base cannot be taken back: the fleet control has to assume the robot already drives it

This course does not implement order updates. Our robot stops at the end of the base, and it
rejects an update with an error of its own, `ORDER_UPDATE_NOT_SUPPORTED`. That name is not part of the standard.

## 8. Stop

```bash
kill %1
./scripts/plant down
```

- `kill %1` stops the watcher in the background
- close the Isaac Sim window

## What is real here and what is not

| | In this course |
|---|---|
| driving | the Python model of episode 17: position = speed x time along the edge; no physics, no localization |
| `pick`, `drop` | five seconds of waiting; the tote appears on the robot. No lift, no gripper, no sensor |
| station | nobody checks that the tote is ready or that the pallet is free; that handshake comes in episode 20 |
| `powerSupply`, `safetyState` | a formula and fixed values, as in episode 18 |

- Isaac Sim draws the line, the robot and the tote; it does not measure or compute any value of the messages

## Code

- `factory/step19_orders.py`: this step
- `fleet/robot.py`: `OrderedTransport`, and `OrderRobot`, which takes orders and reports their progress
- `fleet/vda5050.py`: `order_message`, `cancel_message`, `state_message`
- `fleet/robot_client.py`: the MQTT client; it now also listens to `order` and `instantActions`
- `fleet/send.py`: the commands `./scripts/plant vda order` and `./scripts/plant vda cancel`
- `tests/test_vda5050.py`: orders, rejections and cancel, checked against the JSON schemas of the standard

Episode 20-1 reads this code.
