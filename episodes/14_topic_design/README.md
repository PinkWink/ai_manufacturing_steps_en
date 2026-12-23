# 14. Topic Design and Events

The plant speaks OPC UA, the broker speaks MQTT. In this episode a gateway connects the two,
and we decide how the data of the plant is laid out in topics.

- the gateway: an OPC UA client and an MQTT publisher in one program
- a topic tree that follows the address space
- which values are retained, and which QoS they get
- events and alarms as messages
- what does not go through MQTT

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Start the plant and the broker

```bash
./scripts/plant step 12
```

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant up mqtt
```

- the line and the server of episode 12; set the speed to `x5`
- the broker of episode 13

## 3. Start the gateway

```bash
./scripts/plant gateway &
```

```
gateway: 52 tags and 4 event types  opc.tcp://127.0.0.1:4840/plant -> mqtt://127.0.0.1:1883
```

- the gateway subscribes to the tags and the events of the OPC UA server, as our clients did in episodes 10 and 11
- every value and every event it receives is published to the broker
- `&` runs it in the background, so the terminal stays free

## 4. The topic tree

| Topic | Payload | Example |
|---|---|---|
| `plant/<area>/<equipment>/<group>/<tag>` | one value | `plant/InjectionLine/IMM-02/Setpoints/MoldTemperature` |
| `plant/<area>/<equipment>/events/<kind>` | one event | `plant/InjectionLine/IMM-02/events/shot` |
| `plant/gateway/status` | `online` or `offline` | |

- the levels are those of the address space of episode 9: plant, area, equipment, group, tag
- a fixed number of levels: a filter with `+` then picks exactly one kind of thing

| Filter | What it gets |
|---|---|
| `plant/#` | everything |
| `plant/+/IMM-02/#` | everything of one machine |
| `plant/+/+/Process/#` | the live values of every equipment |
| `plant/+/+/events/#` | every event |
| `plant/+/+/events/alarm` | only the alarms |

- the payload is JSON: `{"time": "...", "value": 52.0}`; the time is the source timestamp of OPC UA, plant time
- `mqtt sub` prints such a payload as one short line: the plant time, the topic, the value. `--raw` prints the JSON as it was sent

## 5. Values: retained or not

```bash
./scripts/plant mqtt sub "plant/+/IMM-02/Setpoints/#"
```

```
08:00:00  plant/InjectionLine/IMM-02/Setpoints/MoldTemperature   60.00  [retained]
08:00:00  plant/InjectionLine/IMM-02/Setpoints/MeltTemperature   230.00  [retained]
```

- six lines at once, each marked `[retained]`: the setpoints of `IMM-02` as they are now
- press `IMM-02: cold mold` in Isaac Sim: one more line, `MoldTemperature` 52

```bash
./scripts/plant mqtt sub "plant/Utilities/HU-01/Process/#"
```

- nothing at first, then new values every second: live values are not retained

| Group | QoS | Retained | Why |
|---|---|---|---|
| `Status`, `Process` | 0 | no | the next value comes within a second |
| `Setpoints`, `Alarms` | 1 | yes | a state: it changes rarely, and a new subscriber needs the current one |
| `events/...` | 1 | no | must not be lost; a retained event would be delivered again and again |

## 6. Events

```bash
./scripts/plant mqtt sub "plant/+/+/events/#"
```

- one message for each finished shot, each inspected part and each change of an alarm
- all fields of the event are in one JSON payload
- with the cold mold of section 5: `plant/InjectionLine/IMM-02/events/alarm`, and inspections with `"result": "fail"`

## 7. The gateway has a last will

```bash
./scripts/plant mqtt sub "plant/gateway/status"
```

- `online`, retained
- stop the gateway: `kill %1` — the broker publishes `offline`
- a dashboard can show that its data is stale, instead of showing old values as if they were new

## 8. What does not go through MQTT

| Direction | Protocol |
|---|---|
| plant → database, dashboard, analysis | OPC UA → gateway → MQTT |
| orders to the plant: write, call | OPC UA only |

- the gateway is one-way: it publishes, and it subscribes to nothing
- an order needs an answer and a check; OPC UA has both (episode 12), a published message has neither

## 9. Stop

```bash
./scripts/plant down
```

- `Ctrl + C` in the subscriber, `kill %1` if the gateway still runs, then close the Isaac Sim window

## Code

- `datalayer/gateway.py`: the gateway
- `datalayer/mqtt_tool.py`: `sub`
- `datalayer/control_server.py`: the OPC UA server of step 12

Episode 16-1 reads the code of the data layer.
