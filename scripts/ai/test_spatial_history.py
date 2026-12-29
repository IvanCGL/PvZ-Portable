"""Public trajectory regression and ordinary day-pool splash boundary checks."""
import gzip
import json
import unittest

from candidate_batch import history as offline
from counterfactual import TRACE, REPLAY, encode
from knowledge.integration import Knowledge
from spatial_history import History, LEGACY, LIMIT, SPLASH, augment, fragment, size


class SpatialHistoryTests(unittest.TestCase):
    def test_range(self):
        projectile = (TRACE.parents[2]/"src/Lawn/Projectile.cpp").read_text()
        body = projectile.split("bool Projectile::IsZombieHitBySplash")[1].split("void Projectile::DoSplashDamage")[0]
        for cond in ("aRowDeviation > 1 || aRowDeviation < -1", "EffectedByDamage", "GetRectOverlap(aProjectileRect, aZombieRect) >= 0"):
            self.assertIn(cond,body)
        rule = Knowledge().entries["attack.winter"]
        self.assertEqual(rule["status"],"partial")
        self.assertIn("横向框重叠≥0",rule["facet"]["confirmed"])
        self.assertIn("行差≤1",SPLASH)
        for row,target,overlap,eligible,hit in [(0,0,0,True,True),(0,1,1,True,True),(0,2,1,True,False),
                (5,3,10,True,False),(5,4,1,True,True),(4,3,1,True,True),(2,1,-1,True,False),(3,4,1,False,False)]:
            self.assertEqual(abs(row-target)<=1 and overlap>=0 and eligible,hit)

    def test_cap(self):
        h = History()
        h.steps = 1
        for i in range(100):
            h.groups["type"+str(i),((0,1),)] = [[[0,j,"离"] for j in range(10)],1,1]
        obs = dict(tick=0,revision=0,phase="seed_selection")
        info = h.summary(obs)
        self.assertGreater(info["omitted"],0)
        self.assertLessEqual(size(fragment(info)),LIMIT)
        self.assertEqual(info["changes"][0][2][0],10)
        self.assertEqual(len(info["changes"][0][2][1]),4)
        inp = dict(prompt='{\n"plant_rules":{"melon_pult":"test"}\n}',instructions="")
        self.assertIn("history_receipt",augment(inp,{},obs,h))
        self.assertEqual(augment(inp,{},obs,History()),inp)
        self.assertEqual(augment(inp,{},dict(obs,phase="playing"),h),inp)
        self.assertIn(SPLASH,augment(inp,dict(melon_range=True),obs,h)["instructions"])

    @unittest.skipUnless(TRACE.exists(),"local historical run")
    def test_crosscheck(self):
        run, = json.loads(gzip.decompress(REPLAY.read_bytes()))["runs"]
        h = History(LEGACY)  # Frozen Task042D viewer semantics.
        with TRACE.open() as stream:
            for row in map(json.loads,stream):
                if row["kind"]=="episode_start":
                    obs = row["initial"]
                if row["kind"]!="transition":
                    continue
                h.confirm(obs,row)
                obs = row["observation"]
                if obs["phase"]=="seed_selection" or h.steps==232:
                    a,b = json.loads(encode(h.full())),offline(run,h.steps)
                    self.assertEqual(a["occupied"],b["occupied"])
                    self.assertEqual(sorted(a["changes"]),sorted(b["changes"]))
                    self.assertEqual(h.summary(obs)["step"],row["index"])
        with self.assertRaises(ValueError):
            h.confirm(obs,row | dict(observation=obs))
