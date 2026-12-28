"""Offline checks for the portable run and its frozen knowledge receipts."""
from pathlib import Path
import json
from unittest import TestCase, skipUnless

from review_loadouts import read_snapshots, render, task041
from summarize_survival import summarize

HERE = Path(__file__).resolve().parent
LOGS = HERE.parents[1] / "logs"
GAME = LOGS / "task041/game.jsonl"
PORTABLE = HERE / "diagnostics/pool_review_041.json.gz"


class KnowledgeReview(TestCase):
    def test_snapshot_and_isolation(self):
        data = read_snapshots([PORTABLE])
        run, = data["runs"]
        frames = run["frames"]
        self.assertEqual(run["task"], "041")
        self.assertEqual(run["result"]["reason"], "flag_limit")
        self.assertEqual(len(frames), 1446)
        self.assertEqual(len(run["decks"]), 5)
        self.assertEqual(len(run["continuation"]["saves"]), 5)
        self.assertEqual(frames[-1]["wave"]["flags_completed"], 10)
        refs = []
        for index, frame in enumerate(frames[1:], 1):
            action, = frame["confirmed"]
            self.assertEqual(action["step"], index)
            k = action["knowledge"]
            self.assertEqual(k["call"], index)
            self.assertLessEqual(k["bytes"], 1600)
            self.assertEqual(k["bytes"], len(k["fragment"].encode()))
            if k["fragment"]:
                payload = json.loads("{" + k["fragment"][1:] + "}")["mechanics"]
                self.assertEqual(payload["facts"].keys(), k["used"].keys())
                self.assertEqual(set(payload), {"note", "facts"})
            for lines in frame.get("research", {}).values():
                refs.extend(lines)
        self.assertEqual(sorted(refs), list(range(2, 25500)))
        page = render(data)
        self.assertIn("独立研究记录", page)
        self.assertNotIn("fetch(", page)

    @skipUnless(GAME.is_file() and GAME.with_name("native.jsonl").is_file(), "Local research files")
    def test_real_trajectory(self):
        report = summarize(GAME)
        self.assertEqual(report["result"]["model_calls"], 1445)
        self.assertEqual(task041(LOGS), read_snapshots([PORTABLE]))
