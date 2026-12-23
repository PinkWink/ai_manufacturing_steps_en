"""Two ways to get values from an OPC UA server: read them once, or subscribe and be told when they change.

    python -m datalayer.client read IMM-01.Process.Pressure PB-01.Setpoints.BoothHumidity
    python -m datalayer.client subscribe IMM-01.Process.Pressure IMM-01.LastShot.ShotNo
    python -m datalayer.client subscribe IMM-01.Process.Pressure --period 5000        one message every 5 s
    python -m datalayer.client subscribe IMM-01.Process.Pressure --period 5000 --queue 10
    python -m datalayer.client events                 every event of the plant: shots, inspections, panels, alarms
    python -m datalayer.client events PlantAlarm      only the events of this type
    python -m datalayer.client write IMM-01.Setpoints.CoolingTime 22
    python -m datalayer.client call IMM-02 Stop       call a method of an object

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


STANDARD = ("EventId", "EventType", "SourceNode", "SourceName", "Time", "ReceiveTime", "LocalTime", "Message", "Severity")


class EventPrinter:
    """The subscription calls event_notification() for every event the server sends."""

    def __init__(self, names):
        self.names, self.count = names, 0                     # NodeId of an event type -> its name

    def event_notification(self, event):
        self.count += 1
        kind = self.names.get(event.EventType, "?")
        hidden = set(STANDARD) | set(getattr(event, "internal_properties", ())) | {"internal_properties"}
        f = {k: v for k, v in vars(event).items() if k not in hidden and v is not None}      # the fields of this event type
        if kind == "PlantAlarm":
            text = f"{f['Equipment']:<7} {f['Alarm']:<19} {f['State']:<8} severity {event.Severity}   {event.Message.Text}"
        elif kind == "ShotFinished":
            text = f"{f['MachineId']:<7} shot {f['ShotNo']}   cycle {f['CycleTime']:.1f} s   mold {f['MoldTemperature']:.1f} degC"
        elif kind == "PartInspected":
            text = f"{f['StationId']:<7} part {f['InspectNo']} from {f['MachineId']}   {f['Result']}   {f['DefectType']}"
        elif kind == "PanelPainted":
            text = f"{f['BoothId']:<7} panel {f['PanelNo']}   {f['Result']}   {f['DefectType']}"
        else:
            text = "  ".join(f"{k} {show(v)}" for k, v in f.items())
        print(f"{clock(event.Time)}  {kind:<14} {text}", flush=True)


def events(client, ns, wanted, seconds):
    plant = client.nodes.objects.get_child([f"{ns}:AppliancePlant"])       # the object that sends the events
    base = client.get_node(ua.NodeId(ua.ObjectIds.BaseEventType))
    types = {t.read_browse_name().Name: t for t in base.get_children() if t.nodeid.NamespaceIndex == ns}
    unknown = [w for w in wanted if w not in types]
    if unknown:
        print(f"no event type named {unknown[0]} - the server has: {', '.join(types)}")
        return
    chosen = {name: t for name, t in types.items() if not wanted or name in wanted}
    printer = EventPrinter({t.nodeid: name for name, t in chosen.items()})
    subscription = client.create_subscription(500, printer)
    subscription.subscribe_events(plant, list(chosen.values()))
    print(f"waiting for events: {', '.join(chosen)}   Ctrl+C stops", flush=True)
    try:
        time.sleep(seconds)
    finally:
        print(f"{printer.count} events")
        subscription.delete()


def write(client, ns, name, text):
    node = client.get_node(ua.NodeId(name, ns))
    kind = node.read_data_type_as_variant_type()              # the client sends the type the tag has
    value = {ua.VariantType.Boolean: lambda t: t.lower() in ("true", "1", "on", "yes"),
             ua.VariantType.Int32: int, ua.VariantType.Double: float}.get(kind, str)(text)
    before = node.read_value()
    node.write_value(ua.DataValue(ua.Variant(value, kind)))
    print(f"{name:<32}{show(before):>10}  ->  written {show(value)}")
    time.sleep(1.5)                                           # the plant takes the value at its next step
    print(f"{name:<32}{show(node.read_value()):>10}      the value the server holds now")


def call(client, ns, equipment, method):
    from .browse import find
    node = find(client.nodes.objects, ns, equipment)
    if node is None:
        print(f"no node named {equipment}")
        return
    print(f"{equipment}.{method}()  ->  {node.call_method(f'{ns}:{method}')}")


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
    p.add_argument("command", choices=["read", "subscribe", "events", "write", "call"])
    p.add_argument("tags", nargs="*", metavar="TAG", help="e.g. IMM-01.Process.Pressure; for events: event types")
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
        if args.command == "events":
            events(client, ns, args.tags, args.seconds)
        elif args.command in ("write", "call"):
            if len(args.tags) != 2:
                print("write needs a tag and a value, call needs an object and a method")
            else:
                (write if args.command == "write" else call)(client, ns, *args.tags)
        elif not args.tags:
            print("name at least one tag, e.g. IMM-01.Process.Pressure")
        elif args.command == "read":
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
