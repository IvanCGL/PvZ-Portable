"""Offline failure and parsing tests only. No model requests or game outcomes."""

from io import StringIO
import json
import subprocess
import time
import unittest
from unittest.mock import Mock, patch

from pvz_ai import Budgets, EpisodeResult, FoundationModels, LLMAgent, Runner, evaluate, summarize
from pvz_ai.agents import AgentError, AgentLimit
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.runner import agent_deadline
from pvz_ai.llm_prompt import PLAN_LIMIT, build_input
from read_trajectory import check_spatial_state, compact_choices, read_episodes


ACTIONS = [{"type": "wait"}, {"type": "collect_sun", "id": "token"}]
OBS = {"adventure_level": 1, "phase": "playing", "tick": 1200, "tutorial": "level_1_refresh_peashooter",
       "sun": {"balance": 50, "pending": 0}, "seed_packets": [], "plants": [], "zombies": [],
       "collectible_sun": [{"id": "token", "source": "sky", "value_sun": 25, "x_px": 1.25, "y_px": 8.0}],
       "mowers": [], "wave": {}, "private": "never send",
       "board": {"rows": 1, "cols": 1, "terrain": [["grass"]]}}
ANSWER = '{"choice":1,"n_ticks":250}'


def policy(*responses, **limits):
    backend = Mock(config={"backend": "offline_test"})
    backend.generate.side_effect = responses
    return LLMAgent(backend, **limits)


def planned(text, choice=0):
    return {"output": json.dumps({"choice": choice, "n_ticks": 100, "plan": text})}


def boundary():
    env = Mock(config={})
    env.start.return_value = {"state": "ready", "max_step_ticks": 1000}
    env.reset.return_value = dict(OBS, episode_id="test", revision=0, terminal={"done": False})
    env.get_legal_actions.return_value = ACTIONS
    return env


