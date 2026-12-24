"""Episode 32: take pictures in the paint inspection cell and store them with their labels.

    collector = Collector(cell, "data/images/paint")
    collector.start(600)
    while collector.left: image, row = collector.step()

Files:  <folder>/000000_good.png ...   and   <folder>/labels.csv  (one row for each picture)
"""
import csv
from pathlib import Path

import numpy as np

from plant import process as pm

KINDS = ("good",) + pm.PAINT_DEFECTS                      # the labels: good, sag, pinhole

COLUMNS = ("file", "label", "light", "balance", "backdrop", "shift_x", "shift_z", "angle", "marks")


class Collector:
    def __init__(self, cell, folder, seed=32, swing=1.0, defects=KINDS[1:]):
        self.cell, self.folder, self.swing, self.defects = cell, Path(folder), swing, tuple(defects)
        self.labels = self.folder / "labels.csv"
        self.counts = {kind: 0 for kind in ("good",) + self.defects}
        if self.labels.exists():                                     # go on after the pictures that are there
            with open(self.labels) as f:
                for row in csv.DictReader(f):
                    self.counts[row["label"]] = self.counts.get(row["label"], 0) + 1
        self.rng = np.random.default_rng(seed + self.total)          # the same seed gives the same series of panels
        self.left = 0

    @property
    def total(self):
        return sum(self.counts.values())

    def start(self, count):
        self.left = int(count)

    def stop(self):
        self.left = 0

    def step(self):
        """One picture: a new random panel, the photo, the file, the row. Returns (image, row)."""
        from PIL import Image
        if self.swing != 1.0 or self.defects != KINDS[1:]:
            what = self.cell.randomize(self.rng, swing=self.swing, defects=self.defects)
        else:
            what = self.cell.randomize(self.rng)
        image = self.cell.capture()
        name = f"{self.total:06d}_{what['kind']}.png"
        self.folder.mkdir(parents=True, exist_ok=True)
        Image.fromarray(image).save(self.folder / name)
        row = dict(file=name, label=what["kind"], **{c: what[c] for c in COLUMNS[2:]})
        new = not self.labels.exists()
        with open(self.labels, "a", newline="") as f:
            writer = csv.DictWriter(f, COLUMNS)
            if new:
                writer.writeheader()
            writer.writerow(row)
        self.counts[what["kind"]] = self.counts.get(what["kind"], 0) + 1
        self.left -= 1
        return image, row
