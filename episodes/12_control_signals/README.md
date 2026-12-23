# 12. Control Signals

Until now the client only watched. In this episode it gives orders: it writes a setpoint, it calls
a method that stops a machine, and it follows the signals two stations use to hand a part over.

- write: change a setpoint from a client
- what the server does with a value out of range, and with a tag that is read only
- methods: `Start` and `Stop`
- handshake signals between stations

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the line

```bash
./scripts/plant step 12
```

- the line of episode 11, with a server that also takes orders
- set the speed to `x5`

## 3. Write a setpoint

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant write IMM-02.Setpoints.MoldTemperature 52
```

```
IMM-02.Setpoints.MoldTemperature     60.00  ->  written 52.00
IMM-02.Setpoints.MoldTemperature     52.00      the value the server holds now
```

- the panel in Isaac Sim shows the new setpoint of `IMM-02`: the client and the panel change the same plant
- this is the cold mold of episode 4: flow marks from the next shot on, and the alarm `MoldTemperatureLow` of episode 11
- only the tags of `Setpoints`, and `Status.Running`, can be written

| Write | What the server does |
|---|---|
| `IMM-02.Setpoints.MoldTemperature 52` | takes it |
| `IMM-01.Setpoints.CoolingTime 500` | limits it to the range of the machine: 40 s |
| `IMM-01.Process.Pressure 10` | refuses: `BadUserAccessDenied` — a measured value is read only |

- a server never trusts a client: it checks every value before the plant gets it
- `./scripts/plant write IMM-01.Setpoints.CoolingTime 28` puts the nominal value back

## 4. Call a method

A method is a function of an object on the server. A client calls it and gets an answer.

```bash
./scripts/plant call IMM-03 Stop
```

```
IMM-03.Stop()  ->  IMM-03 will stop after this cycle
```

- the machine finishes the shot it is making, then waits: the phase in the panel becomes `stopped`
- `./scripts/plant call IMM-03 Start` starts it again
- a second `Stop` answers `IMM-03 is already stopped`

| | Write a tag | Call a method |
|---|---|---|
| What the client sends | a new value | an order, with arguments if the method has any |
| What comes back | a status: Good or Bad | the answer of the method |
| Good for | a setpoint | an action: start, stop, reset |

- `Status.Running` is a tag too, and writable: `Stop` is the clearer way, because the answer says what will happen

## 5. Handshake signals

Two stations that hand a part over tell each other when they are ready. Each signal is a Boolean tag.

| Signal | True while |
|---|---|
| `IMM-02.Handshake.PartReady` | the mold is open and the part can be taken (also `IMM-01`, `IMM-03`) |
| `VI-01.Handshake.PartAtCamera` | a part is in front of the camera |
| `VI-01.Handshake.RejectRequest` | a failed part is on its way to the pusher |

```bash
./scripts/plant subscribe IMM-02.Handshake.PartReady VI-01.Handshake.PartAtCamera VI-01.Handshake.RejectRequest
```

- a line for each edge: `True` when the signal is set, `False` when it is taken back
- `RejectRequest` needs a failed part: with the cold mold of section 3, about every second part of `IMM-02` fails
- a handshake signal is sent at the moment it changes, not once per second
- the pattern of a handshake: one side sets a request, the other side acts, the request is taken back

| Step | Inspection station | Pusher |
|---|---|---|
| 1 | a part fails: `RejectRequest` = True | |
| 2 | | sees the request, waits for the part |
| 3 | | pushes the part off the belt |
| 4 | the part is gone: `RejectRequest` = False | |

## 6. Stop

- `Ctrl + C` in the second terminal, then close the Isaac Sim window

## What a real line adds

- user names and rights: who may write, who may call `Stop`
- interlocks in the controller: an order from the network never overrides a safety function

## Code

- `factory/step12_control.py`: this step
- `datalayer/control_server.py`: `ControlServer` — the methods and the group `Handshake`
- `datalayer/opcua_server.py`: `_write` and `_queue_incoming` — a written setpoint is limited and given to the plant
- `datalayer/client.py`: `write`, `call`

Episode 12-1 reads the code of episodes 11 and 12.
