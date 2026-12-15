"""Offline invariants for the pool facts and display-only permutations."""

from copy import deepcopy
import json
import unittest

from diagnose_representation import (DATA, LOCK, ORDERS, QUESTIONS, evaluate_one, groups, presentation,
                                     request, samples, schedule)
from pvz_ai.llm_prompt import build_input, pool_facts
from read_trajectory import check_pool_facts, compact_choices


class RepresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = samples("dev")
        cls.holdout = samples("holdout")

    def test_budget_and_scope(self):
        self.assertEqual(sum(len(list(schedule(x))) for x in self.dev), 32)
        self.assertEqual(sum(len(list(schedule(x))) for x in self.holdout), 88)
        for case in self.dev + self.holdout:
            for key in (*QUESTIONS, "original"):
                a, b = [request(case, variant, key) for variant in ("baseline", "facts")]
                left, right = json.loads(a.pop("prompt")), json.loads(b.pop("prompt"))
                self.assertEqual(a, b)
                check_pool_facts(right.pop("facts"), case["observation"])
                self.assertEqual(left, right)
                self.assertEqual("question" in left, key != "original")
                self.assertEqual(left["calls_left_including_this"], 450)
                self.assertNotIn("plan", left)
            with self.assertRaises(ValueError):
                request(case, "facts", "reverse")

    def test_negative_balance_and_overpayment(self):
        obs = deepcopy(self.holdout[5]["observation"])
        self.assertEqual(obs["sun"], {"balance": -25, "pending": 50})
        facts = pool_facts(obs)
        self.assertEqual(facts["payable_sun"], 25)
        self.assertEqual(facts["uncollected_sun_total"], 25)
        self.assertEqual(facts["sun_shortfall_by_card"]["peashooter"], 75)
        obs["sun"]["pending"] = 250
        self.assertEqual(set(pool_facts(obs)["sun_shortfall_by_card"].values()), {0})

    def test_layered_shooter_and_corruption(self):
        obs = deepcopy(self.holdout[5]["observation"])
        shooter = next(p for p in obs["plants"] if p["row"] == 2 and p["type"] == "peashooter")
        shooter.update(type="repeater", state="idle")
        next(p for p in obs["plants"] if p["type"] == "sunflower")["type"] = "cherry_bomb"
        facts = pool_facts(obs)
        self.assertEqual(facts["sustained_shooters_by_row"]["2"], 2)
        check_pool_facts(facts, obs)
        facts["sustained_shooters_by_row"]["2"] = 3
        with self.assertRaises(ValueError):
            check_pool_facts(facts, obs)

    def test_text_and_inverse(self):
        for x in self.holdout:
            views = {k: request(x, "baseline", k) for k in ORDERS}
            self.assertEqual(views["original"], views["repeat"])
            self.assertEqual(views["original"], build_input(x["observation"], x["legal_actions"], 450))
            order = presentation(views["original"])
            self.assertEqual(presentation(views["reverse"]), order[::-1])
            self.assertNotIn(presentation(views["shuffle"]), (order, order[::-1]))
            self.assertEqual(groups(views["shuffle"]), groups(request(x, "baseline", "shuffle")))
            for k, req in views.items():
                data = json.loads(req["prompt"])
                self.assertEqual(compact_choices(data, x["observation"]), x["legal_actions"])
                self.assertEqual([line for line in req["prompt"].splitlines() if '"legal_actions"' not in line],
                                 [line for line in views["original"]["prompt"].splitlines()
                                  if '"legal_actions"' not in line])
                row = dict(task=k, input=req, error=None, output='{"choice":1,"n_ticks":100}')
                answer = evaluate_one(x, row)
                self.assertEqual(answer["action"], x["legal_actions"][1])
                self.assertEqual(presentation(req)[answer["position"] - 1], 1)

    def test_fact_scoring(self):
        row = dict(task="shooters", error=None)
        for text in ('{}', '{"answer":false}', '{"answer":0.0}', '{"answer":0,"extra":1}',
                     '{"answer":0,"answer":0}', '{"answer":NaN}'):
            self.assertTrue(evaluate_one(self.dev[0], dict(row, output=text))["malformed"])
        self.assertTrue(evaluate_one(self.dev[0], dict(row, output='{"answer":0}'))["correct"])
        self.assertEqual(evaluate_one(self.dev[0], dict(row, output=None, error="api_timeout")),
                         {"technical": "api_timeout"})

    def test_published_results_without_private_logs(self):
        display = json.loads(LOCK.read_text())["display"]
        for split, cases in (("dev", self.dev), ("holdout", self.holdout)):
            report = json.loads(DATA.with_name(f"pool_v2_{split}.json").read_text())
            results = report["results"]
            self.assertEqual(report["attempts"], sum(len(x) for x in results.values()))
            for x in cases:
                for variant, key in schedule(x):
                    rec = results[x["id"]][variant + "/" + key]
                    if "technical" in rec or rec.get("malformed") or "invalid_action" in rec:
                        continue
                    if key in QUESTIONS:
                        self.assertEqual(rec["correct"], rec["answer"] == x["labels"][key])
                        continue
                    self.assertEqual(rec["action"], x["legal_actions"][rec["choice"]])
                    self.assertTrue(100 <= rec["ticks"] <= 1000)
                    req = request(x, variant, key)
                    self.assertEqual(presentation(req)[rec["position"] - 1], rec["choice"])
                    if split == "holdout":
                        order = "original" if key == "repeat" else key
                        self.assertEqual(list(groups(req).items()), list(display[x["id"]][order].items()))
            for test, totals in report["scores"].items():
                self.assertEqual(totals["total"], len(cases))
                self.assertEqual(totals["correct"], sum(v[test].get("correct", False) for v in results.values()))


if __name__ == "__main__":
    unittest.main()
