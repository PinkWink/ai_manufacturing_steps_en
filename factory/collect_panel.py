"""The panel of episode 32: the paint inspection cell, its camera picture and the collection (omni.ui)."""
import numpy as np

from .paint_inspection import BACKDROPS, KINDS
from .panels import CYAN, GRAY, GREEN, WHITE, _title

LIGHTS = (("Dim", 0.6), ("Normal", 1.0), ("Bright", 1.4))


class CollectPanel:
    def __init__(self, cell, collector, rng, views, set_view):
        import omni.ui as ui
        self.cell, self.collector, self.rng = cell, collector, rng
        self.dirty = True                                # the picture has to be taken again
        self.window = ui.Window("Paint inspection VI-02", width=500, height=1000)
        big = {"font_size": 18}

        def row(text, buttons, width=60):
            with ui.HStack(height=28, spacing=4):
                ui.Label(text, width=width)
                for name, fn in buttons:
                    ui.Button(name, width=ui.Fraction(1), clicked_fn=lambda fn=fn: fn())      # a function of our own: omni.ui keeps it alive

        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=5, height=0):
                    row("View", [(name.capitalize(), lambda n=name: set_view(n)) for name in views])
                    _title(ui, "The cell")
                    row("Walls", [("Open", lambda: self._do(cell.open, True)), ("Close", lambda: self._do(cell.open, False))])
                    row("Panel", [(kind.capitalize(), lambda k=kind: self._do(cell.new_panel, rng, k)) for kind in KINDS])
                    row("Light", [(name, lambda v=value: self._do(cell.set_light, v)) for name, value in LIGHTS])
                    row("Back", [(name.capitalize(), lambda n=name: self._do(cell.set_backdrop, n)) for name in BACKDROPS])
                    row("All", [("Everything at random", lambda: self._do(cell.randomize, rng))])
                    _title(ui, "The camera: 256 x 256 pixels")
                    self.provider = ui.ByteImageProvider()
                    with ui.HStack(height=326):
                        ui.Spacer(width=60)
                        ui.ImageWithProvider(self.provider, width=320, height=320)
                    self.rows = {}
                    for key, text in (("kind", "Label"), ("light", "Light"), ("backdrop", "Backdrop"), ("pose", "Position")):
                        with ui.HStack(height=22):
                            ui.Label(text, width=120)
                            self.rows[key] = ui.Label("", style=big)
                    _title(ui, "Collect pictures")
                    row("Take", [("20", lambda: collector.start(20)), ("600", lambda: collector.start(600)),
                                 ("Stop", collector.stop)])
                    for key, text in (("left", "Still to take"), ("total", "Pictures stored"), ("counts", "Good / sag / pinhole"), ("folder", "Folder")):
                        with ui.HStack(height=22):
                            ui.Label(text, width=170)
                            self.rows[key] = ui.Label("", style=big if key != "folder" else {"color": GRAY})
                    self.rows["folder"].text = "/".join(collector.folder.parts[-3:])           # a long path would make the panel wider

    def _do(self, fn, *args):
        fn(*args)
        self.dirty = True

    def show(self, image):
        """Put a picture of the camera into the panel. image: uint8, height x width x 3."""
        h, w = image.shape[:2]
        rgba = np.dstack([image, np.full((h, w), 255, np.uint8)])
        self.provider.set_bytes_data(rgba.flatten().tolist(), [w, h])

    def update(self):
        s, c = self.cell.state, self.collector
        self.rows["kind"].text = s["kind"].upper() + (f"   ({s['marks']} marks)" if s["marks"] else "")
        self.rows["kind"].style = {"font_size": 18, "color": GREEN if s["kind"] == "good" else 0xFF4444FF}
        self.rows["light"].text = f"{s['light']:.2f}   left / right {s['balance']:.2f}"
        self.rows["backdrop"].text = s["backdrop"]
        self.rows["pose"].text = f"x {s['shift_x'] * 1000:+.0f} mm   z {s['shift_z'] * 1000:+.0f} mm   {s['angle']:+.1f} deg"
        self.rows["left"].text = str(c.left)
        self.rows["left"].style = {"font_size": 18, "color": CYAN if c.left else WHITE}
        self.rows["total"].text = str(c.total)
        self.rows["counts"].text = "  /  ".join(str(c.counts.get(k, 0)) for k in KINDS)
