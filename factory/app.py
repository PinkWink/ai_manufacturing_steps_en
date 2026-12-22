"""Start Isaac Sim and the few things every step of the factory needs: a stage, a camera, labels.

Call start() first. Isaac Sim modules can only be imported after the app is running.
"""
import argparse

app = None


def arguments(**defaults):
    """Command-line options shared by every step."""
    p = argparse.ArgumentParser()
    p.add_argument("--speed", type=float, default=defaults.get("speed", 1.0), help="plant seconds per real second")
    p.add_argument("--headless", action="store_true", help="no window (for tests)")
    p.add_argument("--shot", default=None, help="save one picture of the viewport to this file, then quit")
    p.add_argument("--after", type=float, default=20.0, help="with --shot: plant seconds to run before the picture")
    p.add_argument("--view", default=None, help="with --shot: name of the camera view")
    return p.parse_known_args()[0]


def start(headless=False, width=1920, height=1080):
    """Open Isaac Sim with an empty stage. Returns (app, stage)."""
    global app
    from isaacsim import SimulationApp
    app = SimulationApp({
        "headless": headless, "width": width, "height": height,
        "window_width": width, "window_height": height,
        "extra_args": ["--/app/viewport/grid/enabled=false",            # no ground grid
                       "--/persistent/app/viewport/displayOptions=0"],  # no axis gizmo, no camera icons
    })
    import carb
    import omni.usd
    settings = carb.settings.get_settings()
    for key, value in (("/rtx/post/aa/op", 3), ("/rtx/post/dlss/execMode", 2),       # DLSS, quality mode
                       ("/rtx/ambientOcclusion/enabled", True),
                       ("/rtx/reflections/enabled", True),
                       ("/rtx/indirectDiffuse/enabled", True),
                       ("/rtx/post/histogram/enabled", False),                       # no auto exposure
                       ("/rtx/post/tonemap/filmIso", 100.0)):
        settings.set(key, value)
    omni.usd.get_context().new_stage()
    for _ in range(10):
        app.update()
    return app, omni.usd.get_context().get_stage()


def set_camera(eye, target):
    from isaacsim.core.utils.viewports import set_camera_view
    set_camera_view(eye=list(eye), target=list(target), camera_prim_path="/OmniverseKit_Persp")


def hide_editor_windows(panel=None, fraction=0.27):
    """Close the editor windows we do not use and dock our panel to the right of the viewport."""
    import omni.ui as ui
    from omni.kit.viewport.utility import get_active_viewport_window
    for _ in range(5):                                 # windows can only be docked once they exist on screen
        app.update()
    for name in ("Stage", "Property", "Content", "Console", "Render Settings", "Layer",
                 "Semantics Schema Editor", "Simulation Settings", "Physics Authoring Toolbar"):
        ui.Workspace.show_window(name, False)
    viewport = ui.Workspace.get_window("Viewport")
    if panel is not None and viewport is not None:
        panel.dock_in(viewport, ui.DockPosition.RIGHT, fraction)
    get_active_viewport_window().viewport_api.fill_frame = True       # no black bars around the picture
    for _ in range(5):
        app.update()


def abgr(rgb, alpha=1.0):
    """(r, g, b) in 0..1 -> the 0xAABBGGRR integer omni.ui wants."""
    r, g, b = (int(max(0.0, min(1.0, c)) * 255) for c in rgb)
    return (int(alpha * 255) << 24) | (b << 16) | (g << 8) | r


class Labels:
    """Text that floats at a 3D position and always faces the camera."""

    def __init__(self):
        import omni.ui as ui
        from omni.ui import scene as sc
        from omni.kit.viewport.utility import get_active_viewport_window
        self._ui, self._sc, self.items = ui, sc, {}
        self.window = get_active_viewport_window()
        with self.window.get_frame("factory_labels"):
            self.view = sc.SceneView()
        self.window.viewport_api.add_scene_view(self.view)

    def add(self, key, text, pos, size=18, color=(1, 1, 1)):
        sc = self._sc
        with self.view.scene:
            with sc.Transform(transform=sc.Matrix44.get_translation_matrix(*pos)):
                with sc.Transform(look_at=sc.Transform.LookAt.CAMERA):
                    self.items[key] = sc.Label(text or " ", size=size, color=abgr(color),
                                               alignment=self._ui.Alignment.CENTER)

    def set(self, key, text):
        if self.items[key].text != text:
            self.items[key].text = text or " "


def run(tick, args, views=None):
    """The main loop. tick(dt) gets plant seconds; it is called once per rendered frame.

    With --shot the loop runs --after plant seconds, saves one picture and quits.
    """
    import time
    if args.shot:
        from omni.kit.viewport.utility import get_active_viewport, capture_viewport_to_file
        if args.view and views:
            set_camera(*views[args.view])
        t = 0.0
        while t < args.after:                         # fixed steps, so a test picture is repeatable
            tick(0.1)
            t += 0.1
            if int(t * 10) % 20 == 0:
                app.update()
        for _ in range(80):                           # let the renderer settle
            tick(0.0)
            app.update()
        capture_viewport_to_file(get_active_viewport(), args.shot)
        for _ in range(20):
            app.update()
        return
    last = time.perf_counter()
    while app.is_running():
        now = time.perf_counter()
        tick(min(now - last, 0.1) * args.speed)
        last = now
        app.update()
