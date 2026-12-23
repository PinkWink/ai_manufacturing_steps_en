"""Episode 3: where everything will stand. Coordinate axes at the origin and one outline on the floor
for each piece of equipment that later episodes bring in. Only the empty factory shows these marks."""
from plant import layout

from .conveyor import BELT_X0, BELT_X1
from .hydraulic import POS as PUMP_POS
from .paint import BOOTH_X0, BOOTH_X1, RAIL_Y

RED, GREEN, BLUE, CYAN, WHITE = (0.9, 0.12, 0.1), (0.1, 0.75, 0.15), (0.15, 0.35, 0.95), (0.2, 0.85, 0.95), (1, 1, 1)


def stations():
    """name -> (x0, y0, x1, y1, episode): the footprint of each piece of equipment on the floor, in meters."""
    out = {m: (x - 0.95, 1.5, x + 0.95, 7.2, 4 if i == 0 else 5) for i, (m, x) in enumerate(layout.MACHINE_X.items())}
    out["HU-01"] = (PUMP_POS[0] - 0.9, PUMP_POS[1] - 0.8, PUMP_POS[0] + 0.9, PUMP_POS[1] + 0.8, 5)
    out["Conveyor"] = (BELT_X0, -0.45, BELT_X1, 0.45, 5)
    out["Inspection"] = (layout.INSPECT_X - 0.8, -1.1, layout.INSPECT_X + 0.8, 1.1, 6)
    out["Paint booth"] = (BOOTH_X0, RAIL_Y - 1.6, BOOTH_X1, RAIL_Y + 1.6, 7)
    return out


def views():
    """Camera views for the empty factory: the whole line, along the line, the molding area from above, the origin."""
    return {"overview": ((1.0, -27.0, 12.0), (1.0, 2.5, 1.5)),
            "floor": ((-17.0, -11.0, 7.0), (-2.0, 2.0, 0.5)),
            "plan": ((-5.5, -12.0, 9.4), (-5.5, 2.5, 0.0)),
            "origin": ((4.2, -5.2, 3.4), (-0.4, 1.2, 0.4))}


def build_floor_plan(kit, labels):
    """Axes at the origin, and a labeled outline for every station."""
    for name, size, pos, color in (("X", (2.0, 0.05, 0.05), (1.0, 0, 0.03), RED),
                                   ("Y", (0.05, 2.0, 0.05), (0, 1.0, 0.03), GREEN),
                                   ("Z", (0.05, 0.05, 2.0), (0, 0, 1.0), BLUE)):
        kit.box(f"/World/FloorPlan/Axis{name}", size, pos, color=color)
    kit.sphere("/World/FloorPlan/Origin", 0.09, (0, 0, 0.05), color=WHITE)
    labels.add("axis/x", "X", (2.25, 0, 0.15), 24, RED)
    labels.add("axis/y", "Y", (0, 2.25, 0.15), 24, GREEN)
    labels.add("axis/z", "Z", (0, 0, 2.25), 24, BLUE)
    labels.add("axis/o", "origin (0, 0, 0)", (-0.3, -1.25, 0.2), 18)
    w = 0.07
    for name, (x0, y0, x1, y1, episode) in stations().items():
        p = "/World/FloorPlan/" + name.replace("-", "_").replace(" ", "_")
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for j, (size, pos) in enumerate((((x1 - x0, w, 0.01), (cx, y0, 0.008)), ((x1 - x0, w, 0.01), (cx, y1, 0.008)),
                                         ((w, y1 - y0, 0.01), (x0, cy, 0.008)), ((w, y1 - y0, 0.01), (x1, cy, 0.008)))):
            kit.box(f"{p}/Edge{j}", size, pos, color=CYAN)
        labels.add("station/" + name, name, (cx, cy, 0.9), 22, CYAN)
        labels.add("station/" + name + "/ep", f"episode {episode}", (cx, cy, 0.45), 16)
