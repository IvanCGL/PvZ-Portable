"""Shovel-specific checks. No worker, CLI session or game access."""

import json
import unittest
from unittest.mock import Mock

from pvz_ai import LLMAgent, ProtocolError
from pvz_ai.agents import AgentError
from pvz_ai.codex_cli import CodexCLI, decode, schema
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import check_shovel_actions, check_step, valid_action
from read_trajectory import check_compact_call, check_survival_boundary, compact_choices
from test_codex_cli import events
from test_survival import state, step


class ShovelTests(unittest.TestCase):
    def setUp(self):
        self.obs = state(0, 0, "playing", 5, 1100, 1)
        self.obs["shovel_available"] = True
        for i, (layer, seed) in enumerate((("main", "cattail"), ("armor", "pumpkin"))):
            uid = f"ep1-plant-{i}"
            self.obs["plants"].append(dict(id=uid, row=2, col=3, type=seed, hp=300, state="idle", asleep=False))
            self.obs["board"]["occupancy"][2][3][layer] = uid
        self.actions = [dict(type="wait"), dict(type="plant", row=0, col=2, slot=1),
                        dict(type="shovel", target_id="ep1-plant-0"),
                        dict(type="shovel", target_id="ep1-plant-1")]

    def test_model_pipeline(self):
        req = build_input(self.obs, self.actions, 10)
        prompt = json.loads(req["prompt"])
        self.assertEqual(prompt["legal_actions"]["shovel"],
                         [[2, "cattail", 2, 3, "main"], [3, "pumpkin", 2, 3, "armor"]])
        self.assertEqual(compact_choices(prompt, self.obs), self.actions)
        spec = schema(req)
        self.assertEqual(spec["properties"]["n_ticks"]["minimum"], 1)
        backend = Mock(config=CodexCLI().config)
        for ticks in (1, 17, 1000):
            output = json.dumps(dict(choice=2, n_ticks=ticks))
            backend.generate.return_value = decode(0, events(output), b"", spec,
                                                    first_shovel_choice=req["first_shovel_choice"])
            agent = LLMAgent(backend, max_calls=10, max_retries=0)
            decision = agent.decide(self.obs, self.actions)
            self.assertEqual((decision.action, decision.n_ticks), (self.actions[2], ticks))
            row, = agent.drain_calls()
            self.assertEqual(check_compact_call(row, self.obs, agent.config, None),
                             (self.actions, self.actions[2], ticks))
        prompt["legal_actions"]["shovel"][0][-1] = "armor"
        with self.assertRaises(ValueError):
            compact_choices(prompt, self.obs)

    def test_tick_limits(self):
        spec = schema(build_input(self.obs, self.actions, 10))
        for i, n in [(0, 1), (1, 99), (2, 0), (3, 1001), (2, True), (2, 1.0)]:
            output = json.dumps(dict(choice=i, n_ticks=n))
            with self.assertRaises(AgentError):
                parse_output(output, self.actions)
            with self.assertRaises(BackendError):
                decode(0, events(output), b"", spec, first_shovel_choice=2)
        self.assertEqual(schema(build_input(self.obs, self.actions[:2], 10))["properties"]["n_ticks"]["minimum"], 100)
        with self.assertRaises(AgentError):
            parse_output('{"choice":0,"n_ticks":1}', [dict(type="collect_sun", id="x")])
        with self.assertRaises(AgentError):
            parse_output('{"choice":3}', self.actions)

    def test_scope_and_order(self):
        self.assertTrue(all(valid_action(a) for a in self.actions))
        check_shovel_actions(self.obs, self.actions)
        for phase in ("seed_selection", "starting", "stage_transition", "finishing", "lost", "won"):
            with self.assertRaises(ProtocolError):
                check_shovel_actions(dict(self.obs, phase=phase), self.actions)
        for obs in (dict(self.obs, mode="adventure"), dict(self.obs, shovel_available=False)):
            with self.assertRaises(ProtocolError):
                check_shovel_actions(obs, self.actions)
        for actions in (self.actions[::-1], self.actions + self.actions[2:], self.actions + self.actions[:1]):
            with self.assertRaises(ProtocolError):
                check_shovel_actions(self.obs, actions)

    def test_event_bound_to_commit_not_end_of_step(self):
        # The new pad and shell can also disappear during a long step.
        result = step(state(0, 0, "playing", 6, 2100, 2), 1000, 1000, "budget")
        event = dict(type="shoveled", seed="cattail", row=2, col=3, target_id="ep1-plant-0",
                     layer="main", tick=1100, survival_stage=0, sun_delta=0,
                     restored_lily_pad_id="ep1-plant-2", ladder_removed=False)
        result["events"] = [event]
        check_step(self.obs, result, 1000, self.actions[2])
        check_survival_boundary(self.obs, result["observation"], result, self.actions[2])
        for change in ([], [dict(event, tick=2100)], [dict(event, layer="armor")],
                       [dict(event, restored_lily_pad_id=None)], [dict(event, sun_delta=25)], [event, event]):
            broken = dict(result, events=change)
            with self.assertRaises(ProtocolError):
                check_step(self.obs, broken, 1000, self.actions[2])
            with self.assertRaises(ValueError):
                check_survival_boundary(self.obs, result["observation"], broken, self.actions[2])
        with self.assertRaises(ProtocolError):
            check_step(self.obs, result, 1000, self.actions[0])
