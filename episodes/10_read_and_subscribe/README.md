# 10. Read and Subscribe

The server of episode 9 holds 86 tags. In this episode a client takes values from it in two ways:
it reads them, or it subscribes and the server sends them.

- read: one request, one answer
- poll: reading in a loop, and what it costs
- subscribe: the server sends a value when it changes
- publishing interval and queue size
- a notebook as a client: one cycle of the machine as a plot

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the plant

```bash
./scripts/plant step 9
```

- the plant and the server of episode 9; this episode adds only clients
- leave the speed at `x1`

## 3. Read

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant read IMM-01.Process.Pressure PB-01.Setpoints.BoothHumidity
```

```
IMM-01.Process.Pressure              53.94   Good   plant time 08:00:09
PB-01.Setpoints.BoothHumidity        55.00   Good   plant time 08:00:00
```

- a tag is written as equipment, group, tag: the string of its NodeId
- no browsing: a client that knows the NodeId asks for the value directly

| Part of the answer | Meaning |
|---|---|
| value | `53.94` |
| status | `Good`: the value can be trusted. Others are `Bad` and `Uncertain`, e.g. for a broken sensor |
| source timestamp | when the plant gave this value: the setpoint has not changed since 08:00:00 |

- a tag that does not exist: `BadNodeIdUnknown`

## 4. Poll or subscribe

`browse --watch` of episode 8 was polling: it read every tag again, every second.

| | Poll | Subscribe |
|---|---|---|
| Who asks | the client, again and again | the client once; then the server sends |
| A value that did not change | is sent again each time | is not sent |
| A change between two requests | is missed | is sent |
| Good for | a look at a few values | dashboards, storing data, alarms |

## 5. Subscribe

```bash
./scripts/plant subscribe IMM-01.Status.Phase IMM-01.LastShot.ShotNo PB-01.Setpoints.BoothHumidity
```

```
subscribed to 3 tags, publishing interval 1000 ms, queue size 1   Ctrl+C stops
    1.0 s   IMM-01.Status.Phase                   hold   plant time 08:00:09
    1.0 s   IMM-01.LastShot.ShotNo                   0   plant time 08:00:00
    1.0 s   PB-01.Setpoints.BoothHumidity        55.00   plant time 08:00:00
    9.0 s   IMM-01.Status.Phase                   cool   plant time 08:00:18
   37.0 s   IMM-01.Status.Phase              mold_open   plant time 08:00:46
```

- first every tag is sent once: the client knows where it starts
- after that a line appears only when a value changes
- press `Humid air` in Isaac Sim: one line for `BoothHumidity`, at that moment
- `Ctrl + C` stops the client

| Word | Meaning |
|---|---|
| Subscription | the agreement between client and server: "send me changes" |
| Monitored item | one tag inside a subscription |
| Notification | one value the server sends |

## 6. Publishing interval and queue size

`MoldTemperature` changes every second. Three subscriptions to the same tag:

```bash
./scripts/plant subscribe IMM-01.Process.MoldTemperature
./scripts/plant subscribe IMM-01.Process.MoldTemperature --period 5000
./scripts/plant subscribe IMM-01.Process.MoldTemperature --period 5000 --queue 10
```

| Options | What arrives |
|---|---|
| none: 1000 ms, queue 1 | one value every second |
| `--period 5000` | one value every 5 s: the newest. The four between are dropped |
| `--period 5000 --queue 10` | five values every 5 s, all at once, each with its own timestamp |

| Setting | Who uses it | Meaning |
|---|---|---|
| Sampling interval | the server, for each monitored item | how often the server looks at the value |
| Queue size | the server, for each monitored item | how many values it keeps until the next message |
| Publishing interval | the server, for each subscription | how often it sends a message |

- a long publishing interval with a queue: few messages, no value lost — good for storing data
- a long publishing interval with queue 1: only the newest value — good for a display
- our server notices every value the simulation writes, once per plant second; a real controller samples its own signals at the sampling interval

## 7. A notebook as a client

```bash
./scripts/plant notebook
```

- open `10_read_and_subscribe.ipynb` and run the cells from the top
- the cell `await asyncio.sleep(70)` waits 70 s: the values of one cycle arrive in the meantime

| Section | What it does |
|---|---|
| 1. Connect and read | `read_value()`, `read_data_value()` |
| 2. Poll | 20 requests in 5 s; almost every answer repeats the one before |
| 3. Subscribe | six tags, a handler that stores a row for each value |
| 4. What arrived | values per tag, the changes of the phase, one cycle as a plot |

- in the count per tag: the screw position many times, the phase a few times, the setpoint once
- the time axis of the plot is plant time, taken from the source timestamps

## 8. Stop

- `Ctrl + C` in the terminal of the notebook, twice
- close the Isaac Sim window

## Code

- `datalayer/client.py`: `read` and `subscribe`
- `notebooks/10_read_and_subscribe.ipynb`: the notebook; `scripts/make_notebook_10.py` writes it
- `datalayer/opcua_server.py`: the server of episode 9
