"""Offline checks. No CLI invocation or personal game files required."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import strategic_discovery as study


class DiscoveryTest(unittest.TestCase):
    def test_blind_strategy(self):
        with patch.object(study, 'record', side_effect=AssertionError), \
                patch.object(study, 'accepted', side_effect=AssertionError):
            b = study.materials("B")
        self.assertEqual(set(b), {"rules"})
        self.assertEqual(len(b["rules"]["catalog"]), 49)
        self.assertFalse({"interaction.concurrent", "economy.break_even", "movement.imp_window"}
                         & b["rules"]["facts"].keys())
        for marker in ("task037", "task044", "experience", "observer", "人类玩家"):
            self.assertNotIn(marker, study.compact(b).lower())

    def test_review(self):
        with patch.object(study, "rules", side_effect=AssertionError), \
                patch.object(study, "accepted", side_effect=AssertionError), \
                patch.object(study, "record", return_value={"steps": []}):
            self.assertEqual(study.materials("A"), {"record": {"steps": []}})

    def test_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(study, "OUT", Path(tmp)):
            for label, key in (("A", "record"), ("B", "rules")):
                folder = Path(tmp) / label
                folder.mkdir()
                data = json.dumps({key: label}).encode()
                answer = (label + "\n原文 ").encode()
                raw = json.dumps({"review": answer.decode()}).encode()
                study.save(folder / "input.txt", data)
                study.save(folder / "first_response.json", raw)
                study.save(folder / "first_review.txt", answer)
                study.save(folder / "result.json", dict(success=True, session_hash=label,
                           input_sha256=study.digest(data), response_sha256=study.digest(raw),
                           text_sha256=study.digest(answer)))
            self.assertEqual(study.materials("C"), dict(record="A", rules="B", review="A\n原文 ", strategy="B\n原文 "))
            (folder / "first_review.txt").write_text("edited")
            with self.assertRaises(ValueError):
                study.materials("C")

    def test_reused_session(self):
        with patch.object(study, "accepted", side_effect=[({"record": {}}, "a", "same"),
                                                        ({"rules": {}}, "b", "same")]):
            with self.assertRaises(ValueError):
                study.materials("C")
