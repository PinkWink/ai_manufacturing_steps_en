"""Episode 3 - An empty factory: the building, the lights and the floor lines. Nothing moves yet.

Run:  ~/isaacsim/python.sh factory/step03_empty_factory.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments()
app, stage = fa.start(headless=args.headless)

from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.shapes import Kit  # noqa: E402

kit = Kit(stage)
build_hall(kit)
fa.set_camera(*VIEWS["overview"])
if not args.headless:
    fa.hide_editor_windows()

fa.run(lambda dt: None, args, VIEWS)
app.close()
