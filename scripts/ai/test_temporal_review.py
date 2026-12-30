import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import temporal_review as review


@unittest.skipUnless((review.BASE / "input.txt").exists(), "local frozen baseline required")
class TemporalReview(unittest.TestCase):
    def test_only_method_inserted(self):
        files = review.prepare()
        start = files["manifest.json"]["inserted_at_byte"]
        method = files[review.METHOD.name]
        before = (review.BASE / "input.txt").read_bytes()
        self.assertEqual(files["input.txt"], before[:start] + method + before[start:])
        self.assertEqual(files["input.txt"].rsplit(b"\n", 1)[1], before.rsplit(b"\n", 1)[1])
        self.assertEqual(files["request.json"]["max_requests"], 1)

    def test_tampering_and_repeated_send(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review.cli, "check_runtime") as backend:
            folder = Path(tmp) / "archive"
            review.run("freeze", folder)
            (folder / "attempt.json").touch()
            with self.assertRaisesRegex(Exception, "already attempted"):
                review.run("send", folder)
            (folder / "input.txt").write_bytes(b"altered")
            with self.assertRaisesRegex(Exception, "Changed archive"):
                review.run("send", folder)
            backend.assert_not_called()
