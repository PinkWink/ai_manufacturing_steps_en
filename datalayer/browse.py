"""A small OPC UA client: walk the address space of a server and print it as a tree.

    python -m datalayer.browse                      the whole tree below Objects, once
    python -m datalayer.browse --watch IMM-01       the values below IMM-01, refreshed every second
    python -m datalayer.browse --depth 3            only the first three levels
    python -m datalayer.browse --under PB-01        only the tree below the node named PB-01
    python -m datalayer.browse --types              the data type of each variable instead of its NodeId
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


def find(node, ours, name):
    """The first node below `node` with this browse name, searched level by level. None if there is none."""
    level = [node]
    while level:
        below = []
        for n in level:
            for child in n.get_children():
                browse_name = child.read_browse_name()
                if browse_name.NamespaceIndex != ours:
                    continue
                if browse_name.Name == name:
                    return child
                if child.read_node_class() == ua.NodeClass.Object:
                    below.append(child)
        level = below
    return None


def walk(node, ours, depth=0, lines=None, show_all=False, max_depth=99, types=False):
    """Depth-first through the children of node. Returns the printed lines."""
    lines = [] if lines is None else lines
    if depth > max_depth:
        return lines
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
            last = child.read_data_type_as_variant_type().name if types else child.nodeid.to_string()
            lines.append(f"{text:<34}{show(child.read_value()):>10}{unit:<6}  {last}")
        else:
            lines.append(text)
            walk(child, ours, depth + 1, lines, show_all, max_depth, types)
    return lines


def main():
    logging.getLogger("asyncua").setLevel(logging.ERROR)      # no notes about sessions and encryption
    p = argparse.ArgumentParser()
    p.add_argument("--endpoint", default=tags.ENDPOINT)
    p.add_argument("--watch", metavar="NAME", help="an object, e.g. IMM-01: print its values every second")
    p.add_argument("--under", metavar="NAME", help="print only the tree below this object, e.g. PB-01")
    p.add_argument("--depth", type=int, default=99, help="how many levels to print")
    p.add_argument("--types", action="store_true", help="show the data type instead of the NodeId")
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
        name = args.watch or args.under
        start = find(root, ours, name) if name else root
        if start is None:
            print(f"no node named {name}")
            return
        if not args.watch:
            print(name or "Objects")
            print("\n".join(walk(start, ours, 1, show_all=args.all, max_depth=args.depth, types=args.types)))
            return
        while True:
            print(f"--- {args.watch}  {time.strftime('%H:%M:%S')}")
            print("\n".join(walk(start, ours, 1, types=args.types)), flush=True)
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
