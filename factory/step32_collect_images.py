"""Episode 32 - Collecting training images: a paint inspection cell with a camera, and many pictures with labels.

Run:  ./scripts/plant step 32                       look around, change the light, take pictures with the buttons
      ./scripts/plant step 32 --collect 600         take 600 pictures and quit (add --headless: no window)
      ... --swing 3 --out data/images/paint_swing   episode 33: a panel that swings, into a folder of its own
      ... --defects scratch --out data/images/paint_new   episode 36: a defect the earlier models never saw

The pictures go to data/images/paint/, with one row each in labels.csv.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
parser = argparse.ArgumentParser()
parser.add_argument("--collect", type=int, default=0, help="take this many pictures, then quit")
parser.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data" / "images" / "paint"))
parser.add_argument("--seed", type=int, default=32)
parser.add_argument("--defects", default="sag,pinhole", help="episode 36: scratch, a defect the earlier models never saw")
parser.add_argument("--swing", type=float, default=1.0, help="episode 33: 3 lets the panel move and turn three times as far")
own = parser.parse_known_args()[0]
app, stage = fa.start(headless=args.headless)

import numpy as np  # noqa: E402

from factory import paint, paint_inspection  # noqa: E402
from factory.collect import Collector  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.shapes import Kit  # noqa: E402

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
booth = paint.PaintBoothView(kit, labels)                 # the booth of episode 7 stands still: the panels come from there
cell = paint_inspection.PaintInspectionCell(kit, labels)
collector = Collector(cell, own.out, own.seed, own.swing, tuple(own.defects.split(",")))
rng = np.random.default_rng(own.seed)                     # for the buttons of the panel
VIEWS.update(paint_inspection.views())
fa.set_camera(*VIEWS["cell"])
panel = None
if not args.headless:
    from factory.collect_panel import CollectPanel  # noqa: E402
    panel = CollectPanel(cell, collector, rng, ("cell", "inside", "camera"), lambda name: fa.set_camera(*VIEWS[name]))
    fa.hide_editor_windows(panel.window)

if own.collect:
    collector.start(own.collect)


def tick(dt):
    if collector.left:
        image, row = collector.step()                     # one picture for each frame of the window
        if collector.total % 20 == 0 or not collector.left:
            print(f"{collector.total:>5} pictures   last: {row['file']}  light {row['light']:.2f}  backdrop {row['backdrop']}", flush=True)
        if panel:
            panel.show(image)
        if not collector.left:
            print(f"stored in {collector.folder}: " + ", ".join(f"{n} {kind}" for kind, n in collector.counts.items()), flush=True)
    elif panel and panel.dirty:                           # a button changed the cell: show what the camera sees now
        panel.dirty = False
        panel.show(cell.capture())
    if panel:
        panel.update()


if own.collect and args.headless:                         # no window: only take the pictures
    while collector.left:
        tick(0.0)
else:
    fa.run(tick, args, VIEWS)
app.close()
