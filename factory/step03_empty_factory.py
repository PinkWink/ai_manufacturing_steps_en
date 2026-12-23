"""Episode 3 - An empty factory: the building, the lights, the axes and the places where equipment will stand.

Run:  ~/isaacsim/python.sh factory/step03_empty_factory.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory import floorplan  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.panels import HallPanel  # noqa: E402
from factory.shapes import Kit  # noqa: E402

kit = Kit(stage)
build_hall(kit)                                    # the building, the lights, the aisle lines
labels = fa.Labels()
floorplan.build_floor_plan(kit, labels)            # axes and one outline per station
VIEWS.update(floorplan.views())
fa.set_camera(*VIEWS["overview"])
if not args.headless:
    panel = HallPanel(VIEWS, lambda name: fa.set_camera(*VIEWS[name]), floorplan.stations())
    fa.hide_editor_windows(panel.window)

fa.run(lambda dt: None, args, VIEWS)
app.close()
