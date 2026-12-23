"""A small OPC UA client: walk the address space of a server and print it as a tree.

    python -m datalayer.browse                      the whole tree below Objects, once
    python -m datalayer.browse --watch IMM-01       the values below IMM-01, refreshed every second
    python -m datalayer.browse --all                also the nodes every server has (the Server object)
"""
import argparse
import logging
import time

from asyncua import ua
from asyncua.sync import Client

from . import tags


def show(value):
    return f"{value:.2f}" if isinstance(value, float) else str(value)


def walk(node, ours, depth=0, lines=None, show_all=False):
    """Depth-first through the children of node. Returns the printed lines."""
    lines = [] if lines is None else lines
    for child in node.get_children():
        name = child.read_browse_name()
        if not show_all and name.NamespaceIndex != ours:          # skip what belongs to the server itself
            continue
        kind = child.read_node_class()
        text = "  " * depth + name.Name
        if kind == ua.NodeClass.Variable:
            unit = ""
            for prop in child.get_properties():
                if prop.read_browse_name().Name == "EngineeringUnit":
                    unit = " " + prop.read_value()
            lines.append(f"{text:<34}{show(child.read_value()):>10}{unit:<6}  {child.nodeid.to_string()}")
        else:
            lines.append(text)
            walk(child, ours, depth + 1, lines, show_all)
    return lines


def main():
    logging.getLogger("asyncua").setLevel(logging.ERROR)      # no notes about sessions and encryption
    p = argparse.ArgumentParser()
    p.add_argument("--endpoint", default=tags.ENDPOINT)
    p.add_argument("--watch", metavar="NAME", help="an object below Objects, e.g. IMM-01: print its values every second")
    p.add_argument("--all", action="store_true")
    args = p.parse_args()
    client = Client(args.endpoint)
    try:
        client.connect()
    except OSError:
        print(f"no OPC UA server at {args.endpoint} - start one first, e.g. ./scripts/plant step 8")
        client.tloop.stop()                                       # the client runs a thread of its own: end it
        return
    try:
        ours = client.get_namespace_index(tags.NAMESPACE)
        print(f"connected to {args.endpoint}   namespace {ours} = {tags.NAMESPACE}")
        root = client.nodes.objects
        if not args.watch:
            print("Objects")
            print("\n".join(walk(root, ours, 1, show_all=args.all)))
            return
        start = root.get_child(f"{ours}:{args.watch}")
        while True:
            print(f"--- {args.watch}  {time.strftime('%H:%M:%S')}")
            print("\n".join(walk(start, ours, 1)), flush=True)
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
