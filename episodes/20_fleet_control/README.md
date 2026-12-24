# 20. A Small Fleet Control Program

In episode 19 we sent every order by hand. Now a program does it. It learns from the stations
that a tote is ready, turns that into an order, and follows the order in the state of the robot.

- two station signals over OPC UA
- the fleet control program: from a signal to an order
- a tote that is gone: cancel the order, and bring the robot home
- a full pallet: no order
- a robot that is not online

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Two protocols

| Between | Protocol | What |
|---|---|---|
| station and fleet control | OPC UA (part 3) | `ToteReady`, `PalletFree` |
| fleet control and robot | VDA 5050 over MQTT (episodes 18, 19) | `order`, `instantActions`, `state`, `connection` |

- VDA 5050 covers only the conversation between fleet control and robot
- how a station tells that it needs transport is outside the standard: here it is two Boolean signals, as in episode 12
- the robot and the stations never talk to each other; the fleet control stands between them

## 3. Run the line

```bash
./scripts/plant up mqtt
./scripts/plant step 20
```

- set the speed to `x5`
- the robot of episode 19: it waits for orders
- the OPC UA server of episode 12 runs again, with one more area

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant browse --under Transport
```

```
Transport
  ST-PICK
    Handshake
      ToteReady                        False        ns=2;s=ST-PICK.Handshake.ToteReady
  ST-DROP
    Handshake
      PalletFree                        True        ns=2;s=ST-DROP.Handshake.PalletFree
