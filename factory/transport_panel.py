"""The panel of episode 17: the mobile robot, its path and the totes (omni.ui)."""
from plant import layout
from .panels import CYAN, GRAY, GREEN, WHITE, _title


class TransportPanel:
    def __init__(self, plant, transport, args, views, set_view, tries=None):
        import omni.ui as ui
        self.plant, self.transport = plant, transport
        self.window = ui.Window("Mobile robot MR-01", width=500, height=1000)
        big = {"font_size": 18}
        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=5, height=0):
                    with ui.HStack(height=28, spacing=4):
                        ui.Label("View", width=60)
                        for name in views:
                            ui.Button(name.capitalize(), clicked_fn=lambda n=name: set_view(n))
                    with ui.HStack(height=26, spacing=4):
                        ui.Label("Speed", width=60)
                        self.speed = ui.FloatSlider(min=1, max=20, step=1)
                        self.speed.model.set_value(args.speed)
                        self.speed.model.add_value_changed_fn(lambda mdl: setattr(args, "speed", mdl.as_float))
                        for n in (1, 5, 10):
                            ui.Button(f"x{n}", width=44, clicked_fn=lambda n=n: self.speed.model.set_value(float(n)))
                    self.clock = ui.Label("", height=24, style={"color": CYAN, **big})
                    _title(ui, "Robot")
                    self.rows = {}
                    for key, text in (("state", "State"), ("edge", "Edge"), ("pos", "Position"), ("load", "Load"),
                                      ("distance", "Distance driven")):
                        with ui.HStack(height=24):
                            ui.Label(text, width=170)
                            self.rows[key] = ui.Label("", style=big)
                    with ui.HStack(height=28, spacing=4):
                        ui.Label("Try", width=60)
                        for text, fn in tries or [("Call the robot now", transport.call)]:
                            ui.Button(text, clicked_fn=lambda fn=fn: fn())      # a function of our own: omni.ui keeps it alive
                    _title(ui, "Totes")
                    for key, text in (("tote", "Parts in the tote"), ("full", "Full totes waiting"), ("delivered", "Totes delivered")):
                        with ui.HStack(height=24):
                            ui.Label(text, width=170)
                            self.rows[key] = ui.Label("", style=big)
                    _title(ui, "Path: nodes (m)")
                    for name, (x, y, what) in layout.PATH_NODES.items():
                        with ui.HStack(height=22):
                            ui.Label(name, width=60, style={"color": CYAN, **big})
                            ui.Label(f"x {x:6.1f}   y {y:5.1f}", width=190)
                            ui.Label(what, style={"color": WHITE})
                    _title(ui, "Path: edges (m)")
                    for a, b in layout.PATH_EDGES:
                        with ui.HStack(height=22):
                            ui.Label(f"{a} -> {b}", width=120, style={"color": CYAN})
                            ui.Label(f"{transport.graph.length(a, b):5.1f}", style={"color": GRAY})
                    _title(ui, "Injection line")
                    with ui.HStack(height=22):
                        ui.Label("Shots / good parts", width=170)
                        self.rows["line"] = ui.Label("", style=big)

    def update(self):
        plant, t, rows = self.plant, self.transport, self.rows
        self.clock.text = f"Plant time  {plant.now:%H:%M:%S}"
        x, y, yaw = t.pose
        rows["state"].text = t.state
        rows["state"].style = {"font_size": 18, "color": GREEN if t.state == "driving" else WHITE}
        rows["edge"].text = t.edge if t.target else f"at {t.node}  {t.graph.label[t.node]}"
        rows["pos"].text = f"x {x:5.1f}   y {y:5.1f}   heading {yaw:4.0f} deg"
        rows["load"].text = "one tote" if t.loaded else "empty"
        rows["distance"].text = f"{t.distance:6.1f} m"
        rows["tote"].text = f"{t.tote_parts} / {layout.TOTE_SIZE}"
        rows["full"].text = str(t.full_totes)
        rows["delivered"].text = str(t.delivered)
        shots = sum(m.cycle_count for m in plant.machines)
        rows["line"].text = f"{shots} / {sum(m.good_count for m in plant.machines)}"
