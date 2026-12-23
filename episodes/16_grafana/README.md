# 16. A Live Dashboard with Grafana

The data is in the database. In this episode Grafana shows it: numbers, curves and a table that
refresh every five seconds, while the plant keeps running.

- Grafana in a container, with the data source and one dashboard already set up
- what the panels show
- time range and refresh
- a panel is an SQL query
- a setpoint written by a client, seen on the dashboard

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Start everything

```bash
./scripts/plant up
./scripts/plant run --backfill 3
```

- `up` without a name starts all three containers: the broker, the database and Grafana
- `run` starts the plant without Isaac Sim, the gateway and the recorder (episode 15)
- wait about three minutes: the plant produces the last three hours first

## 3. Open Grafana

- in a browser: `http://localhost:3000`
- menu `Dashboards`, then `Appliance Plant`
- no login: Grafana listens on this computer only, and everybody on it is an administrator

## 4. The dashboard

| Panel | Shows | Table |
|---|---|---|
| Shots, Inspected parts | how many in the chosen time range | `shots`, `inspections` |
| Failed parts | share of the inspected parts that failed | `inspections` |
| Alarms that are on | alarms whose last state is not `Normal` | `alarms` |
| Seconds since the last shot | red above 120 s: the data is stale | `shots` |
| Mold temperature of each shot | one point for each shot, one color for each machine | `shots` |
| Failed parts per 10 minutes | bars, stacked by machine | `inspections` |
| Hydraulic unit: oil temperature, vibration RMS | curves; the vibration has lines at 0.33 g and 0.60 g | `tag_values` |
| Alarms | the last changes of state, newest first | `alarms` |

- in the mold temperature: about 45 minutes in which `IMM-02` runs near 54 degC — the sticking valve of episode 15
- in the bars: the failed parts of `IMM-02` in the same time

The values come from the Python process model in `plant/`. Isaac Sim is not running; nothing here is measured by a sensor of Isaac Sim.

## 5. Time range and refresh

- top right: the time range, `Last 3 hours`, and the refresh, `5s`
- choose `Last 15 minutes`: the newest points come in from the right
- drag with the mouse inside a curve to zoom into a piece of time

## 6. A panel is a query

- move the mouse over a panel, open its menu (three dots), `Edit` — or press `e`
- below the picture is the query, plain SQL:

```sql
SELECT time, machine_id, mold_temp_c FROM shots WHERE $__timeFilter(time) ORDER BY time
```

- `$__timeFilter(time)` is replaced by the chosen time range: `time BETWEEN ... AND ...`
- `Run query` shows the result at once; `Back to dashboard` leaves the editor

## 7. Change the plant, watch the dashboard

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant write IMM-01.Setpoints.MoldTemperature 50
```

- within a minute: the points of `IMM-01` drop to 50 degC, `Alarms that are on` shows 1 in red, the table `Alarms` gets a new row
- the way of the value: client → OPC UA → plant → OPC UA → gateway → MQTT → recorder → database → Grafana

```bash
./scripts/plant write IMM-01.Setpoints.MoldTemperature 60
```

## 8. Where the dashboard comes from

| File | What it is |
|---|---|
| `datalayer/grafana/provisioning/datasources/plant.yml` | the data source: the database `plant` |
| `datalayer/grafana/provisioning/dashboards/plant.yml` | "load the dashboards of this folder" |
| `datalayer/grafana/dashboards/plant.json` | the dashboard: ten panels with their queries |

- Grafana reads these files when it starts, so nothing has to be clicked together
- a change made in the browser is not written back to the file; `Export` in the dashboard gives the JSON

## 9. Stop

```bash
./scripts/plant stop
./scripts/plant down
```

## Code

- `datalayer/grafana/`: data source and dashboard
- `datalayer/docker-compose.yml`: the service `grafana`

Episode 16-1 reads the code of the data layer.
