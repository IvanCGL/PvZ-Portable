"""Offline checks, including synthetic public states. No worker or service."""
from copy import deepcopy
import json
from unittest import TestCase

from knowledge.decision import DEPENDENCIES, RULES, public, taxonomy
from knowledge.integration import Knowledge, assemble, freeze, inject, replay, verify
from test_stage_planning import chooser, endless


def combat(*types):
    obs = endless()
    obs["wave"]["spawned"] = 8
    obs["plants"] = []
    obs["seed_packets"] = []
    obs["zombies"] = [dict(type=t, state="walking") for t in types]
    return obs


def select(obs, budget=1600, review=False, **kwargs):
    return assemble(freeze(budget, "decision"), [public(obs, review=review, **kwargs)], 7, review=review)


class Decisions(TestCase):
    def test_metadata(self):
        kb = Knowledge()
        meta = taxonomy(kb)
        self.assertEqual(len(meta), 43)
        self.assertEqual(sum(m["policy"] == "auto" for m in meta.values()), 41)
        self.assertEqual(len(meta["spawn.pool"]["ranks"]), 4)
        for wrong in ({}, dict(RULES, missing=RULES["attack.chew"])):
            with self.assertRaises(ValueError):
                taxonomy(kb, wrong)
        for dep in ({"missing": "timing.packet"}, {"movement.imp": "unknown"},
                    {"movement.imp": "movement.imp"}, {"movement.imp": "interaction.concurrent"}):
            with self.assertRaises(ValueError):
                taxonomy(kb, dependencies=dep)

    def test_pool(self):
        opening = select(chooser())
        self.assertEqual(opening["used"]["spawn.pool"], "Strategic")
        self.assertIn("含已占格", opening["fragment"])
        self.assertNotIn("刷怪更新", opening["fragment"])
        self.assertIn("economy.break_even", opening["selected"])
        self.assertIn("timing.packet", opening["selected"])
        self.assertEqual(select(chooser(1))["used"]["spawn.pool"], "Planning")
        obs = combat()
        self.assertNotIn("spawn.pool", select(obs)["selected"])
        obs["wave"]["spawned"] = 19
        tactical = select(obs)
        self.assertIn("200", tactical["fragment"])
        self.assertEqual(tactical["used"]["spawn.pool"], "Tactical")
        loss = select(obs, previous=(dict(obs, plants=[dict(type="cob_cannon")]), False))
        self.assertEqual(loss["used"]["spawn.pool"], "Tactical")
        analysis = select(obs, review=True)
        self.assertEqual(analysis["used"]["spawn.pool"], "Analytical")
        self.assertIn("不证明碰撞", analysis["fragment"])

    def test_construction_and_loss(self):
        obs = combat()
        obs["seed_packets"] = [dict(slot=i, seed=name, active=True)
                               for i, name in enumerate(("cob_cannon", "kernel_pult", "sunflower"))]
        prior = dict(obs, plants=[dict(type="cob_cannon")])
        result = select(obs, legal=[dict(type="plant", row=2, slot=1)], previous=(prior, False))
        self.assertTrue({"combat", "construction", "reconstruction"} <= set(result["scenes"]))
        self.assertTrue({"spawn.pool", "build.cob", "economy.price", "economy.break_even"}
                        <= set(result["selected"]))

    def test_pre_fire_and_specials(self):
        obs = combat("bungee", "catapult")
        result = select(obs, legal=[dict(type="fire_cob")])
        self.assertIn("emergency", result["scenes"])
        self.assertTrue({"timing.cob", "movement.bungee", "interaction.umbrella"} <= set(result["selected"]))
        self.assertEqual(result["omitted"]["interaction.concurrent"], "blocked")
        self.assertNotIn("待核验", result["fragment"])
        self.assertNotIn("3475", result["fragment"])
        self.assertIn("timing.cob", select(combat(), events=[dict(type="cob_cancelled")])["selected"])
        self.assertIn("待核验", select(obs, review=True)["fragment"])

    def test_dependency_and_budget(self):
        obs = combat("imp", "digger")
        obs["seed_packets"] = [dict(seed="ice_shroom", slot=0, active=True)]
        for limit in (1, 300, 600, 900, 1600, 8192):
            result = select(obs, limit)
            selected = result["selected"]
            self.assertLessEqual(result["bytes"], limit)
            self.assertEqual(len(selected), len(set(selected)))
            for child, parent in DEPENDENCIES.items():
                if child in selected:
                    self.assertIn(parent, selected)
            self.assertNotIn("movement.imp_window", selected)
        self.assertTrue(DEPENDENCIES.keys() <= set(selected))

    def test_independent_of_private_fields(self):
        obs = combat("normal")
        profile = freeze(version="decision")
        base = dict(prompt="{\n}", instructions="fixture")
        result = inject(base, profile, obs)
        private = dict(obs, observer={"shot": 10}, future=["bungee"], rng=456)
        self.assertEqual(result, inject(base, profile, private, preview=dict(stage=-1, enemy_preview=["catapult"])))
        self.assertTrue(replay(result, profile, obs, (), None))
        self.assertTrue(verify(json.loads(json.dumps(profile))))
        edited = deepcopy(result)
        edited["mechanics"]["scenes"] = []
        self.assertFalse(replay(edited, profile, obs, (), None))
        self.assertEqual(result["prompt"], base["prompt"])
