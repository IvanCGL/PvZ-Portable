import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from observe_mechanics import analyze


def native_rows():
    plant = dict(plant=7, type=44)
    door = dict(type=6, zombie=7, shield=10, body=270, helmet=0, flying=0, chill=0,
                ice=0, state=0, dead=False, friendly=False)
    shot = dict(shot=9, rule="attack.winter", target=door)
    rows = [
        dict(event="begin", rule="", observer="native-v1", kb="pool-mechanics-v1.1",
             pid=123, build="fixture", run="run", restored=True),
        dict(shot, event="created", source=plant),
        dict(shot, event="impact"),
        dict(shot, event="damage", primary=True, others=0, flags=6, amount=80),
        dict(shot, event="settled", target=dict(door, body=190, shield=0, chill=1000)),
        dict(event="end", rule="", lost=0),
    ]
    return [dict(r, episode="cp1", tick=42, seq=i) for i, r in enumerate(rows, 1)]


class Evidence(unittest.TestCase):
    def extract(self, rows, direct=True, **filters):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        file = Path(temp.name) / "input"
        out = file.parent / "out"
        file.write_text("".join(json.dumps(r) + "\n" for r in rows))
        result = analyze(file, out, direct, **filters)
        self.investigate = (out / "investigate.jsonl").read_text()
        self.samples = list(map(json.loads, (out / "samples.jsonl").read_text().splitlines()))
        return result

    def test_match_and_conflict(self):
        rows = native_rows()
        stats = self.extract(rows, rule="attack.winter", entity="screen_door", event="damage")
        self.assertEqual(stats["rules"]["attack.winter"]["consistent"], 1)
        self.assertEqual(self.samples[0]["lines"], [2, 3, 4, 5])
        rows[4]["target"]["body"] = 200
        self.extract(rows)
        self.assertEqual(json.loads(self.investigate)["after"]["body"], 200)
        self.assertEqual(json.loads(self.investigate)["source"]["plant"], 7)

    def test_missing(self):
        rows = native_rows()
        for broken in (rows[:-1], rows[:2] + rows[3:], rows[:-1] + [dict(rows[-1], lost=1)],
                       rows[:3] + [{}] + rows[4:], []):
            result = self.extract(broken)
            self.assertTrue(result["errors"])
            self.assertFalse(result["rules"]["attack.winter"]["consistent"])
            self.assertFalse(self.investigate)

    def test_segment_boundary(self):
        rows = native_rows()
        rows[4] = dict(rows[0], seq=5)
        result = self.extract(rows)
        self.assertEqual(result["rules"]["attack.winter"]["incomplete"], 1)
        self.assertFalse(result["rules"]["timing.cob"]["observed"])

    def test_cannon_and_shared_umbrella(self):
        rows = native_rows()
        rows[1] = dict(rows[1], event="accepted", rule="timing.cob")
        for i in (2, 3):
            rows[i] = dict(rows[i], event="deflected", rule="attack.ball", shot=i,
                           umbrella=dict(plant=8, type=37))
        rows[4] = dict(rows[0], seq=5)
        stats = self.extract(rows)["rules"]
        self.assertEqual(stats["interaction.concurrent"]["distributions"]["gap"], {0: 1})
        self.assertEqual(stats["interaction.concurrent"]["source"], "pending")
        self.assertEqual(stats["timing.cob"]["incomplete"], 1)

    def test_special_only_bound_inside_drive(self):
        rows = native_rows()
        plant = dict(plant=13, type=2)
        rows[1] = dict(rows[1], rule="attack.drive", event="drive", target=plant,
                       source=dict(zombie=1, type=12))
        rows[2] = dict(rows[2], rule="squish", event="special", target=plant)
        rows[3] = dict(rows[1], seq=4, event="driven")
        rows[4] = dict(rows[2], seq=5)
        self.extract(rows, rule="attack.drive", event="special")
        self.assertEqual([s["lines"] for s in self.samples], [[2, 3]])

    def test_snapshots_are_candidates(self):
        common = dict(run_id="r", episode_id="ep1", index=1)
        z = dict(id="z", type="screen_door", health=dict(body=270, shield=1100))
        old = dict(tick=1, plants=[dict(id="p", type="winter_melon")], zombies=[z])
        new = dict(tick=101, plants=[], zombies=[dict(z, health=dict(body=244, shield=1074))])
        rows = [dict(common, kind="decision", before=old, action={"type": "wait"}),
                dict(common, kind="transition", observation=new)]
        self.extract(rows, False, event="health")
        self.assertEqual(self.samples[0]["verdict"], "insufficient")
        self.assertEqual(self.samples[0]["rule"], "attack.winter")
        self.assertGreater(len(self.samples[0]["alternatives"]), 1)
