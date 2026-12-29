"""No backend calls. The final integration test needs the local 044 prefix."""
import json
import unittest
from unittest.mock import patch

import strategy_exploration as study
from strategic_discovery import COMMON, OUT as PREVIOUS, accepted


class ExplorationTests(unittest.TestCase):
    def test_blind(self):
        with patch.object(study, "rules", return_value=study.rules()), \
                patch.object(study, "record", side_effect=AssertionError), \
                patch.object(study, "archived", side_effect=AssertionError), \
                patch("pathlib.Path.read_bytes", side_effect=AssertionError):
            self.assertEqual(set(study.materials("E")), {"rules"})

    def test_revision_pin(self):
        with patch.object(study, "rules", return_value={}), \
                patch.object(study, "RULE_HASH", study.digest(b"{}")), \
                patch("pathlib.Path.read_bytes", return_value=b"modified"):
            with self.assertRaisesRegex(ValueError, "Changed 044B"):
                study.materials("D")

    def test_f_inputs(self):
        d = {"rules": {}, "history": {}, "unplayedRevision": {}}
        e = {"rules": {}}
        original = study.materials
        with patch.object(study, "materials", return_value=d):
            with patch.object(study, "archived", side_effect=[(d, "D\n", "1"), (e, "E ", "2")]):
                self.assertEqual(original("F"), dict(**d, audit="D\n", alternatives="E "))
            for data, session in [(e, "1"), (dict(e, history={}), "2"), ({"rules": [1]}, "2")]:
                with patch.object(study, "archived", side_effect=[(d, "D", "1"), (data, "E", session)]):
                    with self.assertRaises(ValueError):
                        original("F")

    def test_aggregate(self):
        r = dict(steps=[[1, 0, 100, 0, 0, 25, 0, [], [], [[1, 0]], ["wait"], 25, 0],
                        [2, 100, 100, 0, 0, 25, 0, [25], [], [[0, 1]], ["collect_sun", 25], 25, 25]],
                 deck=["a", "b"], enemies=[[], []], changes={}, snapshots={2: [1, 0, []]},
                 mowers={0: []}, preview=[], plans={}, declarations={})
        self.assertEqual(study.summarize(r)["waves"], [[0, 1, 2, 0, 200, 25, 0, 50, 0, 1, 1, [1, 1]]])
        r["steps"][-1][-1] = 0
        with self.assertRaises(ValueError):
            study.summarize(r)

    @unittest.skipUnless((study.ROOT / "task044/game.jsonl").exists(), "Local trajectory missing")
    def test_real_prefix(self):
        h = study.summarize(study.record())
        self.assertEqual([sum(w[i] for w in h["waves"]) for i in (5, 6, 9, 10)], [5050, 4775, 75, 202])
        self.assertEqual([len(h["builds"]), h["waves"][-1][2], h["flags"]], [43, 321, 2])
        self.assertEqual(h["finalMowerRows"], list(range(6)))

    @unittest.skipUnless(
        (study.ROOT / "task044/game.jsonl").exists()
        and all((base / label / "result.json").exists()
                for base, labels in ((PREVIOUS, "ABC"), (study.OUT, "DEF")) for label in labels),
        "Local study archives missing")
    def test_first_responses(self):
        docs = study.ROOT.parent / "docs/reports"
        sessions = {accepted(label)[2] for label in "ABC"}
        for label, suffix in zip("DEF", ("ASSUMPTION_AUDIT_D", "ALTERNATIVES_E", "EXPERIMENT_F")):
            folder = study.OUT / label
            _, text, session = study.archived(folder)
            sessions.add(session)
            expected = "\n".join([study.PROMPTS[label], COMMON, study.compact(study.materials(label))])
            self.assertEqual((folder / "input.txt").read_bytes(), expected.encode())
            self.assertEqual((docs / f"TASK_044C_{suffix}.md").read_bytes(), text.encode())
            self.assertEqual(json.loads((folder / "result.json").read_bytes())["attempts"], 1)
        self.assertEqual(len(sessions), 6)
