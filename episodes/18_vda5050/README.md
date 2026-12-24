# 18. VDA 5050 in Brief

The robot of episode 17 decides by itself when to drive. In a real plant a fleet control decides,
and it talks to robots of many makers. VDA 5050 is the standard for that conversation. In this
episode the robot starts to speak it: it reports its connection and its state.

- what VDA 5050 is, and what it leaves out
- the topics
- the robot as an MQTT client: `connection` and `state`
- what this course implements

This course uses VDA 5050 version 3.0.1: <https://github.com/VDA5050/VDA5050>

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
./scripts/plant setup
```

- `setup` runs once more: the Python of Isaac Sim now also gets the MQTT package, `paho-mqtt`
- as in episode 8, it goes into the folder `.isaac_packages`; the Isaac Sim installation is not changed

## 2. What VDA 5050 is

| | |
|---|---|
| What | an interface between a fleet control and mobile robots |
| Who | developed by the VDA and the VDMA, two German industry associations; the KIT leads the work |
| How | MQTT topics with JSON messages; MQTT 3.1.1 or newer |
| Why | robots of different makers under one fleet control |

| The fleet control | The mobile robot |
|---|---|
| assigns orders to the robots | localizes itself |
| plans routes, controls the traffic | drives the route it is given |
| talks to doors, elevators, other systems | executes actions, e.g. pick and drop |
| | reports its state all the time |

The standard does not cover:

- safety: it is not a safety standard
- the traffic logic: how routes are planned and deadlocks solved is up to each fleet control
- security: encryption and users are a matter of the broker

## 3. The topics

```
vda5050/v3/PinkLAB/MR-01/state
```

| Level | Here | Meaning |
|---|---|---|
| interface name | `vda5050` | |
| major version | `v3` | |
| manufacturer | `PinkLAB` | the maker of the robot |
| serial number | `MR-01` | one robot |
| topic | `state` | what kind of message |

| Topic | Published by | For | QoS | In this course |
|---|---|---|---|---|
| `connection` | robot | is the robot connected | 1, retained | episode 18 |
| `state` | robot | where the robot is, what it does | 0 | episode 18 |
| `order` | fleet control | nodes and edges to drive, actions | 0 | episode 19 |
| `instantActions` | fleet control | actions to do now, e.g. cancel | 0 | episode 19 |
| `factsheet` | robot | what this robot can do | 0 | no |
| `visualization` | robot | position at a high rate | 0 | no |
| `zoneSet`, `responses` | fleet control | zones, answers to requests | 0 | no |

- the standard calls `order`, `instantActions`, `state`, `connection` and `factsheet` mandatory
- `plant/...` of episode 14 was our own design; `vda5050/...` is given by the standard

## 4. Run the line with a robot that reports

```bash
./scripts/plant up mqtt
./scripts/plant step 18
```

- `up mqtt` starts only the broker of episode 13
- the same line and the same robot as in episode 17; set the speed to `x5`
- new in the terminal: `VDA 5050 3.0.1: vda5050/v3/PinkLAB/MR-01/state`

## 5. Watch the messages

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant vda
```

```
watching vda5050/v3/#   Ctrl+C stops
09:10:02  MR-01/connection #1   ONLINE  [retained]
09:10:31  MR-01/state      #4   lastNodeId N6  driving true   loads 0  x  -2.88 y -3.40  95.0 %
09:10:33  MR-01/state      #5   lastNodeId N2  driving true   loads 0  x   6.90 y -3.31  94.8 %
09:10:33  MR-01/state      #6   lastNodeId N1  driving false  loads 0  x   6.90 y -1.70  94.8 %
09:10:34  MR-01/state      #7   lastNodeId N1  driving true   loads 1  x   6.90 y -1.80  94.8 %
```

- one line for each message: the topic, the `headerId`, a few fields; the last number is the charge of the battery
- `connection` came at once: the broker kept it, it is retained
- a `state` message comes when something happens, not at a fixed rate

| The robot sends a state message when | Field |
|---|---|
| it starts or stops driving | `driving` |
| it reaches a node | `lastNodeId` |
| it picks or drops a load | `loads` |
| nothing happened for 30 seconds | |

- the standard lists more events, e.g. errors and a new order; and it sets the 30 seconds

## 6. One state message

```bash
./scripts/plant vda --json state
```

