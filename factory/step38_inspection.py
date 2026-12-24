"""Episode 38 - the model back in the factory: every painted panel is photographed and judged.

Run:  ./scripts/plant up mqtt
      ./scripts/plant step 38          then, in a second terminal:  ./scripts/plant inspect

Painted panels leave the booth of episode 7 and enter the inspection cell of episode 32. The camera takes a picture
and sends it over MQTT. The networks do not run in here: the inspector is a program of its own (ml/inspect.py).
This step shows the picture and the verdict that comes back.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import app as fa  # noqa: E402

args = fa.arguments(speed=5.0)
app, stage = fa.start(headless=args.headless)

import numpy as np  # noqa: E402

from factory import paint, paint_inspection  # noqa: E402
from factory.app import abgr  # noqa: E402
from factory.hall import VIEWS, build_hall  # noqa: E402
from factory.inspect_link import InspectionLink  # noqa: E402
from factory.shapes import Kit  # noqa: E402
from plant.sim import Plant  # noqa: E402

# only the paint line runs in this step
plant = Plant(machines=0, conveyor=False, inspection=False, paint=True, hydraulic=False)

kit = Kit(stage)
build_hall(kit)
labels = fa.Labels()
booth = paint.PaintBoothView(kit, labels)
cell = paint_inspection.PaintInspectionCell(kit, labels)
labels.add("VI-02/verdict", "", (paint_inspection.X, paint_inspection.Y - 1.2, paint_inspection.HEIGHT + 1.0), 22)
link = InspectionLink()
rng = np.random.default_rng(38)
made = {}                                    # panel number -> what the booth made of it: none, sag, pinhole
waiting = {}                                 # panel number -> the label of a picture that has no verdict yet
scratch_next = [False]
VIEWS.update(paint.views())
VIEWS.update(paint_inspection.views())
fa.set_camera(*VIEWS["cell"])
panel = None
if not args.headless:
    from factory.inspect_panel import InspectPanel  # noqa: E402
    panel = InspectPanel(plant, args, ("cell", "paint", "exit"), lambda name: fa.set_camera(*VIEWS[name]),
                         scratch=lambda: scratch_next.__setitem__(0, True))
    fa.hide_editor_windows(panel.window)
RED, GREEN = abgr((1.0, 0.3, 0.3)), abgr((0.3, 0.9, 0.4))


def tick(dt):
    events = plant.step(dt)
    for e in events:
        if e["type"] == "paint":
            made[e["panel_no"]] = e["defect"]
    for number in booth.update(plant, events, dt):          # panels that reached the end of the rail: into the cell
        kind = made.pop(number, "none")                      # what the booth made of this panel
        kind = "good" if kind == "none" else kind
        if scratch_next[0]:
            kind, scratch_next[0] = "scratch", False
        cell.new_panel(rng, kind)
        image = cell.capture()                               # the picture: rendered by Isaac Sim
        link.send(number, plant.now, image)                  # ... and out to the inspector
        waiting[number] = kind
        print(f"{plant.now:%H:%M:%S}  VI-02  panel {number:>4}  picture sent   (the simulation made: {kind})", flush=True)
        if panel:
            panel.show(number, kind, image)
    for v in link.verdicts():                                # what the inspector says
        kind = waiting.pop(v["panel_no"], None)
        if kind is None:
            continue
        labels.set("VI-02/verdict", f"panel {v['panel_no']}: " + ("ALARM  " + v["cnn"] if v["alarm"] else "ok"))
        labels.items["VI-02/verdict"].color = RED if v["alarm"] else GREEN
        if panel:
            panel.verdict(v, kind)
    if panel:
        panel.update()


try:
    fa.run(tick, args, VIEWS)
finally:
    link.close()
app.close()
