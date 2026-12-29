"""Offline checks of the published journal and replay. No game or CLI needed."""
from pathlib import Path
import unittest

from review_loadouts import read_snapshots, render


class SpatialReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name("diagnostics") / "pool_review_043.json.gz"
        cls.data = read_snapshots([path])
        cls.replay, = cls.data["runs"]

    def test_alignment(self):
        run = self.replay
        self.assertEqual(run["sha256"], run["spatial_offers"]["sha256"])
        self.assertEqual(run["sha256"], run["journal"]["sha256"])
        entries = run["journal"]["entries"]
        self.assertEqual(len(entries), 1404)
        self.assertEqual(len(run["frames"]), len(entries) + 1)
        for entry, frame in zip(entries, run["frames"][1:]):
            self.assertEqual(entry["end_tick"], frame["tick"])
            self.assertEqual(entry["end_revision"], frame["revision"])
            self.assertNotIn("research", entry)
        self.assertTrue(any(f.get("research") for f in run["frames"]))
        self.assertIn("累计空间历史", render(self.data))

    def test_history_boundaries(self):
        entries = self.replay["journal"]["entries"]
        sent = [e for e in entries if "receipt" in e]
        self.assertEqual([e["step"] for e in sent], [382, 689, 927, 1165])
        for e in sent:
            self.assertEqual(e["actual"]["type"], "select_seeds")
            self.assertEqual(e["receipt"]["step"], e["step"] - 1)
            self.assertEqual(e["history"]["tick"], e["tick"])
            self.assertLessEqual(e["receipt"]["bytes"], 3072)
            for group in e["history"]["changes"]:
                self.assertTrue(all(step < e["step"] for _, step, _ in group[2][1]))
