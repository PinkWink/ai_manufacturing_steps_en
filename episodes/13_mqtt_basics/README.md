# 13. MQTT Basics

Part 4 moves the data out of the plant: into a broker, a database and a dashboard. This episode
starts the broker and tries MQTT by hand, before the plant uses it.

- install Docker
- start the MQTT broker
- publish and subscribe, topics and wildcards
- retained messages
- QoS, and a subscriber the broker remembers
- the last will

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Install Docker

The broker, the database and the dashboard of part 4 run in containers.

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo usermod -aG docker $USER
```

- `docker.io` is Docker from the Ubuntu repository, `docker-compose-v2` adds `docker compose`
- `usermod` puts you into the group `docker`, so `docker` works without `sudo`
- log out and log in again (or restart), so the new group counts

```bash
docker --version
docker compose version
```

## 3. Start the broker

```bash
./scripts/plant up mqtt
docker ps --format "{{.Names}}: {{.Status}}"
```

```
appliance-plant-mqtt-1: Up 5 seconds
```

- the first start downloads the image `eclipse-mosquitto:2`
- Mosquitto listens on port 1883, on this computer only: `127.0.0.1:1883`
- `./scripts/plant up` without a name also starts the database and Grafana; we need them from episode 15 on

## 4. Why a broker

| | OPC UA (part 3) | MQTT |
|---|---|---|
| Who talks to whom | a client asks the server of a machine | everybody talks to the broker |
| Who knows whom | the client knows the address of each server | a publisher does not know who listens |
| What is sent | typed values, events, method calls | a topic and a few bytes: the payload |
| Good for | talking to the equipment | passing data on to many programs |

- publish: send a message to a topic
- subscribe: ask the broker for every message of a topic
- the broker keeps no history: a message goes to the subscribers of that moment

## 5. Publish and subscribe

Terminal 1:

```bash
./scripts/plant mqtt sub "demo/#"
```

Terminal 2:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant mqtt pub demo/line/speed 5
./scripts/plant mqtt pub demo/paint/humidity 55
```

| Topic filter | Matches |
|---|---|
| `demo/line/speed` | this one topic |
| `demo/+/speed` | one level, any name: `demo/line/speed`, `demo/belt/speed` |
| `demo/#` | everything below `demo/`, any depth |

- a topic is a path with `/`; nobody has to create it first
- put the filter in quotes: the shell has its own use for `#`

## 6. Retained messages

```bash
./scripts/plant mqtt pub demo/line/speed 5 --retain
```

- stop the subscriber with `Ctrl + C` and start it again: the message arrives at once, marked `[retained]`
- the broker keeps the last retained message of each topic, and gives it to every new subscriber
- good for a state (a setpoint, online or offline); wrong for an event (a finished shot would be delivered again and again)

## 7. QoS

| QoS | The promise | Cost |
|---|---|---|
| 0 | at most once: sent, not confirmed | none |
| 1 | at least once: repeated until confirmed; may arrive twice | one confirmation |
| 2 | exactly once | two more messages |

A subscriber with a name and QoS 1 is remembered by the broker while it is away:

```bash
./scripts/plant mqtt sub "demo/#" --id listener --qos 1
```

Stop it with `Ctrl + C`. Then, in terminal 2:

```bash
./scripts/plant mqtt pub demo/count 1 --qos 1
./scripts/plant mqtt pub demo/count 2
./scripts/plant mqtt pub demo/count 3 --qos 1
```

Start the subscriber again with the same command:

- `1` and `3` arrive: the broker kept them for `listener`
- `2` was QoS 0: sent only to the subscribers of that moment, and there were none

## 8. The last will

A device that loses power cannot say goodbye. So it leaves a message with the broker when it connects.

Terminal 1:

```bash
./scripts/plant mqtt sub "demo/+/status"
```

Terminal 2:

```bash
./scripts/plant mqtt device press-1 &
kill -9 %1
```

- `device` connects with the will `demo/press-1/status = offline`, then publishes `online`
- `kill -9` ends the program without a goodbye: the broker publishes the will
- a device that disconnects properly takes its will with it

## 9. Stop

```bash
./scripts/plant down
```

- `Ctrl + C` in terminal 1 first
- `down` stops the containers; `up mqtt` starts the broker again

## Code

- `datalayer/mqtt_tool.py`: `sub`, `pub`, `device`
- `datalayer/docker-compose.yml`: the three services
- `datalayer/mosquitto/mosquitto.conf`: no login, this computer only
