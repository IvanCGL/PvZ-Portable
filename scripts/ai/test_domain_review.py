import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import domain_review as review


@unittest.skipUnless((review.baseline.OUT / "input.txt").exists(), "requires local frozen inputs")
class DomainTest(unittest.TestCase):
    def test_delta(self):
        source = (review.baseline.OUT / "input.txt").read_bytes()
        left, rest = source.split("## 逐期复盘".encode(), 1)
        right = rest[rest.index("## 跨期联系".encode()):]
        for key, files in review.prepare().items():
            payload = files["input.txt"]
            self.assertEqual(payload.replace(review.DOMAINS[key].encode(), "{{领域}}".encode()),
                             left + review.TEMPLATE.read_bytes() + b"\n" + right)
            self.assertEqual(payload.rsplit(b"\n", 1)[1], source.rsplit(b"\n", 1)[1])
            self.assertNotIn("同等重视".encode(), files["prompt.txt"])

    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review, "submit") as send:
            root = Path(tmp) / "batch"
            review.run("freeze", root)
            path = root / "operations/input.txt"
            raw = path.read_bytes()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Changed operations"):
                review.run("send", root)
            send.assert_not_called()
            path.write_bytes(raw)
            send.side_effect = [TimeoutError(), None, None]
            with self.assertRaisesRegex(ValueError, "economy"):
                review.run("send", root)
            with self.assertRaises(FileExistsError):
                review.run("send", root)
            self.assertEqual(send.call_count, 3)
