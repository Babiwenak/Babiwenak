"""Offline regression tests. No emulator, requests or writes to user history."""

import json
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import air
import app
import discover
import hud
import model
import vision


class Scout(unittest.TestCase):
    def test_layout_changes_army(self):
        picks = [model.rank(p)[0] for p in model.DEMOS]
        self.assertEqual(
            [p["army"] for p in picks], [[0, 3, 2, 1], [6, 0, 0, 0], [3, 1, 1, 1]]
        )
        self.assertEqual([p["lane"] for p in picks], ["SW", "NW", "NE"])

    def test_limits(self):
        for n in range(1, 7):
            for plan in model.rank(model.DEMOS[1], n, [False, True, True, True]):
                self.assertEqual(sum(plan["army"]), n)
                self.assertFalse(plan["army"][0])
        with self.assertRaises(ValueError):
            model.rank([["Wall", 0, 0]])
        with self.assertRaises(ValueError):
            model.rank(model.DEMOS[0], allowed=[False] * 4)

    def test_learning(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE attacks(id INTEGER PRIMARY KEY,data TEXT UNIQUE)")
        base = model.DEMOS[0]
        b = {"army": [6, 0, 0, 0], "n": 6, "lane": "NW", "result": 100, "points": base}
        app.save(db, b)
        self.assertEqual(
            model.rank(base, history=app.history(db))[0]["army"], b["army"]
        )
        with self.assertRaises(ValueError):
            app.save(db, b)
        with self.assertRaises(ValueError):
            app.save(db, {**b, "result": 200})

    def test_vision(self):
        img = np.random.default_rng(2).integers(0, 256, (360, 640, 3), dtype=np.uint8)
        points = [["Both", 0.5, 0.5]]
        self.assertEqual(vision.locate(img, vision.patches(img, points)), points)
        self.assertTrue(0 <= hud.confidence(img) <= 1)
        self.assertEqual(len(hud.weights()), 73)

    def test_pinned_clips(self):
        with (
            TemporaryDirectory() as name,
            patch.object(discover, "HOME", Path(name)),
            patch.object(discover, "FEED", Path(name) / "queue.json"),
        ):
            old = discover.queue()
            labels = json.loads(Path(__file__).with_name("labels.json").read_text())
            for video in old[:7]:
                self.assertEqual(labels[video["id"]]["battle"], video["picks"])
            item = {
                "videoRenderer": {
                    "videoId": old[0]["id"],
                    "title": {"runs": [{"text": "Builder Base attack"}]},
                }
            }
            with patch.object(discover, "read_page", return_value=[item, item]):
                self.assertEqual(discover.refresh("test"), (1, len(old)))
            self.assertEqual(discover.queue()[0], old[0])

    def test_dry_run(self):
        plan = {"army": [1, 0, 0, 0], "lane": "NW", "units": model.UNITS}
        cal = {
            "size": [100, 60],
            "slots": [{"select": [20, 56], "switch": [20, 48]}],
            "picker": {"Baby Dragon": [20, 30]},
            "drops": {"NW": [[30, 15]]},
        }
        self.assertEqual(
            air.sequence(plan, cal), [[20, 48], [20, 30], [20, 56], [30, 15]]
        )
        cal["size"] = [20, 20]
        with self.assertRaises(ValueError):
            air.sequence(plan, cal)


if __name__ == "__main__":
    unittest.main()
