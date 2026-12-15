"""Offline Task 011 checks. No calls to the model or engine."""

import json
import unittest
from unittest.mock import Mock

from diagnose_pool import fact_input, probe_once, samples, score
from pvz_ai import LLMAgent
from pvz_ai.llm_backend import BackendError
from pvz_ai.llm_prompt import ADDITIONS, VERSION, build_input
from read_trajectory import check_call


class PoolDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = samples()

    def test_split_and_facts(self):
        self.assertEqual(len(self.pool), 16)
        near = self.pool[3]
        self.assertTrue(near["labels"]["passed"])
        self.assertEqual(near["labels"]["shooters"], 0)
        self.assertEqual(self.pool[6]["labels"]["layers"], "stack")
        self.assertEqual(self.pool[8]["labels"]["balance"], -25)
        self.assertEqual(self.pool[8]["labels"]["pending"], 25)

    def test_typed_scoring(self):
        expected = self.pool[0]["labels"]
        self.assertTrue(all(score(json.dumps(expected), expected)["correct"].values()))
        for text in (None, "[]", "bad", '{"row":4,"row":4}', '{"row":NaN}'):
            result = score(text, expected)
            self.assertFalse(any(result["correct"].values()))
            self.assertEqual(len(result["missing"]), 9)
        wrong = score('{"row":4,"legal":0}', expected)
        self.assertTrue(wrong["malformed"])
        self.assertTrue(wrong["correct"]["row"])
        self.assertFalse(wrong["correct"]["legal"])

    def test_only_instructions_change(self):
        self.assertEqual(VERSION, "adventure-spatial-v4")
        for case in self.pool:
            args = case["observation"], case["legal_actions"], 450
            original = build_input(*args)
            for variant, prefix in ADDITIONS.items():
                req = build_input(*args, variant=variant)
                self.assertEqual(req["prompt"], fact_input(req, case["probe"])["prompt"])
                self.assertNotIn("pool_facts", req)
                self.assertNotIn("plan", json.loads(req["prompt"]))
                if prefix:
                    self.assertTrue(req["instructions"].startswith(prefix + "\n"))
                    req["instructions"] = req["instructions"][len(prefix) + 1:]
                self.assertEqual(req, original)
        with self.assertRaises(ValueError):
            build_input(dict(self.pool[0]["observation"], adventure_level=4), [], 450, variant="roles")

    def test_independent_calls_even_on_failure(self):
        case = self.pool[0]
        backend = Mock(config={"backend": "offline_test"})
        agent = LLMAgent(backend, max_calls=450, max_retries=0, variant="roles")
        backend.generate.side_effect = [BackendError("api_timeout"),
                                        dict(output='{"choice":0,"n_ticks":100}')]
        facts, act = probe_once(backend, agent, case)
        self.assertEqual(facts["error"], "api_timeout")
        self.assertIsNone(act["error"])
        self.assertEqual(backend.generate.call_count, 2)
        self.assertNotIn("pool_facts", act["input"])
        self.assertTrue(facts["input"]["pool_facts"])
        self.assertEqual(check_call(act, case["observation"], agent.config)[1], act["action"])


if __name__ == "__main__":
    unittest.main()
