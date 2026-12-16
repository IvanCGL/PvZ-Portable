"""Offline Task 014 checks. No engine launch and no model requests."""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from compare_backends import FOLLOWUP, execute, inputs_for, jobs, review
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.agents import AgentError
from pvz_ai.codex_cli import CodexAgent, CodexCLI, Runtime
from pvz_ai.llm_backend import BackendError
from read_trajectory import compact_choices, read_episodes
from summarize_pool import summarize


class PoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schedule = list(jobs("pool"))

    def setUp(self):
        runtime = patch("pvz_ai.codex_cli.check_runtime", return_value=Runtime("/test/codex", "0.177.0-rc.2"))
        runtime.start()
        self.addCleanup(runtime.stop)

    def test_frozen_inputs(self):
        self.assertEqual(len(self.schedule), 32)
        for case, key in self.schedule:
            req = inputs_for(case, key)
            self.assertEqual(req, inputs_for(dict(case, labels={}, requests={}, run_id=None), key))
            prompt = json.loads(req["prompt"])
            self.assertEqual(compact_choices(prompt, case["observation"]), case["legal_actions"])
            self.assertEqual(prompt["calls_left_including_this"], 450)
            self.assertEqual("question" in prompt, key != "original")
            self.assertNotIn("plan", prompt)
            self.assertNotIn("facts", prompt)

    def batch(self, changes):
        replies = []
        for i, (case, key) in enumerate(self.schedule):
            output = dict(choice=0, n_ticks=100) if key == "original" else dict(answer=case["labels"][key])
            replies.append(changes.get(i, dict(output=json.dumps(output), session_hash=str(i))))
        with TemporaryDirectory() as folder, patch.object(CodexCLI, "generate", side_effect=replies) as send:
            path = Path(folder) / "test"
            with path.open("x") as file:
                execute("pool", FOLLOWUP, file)
            result = review(path, "pool")
            self.assertEqual(send.call_count, result["attempts"])
            return result

    def test_admission(self):
        missing = BackendError("invalid_answer")
        self.assertTrue(self.batch({0: missing, 1: missing, 2: missing})["gate_passed"])
        self.assertFalse(self.batch({0: missing, 4: missing})["gate_passed"])
        self.assertFalse(self.batch({3: BackendError("invalid_choice")})["gate_passed"])
        unavailable = self.batch({1: BackendError("api_timeout")})
        self.assertEqual((unavailable["attempts"], unavailable["gate_passed"]), (2, False))

    def test_reader_and_deadline(self):
        case, _ = self.schedule[0]
        obs = dict(case["observation"], revision=0)
        env = Mock(config=Environment("unused", "unused", level=21).config)
        env.start.return_value = {"state": "ready", "max_step_ticks": 1000}
        env.reset.return_value = obs
        env.get_legal_actions.return_value = case["legal_actions"]
        env.step.return_value = dict(observation=dict(obs, revision=1, tick=obs["tick"] + 10),
                                     executed_ticks=10, requested_ticks=10, stop_reason="budget")

        def offline(inputs, trace):
            self.assertTrue(0 < trace.deadline - time.monotonic() <= 5)
            self.assertEqual(json.loads(inputs["prompt"])["calls_left_including_this"], 400)
            trace.session_hash = "offline"
            trace.usage = {"input_tokens": 42, "output_tokens": 9, "cached_input_tokens": 8}
            return dict(output='{"choice":0,"n_ticks":100}', usage=trace.usage)

        logs = StringIO()
        with patch.object(CodexCLI, "_generate", side_effect=offline):
            Runner(env, CodexAgent(400), Budgets(400, 10, 5), trajectory=logs).run()
        logs.seek(0)
        result, = read_episodes(logs)
        self.assertEqual((result["steps"], result["ticks"], result["reason"]), (1, 10, "tick_limit"))
        call = json.loads(logs.getvalue().splitlines()[1])
        self.assertEqual(call["usage"]["cached_input_tokens"], 8)
        self.assertIn("cleanup_end", call["timing"])
        self.assertEqual(call["session_hash"], "offline")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "offline.jsonl"
            path.write_text(logs.getvalue())
            summary = summarize(path)
            self.assertEqual(summary["cli_sessions"], 1)
            self.assertEqual(summary["tick_requests"], {100: 1})
            self.assertEqual(summary["cli_usage"], {"cached_input_tokens": 8, "reasoning_output_tokens": None})
            self.assertEqual(summary["choices_when_shooter_legal"], {"wait": 1})

    def test_fresh_session_required(self):
        case, _ = self.schedule[0]
        agent = CodexAgent(400)

        def repeated(inputs, trace):
            trace.session_hash = "same"
            return dict(output='{"choice":0,"n_ticks":100}')

        with patch.object(CodexCLI, "_generate", side_effect=repeated):
            agent.decide(case["observation"], case["legal_actions"])
            agent.drain_calls()
            with self.assertRaisesRegex(AgentError, "reused_session"):
                agent.decide(case["observation"], case["legal_actions"])
            self.assertEqual(agent.drain_calls()[0]["error"], "reused_session")


if __name__ == "__main__":
    unittest.main()
