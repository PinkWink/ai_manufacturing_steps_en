"""Run the plant without Isaac Sim and serve its values over OPC UA.

    python -m datalayer.run_plant                 real time, starting now
    python -m datalayer.run_plant --speed 20      20 plant seconds per real second
    python -m datalayer.run_plant --backfill 8    first make the last 8 hours quickly, then go on in real time
    python -m datalayer.run_plant --faults equipment    with the sensor faults of episode 23
"""
import argparse
import asyncio
import datetime as dt
import time

from plant.scenarios import Scenario, ShiftWithStops
from plant.sim import Plant
from .control_server import ControlServer


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--backfill", type=float, default=0.0, help="hours of history to produce first")
    p.add_argument("--backfill-speed", type=float, default=60.0)
    p.add_argument("--hours", type=float, default=0.0, help="stop after this many plant hours (0 = run until Ctrl+C)")
    p.add_argument("--calm", action="store_true", help="no disturbances: every machine runs at its setpoints")
    p.add_argument("--stops", action="store_true", help="a shift with stops (episode 27): a jam, a break, waiting for material, cleaning")
    p.add_argument("--faults", choices=("equipment", "link", "all"),
                   help="equipment: the sensor faults of episode 23. link: the plant is not changed; scripts/plant starts the gateway of episode 24")
    args = p.parse_args()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    plant = Plant(start=now - dt.timedelta(hours=args.backfill))
    if not args.calm:
        plant.scenario = ShiftWithStops() if args.stops else Scenario()
    if args.faults in ("equipment", "all"):                # all: episode 26, the faults of episodes 23 and 24 together
        from plant.faults import SensorFaults
        from .fault_server import FaultServer
        server = FaultServer(plant, SensorFaults())      # the same server; three sensors report wrong values for a while
    else:
        server = ControlServer(plant)        # the full server: values, events, alarms, methods
    await server.start_async()
    print(f"OPC UA server at {server.endpoint}   plant time starts at {plant.start:%Y-%m-%d %H:%M:%S} UTC", flush=True)
    if args.backfill:                    # give the gateway time to connect, or the first events have no listener
        print("  waiting 10 s for OPC UA clients before the backfill starts", flush=True)
        await asyncio.sleep(10)
    step, last, shown = 0.1, time.perf_counter(), 0
    while not args.hours or plant.t < args.hours * 3600:
        behind = (dt.datetime.now(dt.timezone.utc) - plant.now).total_seconds()
        speed = args.backfill_speed if behind > 2.0 else args.speed
        wall = time.perf_counter()
        budget, last = (wall - last) * speed, wall
        for _ in range(min(int(budget / step), 2000)):
            await server.publish_async(plant.step(step))
        last -= (budget % step) / speed                      # keep the remainder for the next round
        if plant.t - shown >= 600:
            shown = plant.t
            shots = sum(m.cycle_count for m in plant.machines)
            print(f"  plant time {plant.now:%H:%M:%S}  speed x{speed:g}  shots {shots}", flush=True)
        await asyncio.sleep(0.02)                            # the server answers its clients here


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
