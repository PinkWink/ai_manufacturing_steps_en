import csv

import numpy as np

from factory.collect import COLUMNS, KINDS, Collector


class FakeCell:
    """Stands in for the cell in Isaac Sim: it chooses a kind and returns a gray picture."""

    def randomize(self, rng):
        self.kind = str(rng.choice(KINDS))
        return dict(kind=self.kind, light=1.0, balance=1.0, backdrop="gray", shift_x=0.0, shift_z=0.0, angle=0.0, marks=0 if self.kind == "good" else 2)

    def capture(self):
        return np.full((8, 8, 3), 100 + KINDS.index(self.kind), np.uint8)


def rows(folder):
    with open(folder / "labels.csv") as f:
        return list(csv.DictReader(f))


def test_files_and_labels(tmp_path):
    collector = Collector(FakeCell(), tmp_path)
    collector.start(12)
    while collector.left:
        image, row = collector.step()
    found = rows(tmp_path)
    assert len(found) == 12 and tuple(found[0]) == COLUMNS and collector.total == 12
    assert sorted(p.name for p in tmp_path.glob("*.png")) == sorted(r["file"] for r in found)
    assert all(r["file"] == f"{i:06d}_{r['label']}.png" for i, r in enumerate(found))
    assert sum(collector.counts.values()) == 12 and collector.counts["good"] == sum(r["label"] == "good" for r in found)


def test_goes_on_after_the_pictures_that_are_there(tmp_path):
    first = Collector(FakeCell(), tmp_path)
    first.start(5)
    while first.left:
        first.step()
    second = Collector(FakeCell(), tmp_path)                 # a new run in the same folder
    assert second.total == 5
    second.start(3)
    while second.left:
        second.step()
    found = rows(tmp_path)
    assert len(found) == 8 and found[5]["file"].startswith("000005_") and len(list(tmp_path.glob("*.png"))) == 8


def test_same_seed_same_series(tmp_path):
    labels = []
    for name in ("a", "b"):
        collector = Collector(FakeCell(), tmp_path / name, seed=7)
        collector.start(10)
        while collector.left:
            collector.step()
        labels.append([r["label"] for r in rows(tmp_path / name)])
    assert labels[0] == labels[1]