class PolicyTests(unittest.TestCase):
    def test_multi_lane_prompt(self):
        choices = ACTIONS + [{"type": "plant", "row": 4, "col": 8, "slot": 3}]
        agent = policy({"output": '{"choice":2,"n_ticks":250}'})
        decision = agent.decide(dict(OBS, adventure_level=4, tutorial="off"), choices)
        self.assertEqual(decision.action, choices[2])
        inputs = agent.drain_calls()[0]["input"]
        self.assertNotIn("requires two plants", inputs["instructions"])
        prompt = json.loads(inputs["prompt"])
        self.assertEqual(prompt["state"]["adventure_level"], 4)
        self.assertEqual(prompt["legal_actions"]["plant"]["3"], [[2, 4, 8]])
        self.assertNotIn("choices", inputs)
        self.assertEqual(compact_choices(prompt, dict(OBS, adventure_level=4, tutorial="off")), choices)

    def test_pool_layers_and_unclipped_coordinates(self):
        cells = [[dict(base=None, main=None, armor=None, overlay=None) for _ in range(9)] for _ in range(6)]
        cells[2][3].update(base="b", main="p")
        board = dict(rows=6, cols=9, occupancy=cells,
                     geometry=dict(left_px=40, top_px=80, cell_width_px=80, cell_height_px=85),
                     terrain=[["water" if r in (2, 3) else "grass"] * 9 for r in range(6)])
        obs = dict(OBS, adventure_level=21, tutorial="off", board=board,
                   plants=[dict(id=pid, type=seed, row=2, col=3, hp=300, state="idle", asleep=False)
                           for pid, seed in (("p", "repeater"), ("b", "lily_pad"))],
                   zombies=[dict(id="z", row=2, body_x_px=800, body_col=9.0, x_px=743.125, y_px=220.0,
                                 water="dry", type="normal", state="walking",
                                 health=dict(body=270, helmet=0, shield=0, flying=0))])
        check_spatial_state(obs)
        prompt = json.loads(build_input(obs, ACTIONS, 1)["prompt"])
        self.assertEqual(compact_choices(prompt, obs), ACTIONS)
        self.assertEqual([p[2] for p in prompt["state"]["plants"]], ["main", "base"])
        self.assertEqual(prompt["state"]["zombies"][0][:3], [2, 9.0, 743.125])
        prompt["state"]["plants"][0][2] = "base"
        with self.assertRaisesRegex(ValueError, "Wrong plants"):
            compact_choices(prompt, obs)
        cells[2][3].update(base="p", main="b")
        with self.assertRaisesRegex(ValueError, "Wrong occupancy"):
            check_spatial_state(obs)

    def test_single_lane_token_without_source(self):
        obs = dict(OBS, collectible_sun=[dict(id="token", value_sun=25, x_px=2.0, y_px=8.5)])
        prompt = json.loads(build_input(obs, ACTIONS, 1)["prompt"])
        self.assertEqual(prompt["state"]["tokens"], [[None, 25, 2.0, 8.5]])
        self.assertEqual(compact_choices(prompt, obs), ACTIONS)

    def test_indexed_roundtrip(self):
        actions = ACTIONS + [dict(type="plant", slot=slot, row=r, col=c)
                             for r in range(5) for c in range(9) for slot in range(4)]
        obs = dict(OBS, adventure_level=4, zombies=[
            dict(id="z", row=2, x_px=65.36878204345703, y_px=251.0, type="conehead", state="walking",
                 health=dict(body=123, helmet=57, shield=0, flying=0))])
        for raw in (actions, actions[:-3], list(reversed(actions))):
            prompt = json.loads(build_input(obs, raw, 3)["prompt"])
            self.assertEqual(compact_choices(prompt, obs), raw)
            for i, action in enumerate(raw):
                decision, _ = parse_output(json.dumps(dict(choice=i, n_ticks=1000)), raw)
                self.assertIs(decision.action, action)
            prompt["legal_actions"]["plant"]["0"][0][0] = prompt["legal_actions"]["wait"]
            with self.assertRaises(ValueError):
                compact_choices(prompt, obs)

    def test_context_stops_before_step(self):
        for code in ("context_budget", "context_unavailable", "context_limit"):
            env, trace = boundary(), StringIO()
            budget = dict(capacity=4096, margin=128, output_reserve=80)
            if code != "context_unavailable":
                budget["estimated_input"] = 4000 if code == "context_budget" else 3700
            agent = policy(BackendError(code, budget))
            agent.config["max_output_tokens"] = 80
            result, = Runner(env, agent, trajectory=trace).run()
            self.assertEqual((result.reason, result.model_calls, result.model_retries), (code, 1, 0))
            env.step.assert_not_called()
            trace.seek(0)
            saved, = read_episodes(trace)
            self.assertEqual(saved["model_errors"], {code: 1})

    def test_invalid_plan_or_choice_does_not_change_memory(self):
        for reply, error in (({"output": ANSWER}, "missing_plan"), (planned(None), "invalid_plan"),
                             (planned("two\nlines"), "invalid_plan"), (planned("x" * (PLAN_LIMIT + 1)), "plan_too_long"),
                             (planned("new", -1), "invalid_choice")):
            agent = policy(planned("old"), reply, planned("new"), planning=True)
            agent.decide(OBS, ACTIONS)
            agent.confirm_step()
            agent.decide(OBS, ACTIONS)
            self.assertEqual(agent.plan, "old")
            _, rejected, accepted = agent.drain_calls()
            self.assertEqual(rejected["error"], error)
            self.assertIsNone(rejected["plan_proposed"])
            self.assertEqual(accepted["plan_before"], "old")
            self.assertEqual(agent.confirm_step(), dict(call=3, plan="new"))
            self.assertIsNone(agent.confirm_step())
            agent.reset(2)
            self.assertEqual(agent.plan, "")

    def test_disabled_plan_never_sent(self):
        agent = policy(planned("ignore"), {"output": ANSWER})
        agent.plan = "stale"
        agent.decide(OBS, ACTIONS)
        rows = agent.drain_calls()
        self.assertEqual(rows[0]["error"], "invalid_shape")
        for row in rows:
            self.assertIsNone(row["plan_before"])
            self.assertNotIn("plan", json.loads(row["input"]["prompt"]))
        self.assertIsNone(agent.confirm_step())

    def test_plans_follow_confirmed_steps_only(self):
        env, trace = boundary(), StringIO()
        agent = policy(planned("one"), planned("two"), planned(""), planned("unconfirmed"), planning=True)

        def step(action, requested, deadline):
            i = env.step.call_count
            self.assertEqual(agent.plan, ["", "one", "two", ""][i - 1])
            if i == 4:
                raise ConnectionError("unconfirmed")
            return dict(requested_ticks=100, executed_ticks=100, stop_reason="budget",
                        observation=dict(env.reset.return_value, revision=i, tick=1200 + 100 * i))

        env.step.side_effect = step
        result, = Runner(env, agent, Budgets(max_decisions=5), trajectory=trace).run()
        self.assertEqual((result.reason, result.steps, result.decisions), ("communication_error", 3, 4))
        self.assertEqual(agent.plan, "")
        self.assertEqual(env.step.call_count, 4)
        trace.seek(0)
        saved, = read_episodes(trace)
        self.assertEqual(saved["steps"], 3)
        records = [json.loads(line) for line in trace.getvalue().splitlines()]
        transitions = [r for r in records if r["kind"] == "transition"]
        self.assertEqual([r["plan_commit"]["plan"] for r in transitions], ["one", "two", ""])
        transitions[0]["plan_commit"]["plan"] = "tamper"
        with self.assertRaisesRegex(ValueError, "Incorrect plan commit"):
            list(read_episodes(map(json.dumps, records)))
        agent.reset(2)
        self.assertIsNone(agent.confirm_step())

    def test_strict_output(self):
        for answer in [
                ANSWER + " extra", "[]", "{}", ANSWER.replace("250", "true"),
                ANSWER.replace("250", "250.0"), ANSWER.replace("250", "NaN"),
                ANSWER.replace("250", "1001"), ANSWER.replace("250", "0"),
                ANSWER.replace("250", '250,"extra":0'), ANSWER.replace("250", '250,"n_ticks":250'),
                ANSWER.replace(":1,", ":true,"), ANSWER.replace(":1,", ":1.0,"),
                ANSWER.replace(":1,", ":-1,"), ANSWER.replace(":1,", ":2,")]:
            with self.subTest(answer=answer), self.assertRaises(AgentError):
                parse_output(answer, ACTIONS)

    def test_retry_success_and_unknown_usage(self):
        agent = policy({"output": "invalid"}, {"output": ANSWER, "usage": {"input_tokens": 10}})
        decision = agent.decide(OBS, ACTIONS)
        self.assertEqual((decision.action, decision.n_ticks), (ACTIONS[1], 250))
        calls = agent.drain_calls()
        self.assertEqual([r["error"] for r in calls], ["invalid_json", None])
        inputs = [json.loads(r["input"]["prompt"]) for r in calls]
        self.assertEqual(inputs[0]["state"], inputs[1]["state"])
        self.assertNotIn("private", inputs[0]["state"])
        self.assertEqual(compact_choices(inputs[1], OBS), ACTIONS)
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
        env = boundary()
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