```
vda5050/v3/PinkLAB/MR-01/state
  headerId              7
  timestamp             "2026-12-24T00:10:34.512Z"
  version               "3.0.1"
  manufacturer          "PinkLAB"
  serialNumber          "MR-01"
  orderId               ""
  orderUpdateId         0
  lastNodeId            "N1"
  lastNodeSequenceId    0
  nodeStates            []
  edgeStates            []
  mobileRobotPosition   {"x": 6.9, "y": -1.8, "theta": -1.5708,
                         "mapId": "appliance-plant", "localized": true}
  loads                 [{"loadId": "tote-1", "loadType": "tote"}]
  driving               true
  paused                false
  actionStates          []
  instantActionStates   []
  powerSupply           {"stateOfCharge": 94.8, "charging": false}
  operatingMode         "AUTOMATIC"
  errors                []
  safetyState           {"activeEmergencyStop": "NONE", "fieldViolation": false}
```

- the command waits for the next state message, prints it field by field and stops

| Fields | Meaning |
|---|---|
| `headerId` ... `serialNumber` | the header: every VDA 5050 message starts with these five |
| `headerId` | counts the messages of one topic: a gap means a message was lost |
| `timestamp` | UTC, ISO 8601, with milliseconds |
| `orderId`, `nodeStates`, `edgeStates`, `actionStates` | the order the robot works on: empty until episode 19 |
| `lastNodeId` | the last node the robot reached |
| `mobileRobotPosition` | meters and radians on the map `appliance-plant` |
| `loads` | what the robot carries |
| `powerSupply`, `operatingMode`, `errors`, `safetyState` | the health of the robot |

- everything is in one message on one topic: the fleet control always sees a consistent picture

What is real here and what is not:

| Field | In this course |
|---|---|
| `mobileRobotPosition` | the pose of the Python model of episode 17; nothing is localized with a sensor |
| `localized` `true` | the standard's word for: the position can be trusted. The model always knows its pose; no localization takes place |
| `powerSupply.stateOfCharge` | a formula: 95 % minus 0.02 % per meter driven; there is no battery model |
| `safetyState`, `errors`, `operatingMode` | fixed values: no safety field, no errors, always `AUTOMATIC` |

- Isaac Sim draws the robot; it does not measure or compute any of these values

## 7. The connection

Start the watcher again, then close the Isaac Sim window:

```bash
./scripts/plant vda
```

```
09:14:20  MR-01/connection #2   OFFLINE
```

Start the step again in the first terminal. When the watcher prints `ONLINE`, stop it with
`Ctrl + C` and end the step the hard way:

```bash
pkill -9 -f step18_vda5050
./scripts/plant vda
```

```
watching vda5050/v3/#   Ctrl+C stops
09:15:20  MR-01/connection #0   CONNECTION_BROKEN  [retained]
```

| `connectionState` | Who says it | When |
|---|---|---|
| `ONLINE` | the robot | after it connected |
| `OFFLINE` | the robot | before it disconnects in an orderly way |
| `CONNECTION_BROKEN` | the broker, for the robot | the robot is gone without a word: its last will |

- the last will of episode 13, with a fixed name and a fixed place
- a killed program: the system closes its connection, and the broker sends the last will at once
- a lost network: the broker notices after about 15 seconds; the robot promised a sign of life every 10 seconds
- `#0`: the last will was written when the robot connected, so its `headerId` and `timestamp` are old; the standard says so
- the messages of this topic are retained: a fleet control that starts later still learns the last one

## 8. Stop

- `Ctrl + C` in the terminal of `./scripts/plant vda`
- close the Isaac Sim window
- the broker can keep running; `./scripts/plant down` stops it

## What this course implements

| Part of VDA 5050 | |
|---|---|
| topics and header | yes |
| `connection` with last will | yes, this episode |
| `state` | this episode: position, load, driving; episode 19: the order progress |
| `order` with nodes, edges and node actions `pick`, `drop` | episode 19 |
| `instantActions`: `cancelOrder` | episode 19 |
| order updates, base and horizon | explained in episode 19, not implemented |
| `factsheet`, `visualization`, maps, zones, corridors, trajectories | no |
| error handling and the full rules for rejecting an order | no |

- the messages of this course are checked against the JSON schemas of the standard: `tests/test_vda5050.py`
- a small part of the standard, enough to see how the conversation works; not a certified implementation

## Code

- `factory/step18_vda5050.py`: this step — step 17 plus the client
- `fleet/vda5050.py`: topic names, the header, the two messages
- `fleet/robot_client.py`: the MQTT client of the robot, `RobotClient`
- `fleet/watch.py`: the command `./scripts/plant vda`
- `fleet/schemas/`: the JSON schemas of VDA 5050 3.0.1, copied from its repository (MIT license of the VDA)
