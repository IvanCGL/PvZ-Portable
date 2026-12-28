"""No real requests. Test the four frozen boundaries, quoting, and experimental controls."""
import gzip
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import counterfactual as cf


def option(seed, row, col):
    return dict(purpose="测试", plan="示例", targets=[dict(type=seed, row=row, col=col)])


@unittest.skipUnless(shutil.which("node"), "Node for offline spatial module")
class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replay, = json.loads(gzip.decompress(cf.REPLAY.read_bytes()))["runs"]
        cls.inputs = cf.viewer_inputs([cls.replay])

    def test_schema(self):
        spec = cf.proposal_schema(self.inputs["mechanics"])
        answer = dict(goal="a", problem="b", planned_use="c", options=[option("sunflower", 1, 5)])
        cf.validate(answer, spec)
        cf.validate(dict(answer, options=[]), spec)
        with self.assertRaises(ValueError):
            cf.validate(dict(answer, options=[option("sunflower", 6, 2)]), spec)
        judge = cf.judge_schema(1)
        result = dict.fromkeys(judge["required"], "说明")
        result.update(choice="拒绝", revision="保留")
        cf.validate(result, judge)
        with self.assertRaises(ValueError):
            cf.validate(dict(result, choice="2"), judge)

    def test_history_and_footprint(self):
        def get(step, target):
            plan = [p for p in self.replay["stage_memory"]["changes"] if p["frame"] <= step][-1]
            return cf.quotes(step, plan, [target], self.replay, self.inputs)[0]["items"][0]
        q = get(232, option("sunflower", 2, 3))
        self.assertEqual(q["overlap"][0]["plan"], ["cob_cannon", 2, 2])
        self.assertEqual(q["overlap"][0]["shared"], [[2, 3, ["lily_pad"]]])
        for i, lost in zip(cf.STEPS, [{}, {"cob_cannon": 1}, {"cob_cannon": 2},
                                      {"cob_cannon": 3, "lily_pad": 1}]):
            x = get(i, option("cob_cannon", 2, 5))
            self.assertEqual(x["threat"]["lost"], lost)
        self.assertEqual(x["threat"]["occupied"], [95839, 89054])
        self.assertEqual(get(707, option("cob_cannon", 2, 3))["overlap"][-1]["plan"][0], "umbrella_leaf")
        with self.assertRaises(ValueError):
            cf.reservations(232, {"intent": {"target_lineup": "未指定"}})

    @unittest.skipUnless(cf.TRACE.exists(), "Task041 local trace")
    def test_cutoffs(self):
        nodes, run = cf.load_nodes()
        self.assertIn("水路2、3列", nodes[232]["public"]["prior_plan"]["intent"]["target_lineup"])
        for i, data in nodes.items():
            self.assertEqual(set(data), {"public", "reference"})
            self.assertEqual(data["public"]["state"]["tick"], run["frames"][i]["tick"])
            self.assertNotIn("research", cf.encode(data).decode())
            self.assertEqual("previous_stage" in data["public"], i != 232)
            self.assertEqual(data["public"]["state"]["phase"], "playing" if i == 232 else "seed_selection")
        truncated = dict(run, frames=[dict(f, research="PRIVATE") for f in run["frames"][:233]])
        args = (232, nodes[232]["public"]["prior_plan"], [option("sunflower", 2, 3)])
        self.assertEqual(cf.quotes(*args, run, self.inputs), cf.quotes(*args, truncated, self.inputs))

    @unittest.skipUnless(cf.TRACE.exists(), "Task041 local trace")
    def test_mock_batch(self):
        calls = {}
        def fake(folder, payload, spec, extra, runtime):
            calls[folder.name] = (payload, spec, extra)
            return {"ok": True, "output": {"options": [option("sunflower", 1, 5)]}
                    if folder.name.endswith("P") else {"basis": "PRIVATE"}}
        with TemporaryDirectory() as tmp, patch.object(cf, "request", fake), patch.object(cf.cli, "check_runtime"):
            out = Path(tmp) / "batch"
            cf.experiment(out, True)
            with self.assertRaises(FileExistsError):
                cf.experiment(out, True)
        self.assertEqual(list(calls), [str(i)+arm for i, order in zip(cf.STEPS, ("PAB","PBA","PAB","PBA"))
                                       for arm in order])
        for step in cf.STEPS:
            p, a, b = [calls[str(step)+arm] for arm in "PAB"]
            self.assertEqual(a[1], b[1])
            self.assertTrue(b[0].startswith(a[0]))
            self.assertEqual(len(b[0])-len(a[0]), b[2])
            self.assertNotIn(b"PRIVATE", b[0])
            self.assertNotIn(cf.NOTE.encode(), p[0]+a[0])

    def test_published(self):
        from compare_formations import ARCHIVE, render, verify
        data = verify(json.loads(gzip.decompress(ARCHIVE.read_bytes())))
        page = render(data)
        self.assertNotIn("fetch(", page)
        self.assertNotIn("__DATA__", page)
        self.assertNotIn("session_hash", page)
        self.assertEqual(sum(n[a]["ok"] for n in data for a in "PAB"), 12)
        for node in data:
            self.assertEqual(node["A"]["schema_sha256"], node["B"]["schema_sha256"])
            self.assertEqual(node["A"]["model"], node["B"]["model"])
            self.assertEqual(node["A"]["effort"], node["B"]["effort"])
            self.assertTrue(node["B"]["extra_bytes"] > 0)
