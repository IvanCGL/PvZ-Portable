"""Offline checks using the real compact trace, without launching the worker."""
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from spatial_inputs import OFFERS, extract, viewer_inputs

HERE = Path(__file__).resolve().parent
LOG = HERE.parents[1] / "logs/task041/game.jsonl"


class PublicOffers(unittest.TestCase):
    @unittest.skipUnless(LOG.exists(), "Local Task041 trajectory")
    def test_public_inputs(self):
        self.assertEqual(extract(LOG), json.loads(gzip.decompress(OFFERS.read_bytes())))


@unittest.skipUnless(shutil.which("node"), "Node is only required to exercise the browser module")
class SpatialTests(unittest.TestCase):
    def check_script(self, case):
        payload = viewer_inputs([{"task": "041"}])
        subprocess.run(["node", str(HERE / "test_spatial.js"), case], check=True,
                       input=json.dumps(payload), text=True)

    def test_offers(self):
        self.check_script("offers")

    def test_receipts(self):
        self.check_script("receipts")

    def test_layers(self):
        self.check_script("layers")

    def test_history(self):
        self.check_script("history")

    def test_degradation(self):
        self.check_script("degradation")

if __name__ == "__main__":
    SpatialTests().check_script("examples")
