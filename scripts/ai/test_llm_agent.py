"""Offline failure and parsing tests only. No model requests or game outcomes."""

from io import StringIO
import json
import subprocess
import time
import unittest
from unittest.mock import Mock, patch

from pvz_ai import EpisodeResult, FoundationModels, LLMAgent, Runner, evaluate, summarize
from pvz_ai.agents import AgentError, AgentLimit
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.runner import agent_deadline
from read_trajectory import read_episodes


ACTIONS = [{"type": "wait"}, {"type": "collect_sun", "id": "token"}]
OBS = {"adventure_level": 1, "phase": "playing", "tick": 1200, "tutorial": "level_1_refresh_peashooter",
       "sun": {"balance": 50, "pending": 0}, "seed_packets": [], "plants": [], "zombies": [],
       "collectible_sun": [{"id": "token"}], "mowers": [], "wave": {}, "private": "never send",
       "board": {"rows": 1, "cols": 1, "terrain": [["grass"]]}}
ANSWER = '{"choice":"collect_sun_1","n_ticks":250}'


def policy(*responses, **limits):
    backend = Mock(config={"backend": "offline_test"})
    backend.generate.side_effect = responses
    return LLMAgent(backend, **limits)


class PolicyTests(unittest.TestCase):
    def test_multi_lane_prompt(self):
        choices = ACTIONS + [{"type": "plant", "row": 4, "col": 8, "slot": 3}]
        agent = policy({"output": '{"choice":"plant_2","n_ticks":250}'})
        decision = agent.decide(dict(OBS, adventure_level=4, tutorial="off"), choices)
        self.assertEqual(decision.action, choices[2])
        inputs = agent.drain_calls()[0]["input"]
        self.assertNotIn("requires two plants", inputs["instructions"])
        prompt = json.loads(inputs["prompt"])
        self.assertEqual(prompt["state"]["adventure_level"], 4)
        self.assertEqual(prompt["legal_actions"]["plant_2"], [3, 4, 8])
        self.assertEqual(inputs["choices"], list(prompt["legal_actions"]))

    def test_strict_output(self):
        for answer in [
                ANSWER + " extra", "[]", "{}", ANSWER.replace("250", "true"),
                ANSWER.replace("250", "250.0"), ANSWER.replace("250", "NaN"),
                ANSWER.replace("250", "1001"), ANSWER.replace("250", "0"),
                ANSWER.replace("250", '250,"extra":0'), ANSWER.replace("250", '250,"n_ticks":250'),
                ANSWER.replace("collect_sun_1", "collect_sun_0")]:
            with self.subTest(answer=answer), self.assertRaises(AgentError):
                parse_output(answer, ["wait_0", "collect_sun_1"], ACTIONS)

    def test_retry_success_and_unknown_usage(self):
        agent = policy({"output": "invalid"}, {"output": ANSWER, "usage": {"input_tokens": 10}})
        decision = agent.decide(OBS, ACTIONS)
        self.assertEqual((decision.action, decision.n_ticks), (ACTIONS[1], 250))
        calls = agent.drain_calls()
        self.assertEqual([r["error"] for r in calls], ["invalid_json", None])
        inputs = [json.loads(r["input"]["prompt"]) for r in calls]
        self.assertEqual(inputs[0]["state"], inputs[1]["state"])
        self.assertNotIn("private", inputs[0]["state"])
        self.assertEqual(list(inputs[1]["legal_actions"].values()), ACTIONS)
        result = EpisodeResult("test", 1)
        for call in calls:
            result.count_call(call)
        summary = summarize([result], 0)
        self.assertEqual(summary["model_retries"], 1)
        self.assertEqual(summary["model_errors"], {"invalid_json": 1})
        self.assertTrue(all(v is None for v in summary["token_usage"].values()))

    def test_exhausted_retries_and_nonretryable_error(self):
        for error, attempts in (("api_timeout", 2), ("refusal", 1)):
            agent = policy(BackendError(error), BackendError(error))
            with self.assertRaisesRegex(AgentError, error):
                agent.decide(OBS, ACTIONS)
            self.assertEqual(agent.backend.generate.call_count, attempts)
        agent = policy({"output": "{}"}, {"output": "{}"})
        with self.assertRaisesRegex(AgentError, "invalid_shape"):
            agent.decide(OBS, ACTIONS)
        self.assertEqual(len(agent.drain_calls()), 2)

    def test_call_limit_and_reset(self):
        agent = policy({"output": "invalid"}, {"output": ANSWER}, max_calls=1)
        with self.assertRaisesRegex(AgentLimit, "call_limit"):
            agent.decide(OBS, ACTIONS)
        self.assertEqual(agent.backend.generate.call_count, 1)
        agent.reset(2)
        agent.decide(OBS, ACTIONS)
        self.assertEqual([r["call"] for r in agent.drain_calls()], [1])

    def test_failed_decision_never_steps(self):
        # A boundary stub exercises the runner's rejection path only.
        env = Mock(config={})
        env.start.return_value = {"state": "ready", "max_step_ticks": 1000}
        env.reset.return_value = dict(OBS, episode_id="test", revision=0, terminal={"done": False})
        env.get_legal_actions.return_value = ACTIONS
        trace = StringIO()
        agent = policy(BackendError("api_timeout"), {"output": "{}"})
        _, summary = evaluate(Runner(env, agent, trajectory=trace), 1)
        env.step.assert_not_called()
        env.close.assert_called_once()
        self.assertEqual(summary["error"], 1)
        self.assertEqual(summary["completed"], 0)
        self.assertEqual(summary["model_errors"], {"api_timeout": 1, "invalid_shape": 1})
        trace.seek(0)
        result, = read_episodes(trace)
        self.assertEqual((result["steps"], result["ticks"], result["reason"]), (0, 0, "invalid_shape"))

    def test_timeout_and_wall_are_distinct(self):
        backend = FoundationModels("/usr/bin/false", "SystemLanguageModel.default", 1, 0.5, 80)
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("helper", 1)):
            with self.assertRaisesRegex(BackendError, "api_timeout"):
                backend.generate({})
        agent = LLMAgent(backend)
        with patch("subprocess.run", side_effect=lambda *a, **k: time.sleep(1)):
            with self.assertRaisesRegex(AgentLimit, "wall_limit"), agent_deadline(time.monotonic() + 0.05):
                agent.decide(OBS, ACTIONS)
        self.assertEqual([r["error"] for r in agent.drain_calls()], ["interrupted"])


if __name__ == "__main__":
    unittest.main()
