"""Two ways to get values from an OPC UA server: read them once, or subscribe and be told when they change.

    python -m datalayer.client read IMM-01.Process.Pressure PB-01.Setpoints.BoothHumidity
    python -m datalayer.client subscribe IMM-01.Process.Pressure IMM-01.LastShot.ShotNo
    python -m datalayer.client subscribe IMM-01.Process.Pressure --period 5000        one message every 5 s
    python -m datalayer.client subscribe IMM-01.Process.Pressure --period 5000 --queue 10

A tag is written as <equipment>.<group>.<tag>, the string of its NodeId.
"""
import argparse
import logging
import time

from asyncua import ua
from asyncua.sync import Client

from . import tags


def show(value):
    return f"{value:.2f}" if isinstance(value, float) else str(value)


def clock(stamp):
    return f"{stamp:%H:%M:%S}" if stamp else "--:--:--"


class Printer:
    """The subscription calls datachange_notification() for every value the server sends."""

    def __init__(self):
        self.start, self.count = time.monotonic(), 0

    def datachange_notification(self, node, value, data):
        self.count += 1
        item = data.monitored_item.Value                      # the value with its status and its timestamps
        print(f"{time.monotonic() - self.start:7.1f} s   {node.nodeid.Identifier:<32}{show(value):>10}"
              f"   plant time {clock(item.SourceTimestamp)}", flush=True)


def read(client, ns, names):
    for name in names:
        node = client.get_node(ua.NodeId(name, ns))
        item = node.read_data_value()                         # one request, one answer
        print(f"{name:<32}{show(item.Value.Value):>10}   {item.StatusCode.name:<6} plant time {clock(item.SourceTimestamp)}")


def subscribe(client, ns, names, period_ms, queue, seconds):
    printer = Printer()
    subscription = client.create_subscription(period_ms, printer)          # the server sends every period_ms
    nodes = [client.get_node(ua.NodeId(name, ns)) for name in names]
    subscription.subscribe_data_change(nodes, queuesize=queue)             # one monitored item for each node
    print(f"subscribed to {len(nodes)} tags, publishing interval {period_ms} ms, queue size {queue}   Ctrl+C stops", flush=True)
    try:
        time.sleep(seconds)                                   # nothing to do here: the values arrive in the handler
    finally:
        took = time.monotonic() - printer.start
        print(f"{printer.count} values in {took:.0f} s")
        subscription.delete()


def main():
    logging.getLogger("asyncua").setLevel(logging.ERROR)
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["read", "subscribe"])
    p.add_argument("tags", nargs="+", metavar="TAG", help="e.g. IMM-01.Process.Pressure")
    p.add_argument("--endpoint", default=tags.ENDPOINT)
    p.add_argument("--period", type=int, default=1000, help="publishing interval in ms")
    p.add_argument("--queue", type=int, default=1, help="values the server keeps for each tag between two messages")
    p.add_argument("--seconds", type=float, default=3600.0, help="stop by itself after this time")
    args = p.parse_args()
    client = Client(args.endpoint)
    try:
        client.connect()
    except OSError:
        print(f"no OPC UA server at {args.endpoint} - start one first, e.g. ./scripts/plant step 9")
        client.tloop.stop()
        return
    try:
        ns = client.get_namespace_index(tags.NAMESPACE)
        if args.command == "read":
            read(client, ns, args.tags)
        else:
            subscribe(client, ns, args.tags, args.period, args.queue, args.seconds)
    except ua.UaStatusCodeError as error:
        print(f"the server refused: {error}")
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