```

| Signal | True when |
|---|---|
| `ST-PICK.Handshake.ToteReady` | a full tote waits at Pick |
| `ST-DROP.Handshake.PalletFree` | the pallet at Drop has room: fewer than 4 totes |

## 4. Start the fleet control

```bash
./scripts/plant fleet
```

```
fleet control: stations at opc.tcp://127.0.0.1:4840/plant, robot MR-01 at mqtt://127.0.0.1:1883   Ctrl+C stops
10:03:58  MR-01 is ONLINE
10:03:58  ST-PICK ToteReady false
10:03:58  ST-DROP PalletFree true
10:04:27  MR-01 waits at Park
10:04:32  ST-PICK ToteReady true
10:04:32  order TR-0001 to MR-01: N6 N2 N1:pick N2 N3 N4 N5:drop N6
10:04:32  TR-0001 accepted
10:04:33  TR-0001 pick RUNNING
10:04:34  ST-PICK ToteReady false
10:04:34  TR-0001 pick FINISHED
10:04:36  TR-0001 drop RUNNING
10:04:37  TR-0001 drop FINISHED
10:04:38  TR-0001 finished, MR-01 at N6
```

| Line | Where it comes from |
|---|---|
| `MR-01 is ONLINE` | the topic `connection`, retained |
| `ST-PICK ToteReady true` | an OPC UA subscription: the server tells when the signal changes |
| `order TR-0001 to MR-01: ...` | the program planned a route and published an order |
| `TR-0001 accepted` | the next state of the robot carried this `orderId` |
| `pick RUNNING`, `pick FINISHED` | the `actionStates` of the state |
| `TR-0001 finished` | no nodes left, no action waiting or running: the robot is idle |

The rules of the program:

| When | Then |
|---|---|
| the robot is not `ONLINE` | no orders |
| the robot is idle at Park, a tote is ready, the pallet is free | a transport order |
| a tote is ready, the pallet is full | wait |
| an order was sent and the state does not show its `orderId` within 3 seconds | send the same order again, up to three times |
| the state shows an error for the order | the order was rejected: forget it |
| the tote is gone before the robot picked it | `cancelOrder` |
| the robot is idle, but not at Park | an order that brings it home |

- the route is planned here, with the search of episode 17: Park to Pick, Pick to Drop, Drop to Park
- sending an order again is safe: the robot ignores an order with the same `orderId`, the same `orderUpdateId` and the same content

## 5. A tote that is gone

When the next order starts, set the speed to `x1` and press `Take the tote away`: somebody carries
the full tote away by hand, while the robot is on its way to it.

```
10:08:02  order TR-0002 to MR-01: N6 N2 N1:pick N2 N3 N4 N5:drop N6
10:08:02  TR-0002 accepted
10:08:05  ST-PICK ToteReady false
10:08:05  the tote at Pick is gone: cancelOrder for TR-0002
10:08:05  TR-0002 pick FAILED
10:08:05  TR-0002 drop FAILED
10:08:12  TR-0002 canceled, MR-01 at N2
10:08:12  order HOME-0003 to MR-01: N2 N3 N4 N5 N6
10:08:12  HOME-0003 accepted
10:08:49  HOME-0003 finished, MR-01 at N6
```

- `ToteReady` went back to false while the action `pick` still waited: nothing to pick up any more
- the program sends the instant action `cancelOrder`; the robot stops at the next node, `N2`
- `pick FAILED`, `drop FAILED`: the actions that still waited are reported as failed, as the standard asks
- then it gets an order home; from `N2` the way to Park is the long loop, because the edges are one-way
- if more than one full tote waits at Pick, `ToteReady` stays true and nothing is canceled

## 6. A full pallet

Set the speed to `x10` and let it run.

```
10:06:12  TR-0007 finished, MR-01 at N6
10:06:13  ST-DROP PalletFree false
10:06:19  ST-PICK ToteReady true
10:06:19  a tote is ready, but the pallet is full: waiting
```

- four totes stand on the pallet; the robot stays at Park, and totes pile up at Pick
- press `New pallet` in the panel: a forklift takes the pallet away

```
10:06:40  ST-DROP PalletFree true
10:06:40  order TR-0008 to MR-01: N6 N2 N1:pick N2 N3 N4 N5:drop N6
```

## 7. A robot that is not online

Close the Isaac Sim window.

```
10:09:30  MR-01 is OFFLINE
10:09:30  MR-01 is OFFLINE: no orders
10:09:31  the OPC UA server of the plant is gone: no station signals, so no new orders
```

- the robot said `OFFLINE` before it disconnected; the fleet control sends it nothing any more
- in this course the OPC UA server lives in the same program as the robot, so it is gone as well
- the fleet control keeps running; start it again when the plant runs again
- a robot that dies without a word is reported as `CONNECTION_BROKEN`, as in episode 18

## 8. Stop

- `Ctrl + C` in the terminal of the fleet control
- `./scripts/plant down`

## What this program is not

| A real fleet control | Here |
|---|---|
| many robots, of several makers | one robot |
| traffic control: who may use which edge, and when | none: one robot cannot meet another |
| releases an order piece by piece, base and horizon | releases the whole order at once |
| charging orders, priorities, a queue of jobs | one job at a time, first come |
| handshakes with doors, elevators, machines | two Boolean signals |

What is real here and what is not:

| | In this course |
|---|---|
| `ToteReady` | the Python model counts the good parts that leave the belt; six make a full tote. No sensor sees a tote |
| `PalletFree` | a counter of delivered totes. No sensor sees the pallet |
| `Take the tote away`, `New pallet` | buttons that change those counters |
| the robot | the Python model of episode 17, as before |

- Isaac Sim draws the line, the robot, the totes and the pallet; it does not measure or compute these signals

## Code

- `factory/step20_fleet_control.py`: this step
- `fleet/stations.py`: `Stations` — the two signals and the two buttons
- `fleet/station_server.py`: `StationServer` — `ControlServer` of episode 12 plus the area `Transport`
- `fleet/dispatch.py`: `Dispatcher` — the rules, without any network
- `fleet/control.py`: the program `./scripts/plant fleet` — OPC UA in, MQTT in and out
- `tests/test_fleet.py`: the rules, tried with the plant and the robot in one loop

Episode 20-1 reads the code of part 5.
