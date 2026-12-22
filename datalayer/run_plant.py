"""Run the plant without Isaac Sim and serve its values over OPC UA.

    python -m datalayer.run_plant                 real time, starting now
    python -m datalayer.run_plant --speed 20      20 plant seconds per real second
    python -m datalayer.run_plant --backfill 8    first make the last 8 hours quickly, then go on in real time
"""
import argparse
import datetime as dt
import time

from plant.scenarios import Scenario
from plant.sim import Plant
from .opcua_server import PlantServer


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--backfill", type=float, default=0.0, help="hours of history to produce first")
    p.add_argument("--backfill-speed", type=float, default=60.0)
    p.add_argument("--hours", type=float, default=0.0, help="stop after this many plant hours (0 = run until Ctrl+C)")
    p.add_argument("--calm", action="store_true", help="no disturbances: every machine runs at its setpoints")
    args = p.parse_args()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    plant = Plant(start=now - dt.timedelta(hours=args.backfill))
    if not args.calm:
        plant.scenario = Scenario()
    server = PlantServer(plant)
    server.start()
    print(f"OPC UA server at {server.endpoint}   plant time starts at {plant.start:%Y-%m-%d %H:%M:%S} UTC", flush=True)
    if args.backfill:                    # give the gateway time to connect, or the first events have no listener
        print("  waiting 10 s for OPC UA clients before the backfill starts", flush=True)
        time.sleep(10)
    step, last, shown = 0.1, time.perf_counter(), 0
    try:
        while not args.hours or plant.t < args.hours * 3600:
            behind = (dt.datetime.now(dt.timezone.utc) - plant.now).total_seconds()
            speed = args.backfill_speed if behind > 2.0 else args.speed
            wall = time.perf_counter()
            budget, last = (wall - last) * speed, wall
            for _ in range(max(int(budget / step), 0)):
                server.publish(plant.step(step))
            last -= (budget % step) / speed                      # keep the remainder for the next round
            if plant.t - shown >= 600:
                shown = plant.t
                shots = sum(m.cycle_count for m in plant.machines)
                print(f"  plant time {plant.now:%H:%M:%S}  speed x{speed:g}  shots {shots}", flush=True)
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    server.stop()


if __name__ == "__main__":
    main()
