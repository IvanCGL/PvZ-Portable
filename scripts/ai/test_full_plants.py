"""Offline only. Synthetic choices exercise the same schema as the CLI."""

import json
from unittest import TestCase
from unittest.mock import Mock

from pvz_ai import Budgets, Decision, LLMAgent, Environment, ProtocolError, Runner
from pvz_ai.agents import AgentError
from pvz_ai.codex_cli import CodexCLI, decode, schema
from pvz_ai.llm_backend import BackendError
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_prompt import PLANT_RULES, build_input
from pvz_ai.protocol import (ENDLESS, FULL_SEEDS, FULL_VERSION, COPY_TARGETS, allowed,
                             check_types, check_shovel_actions, select_action, selectable_names)
from read_trajectory import check_cannon_actions, check_compact_call, compact_choices
from test_codex_cli import events
from test_loadout import boundary


class FullTests(TestCase):
    def test_catalog(self):
        self.assertEqual(set(PLANT_RULES), set(FULL_SEEDS))
        before, after = [Environment("-", "-", mode=ENDLESS, loadout="agent", catalog=x).config
                         for x in ("legacy16", "full49")]
        self.assertNotEqual(before["fixture"], after["fixture"])
        self.assertEqual(before["fixture_setup"]["purchases"], after["fixture_setup"]["purchases"])
        with self.assertRaises(ValueError):
            Environment("-", "-", catalog="full49")

    def test_chooser(self):
        obs = boundary("seed_selection", 5, 700)
        obs["board"]["features"] = []
        obs.update(plant_catalog=FULL_VERSION)
        spec = obs["seed_selection"]
        base = dict(spec["candidates"][0], carried_ticks=0, on_install_ticks=0)
        cards = [dict(base, seed=n) for n in FULL_SEEDS[:-1]]
        cards.append(dict(seed="imitater", targets=cards[:40], available=True))
        spec.update(candidates=cards, imitater=True)
        check_types(obs)
        msg = build_input(obs, [], 12)
        ids = selectable_names(spec)
        self.assertEqual(len(ids), 88)
        self.assertEqual(ids, msg["seed_ids"])
        self.assertEqual(ids, schema(msg)["properties"]["seeds"]["items"]["enum"])
        for target in COPY_TARGETS:
            deck = ["imitater:" + target, *FULL_SEEDS[:9]]
            raw = json.dumps(dict(seeds=deck, n_ticks=100))
            choice, _ = parse_output(raw, [], seed_ids=ids)
            self.assertTrue(allowed(obs, [], choice.action))
            self.assertEqual(choice.action["seeds"][0]["imitates"], target)
        for name in ("imitater", "imitater:spikerock", "imitater:imitater", "imitater:coffee_bean"):
            bad = [name, "imitater:starfruit", *FULL_SEEDS[:8]]
            raw = json.dumps(dict(seeds=bad, n_ticks=100))
            with self.assertRaises(BackendError):
                decode(0, events(raw), b"", schema(msg))
            with self.assertRaises(AgentError):
                parse_output(raw, [], seed_ids=ids)
            self.assertFalse(allowed(obs, [], select_action(bad)))
        backend = Mock(config=CodexCLI(timeout_seconds=90).config)
        backend.generate.return_value = dict(output=json.dumps(dict(seeds=deck, n_ticks=100)))
        agent = LLMAgent(backend, max_calls=12, max_retries=0)
        answer = agent.decide(obs, [])
        call, = agent.drain_calls()
        self.assertEqual(check_compact_call(call, obs, agent.config, None), ([], answer.action, 100))

    def test_cannon_budget_never_leaves_a_targeting_cursor(self):
        action = dict(type="fire_cob", target_id="p0", row=2, col=4)
        env = Mock(config={})
        env.start.return_value = dict(state="ready", max_step_ticks=1000)
        env.reset.return_value = dict(episode_id="ep1", mode=ENDLESS, phase="playing")
        env.get_legal_actions.return_value = [action]
        agent = Mock(spec=["name", "config", "reset", "decide"])
        agent.decide.return_value = Decision(action, 100)
        result, = Runner(env, agent, Budgets(2, 30, 10)).run()
        self.assertEqual((result.reason, result.ticks, result.steps), ("tick_limit", 0, 0))
        env.step.assert_not_called()

    def test_cannon_ranges_and_footprint(self):
        obs = boundary("playing", 5, 700)
        obs["board"]["features"] = []
        obs.update(plant_catalog=FULL_VERSION, shovel_available=True)
        for packet in obs["seed_packets"]:
            packet["imitates"] = None
        obs["plants"] = []
        legal = [dict(type="wait")]
        for i in (0, 1):
            uid = f"p{i}"
            obs["plants"].append(dict(id=uid, row=i, col=0, hp=300, type="cob_cannon", state="cobcannon_ready",
                                      type_layer="main", occupied_layer="main", bungee_state="none",
                                      working=True, width=2, asleep=False, imitated=False, imitates=None,
                                      wake_ticks=0, state_ticks=0, special_ticks=0, shooting_ticks=0))
            for cell in obs["board"]["occupancy"][i][:2]:
                cell["main"] = uid
            legal.extend(dict(type="fire_cob", target_id=uid, row=r, col=c) for r in range(6) for c in range(9))
        legal.append(dict(type="shovel", target_id="p0"))
        check_types(obs)
        check_shovel_actions(obs, legal)
        check_cannon_actions(obs, legal)
        with self.assertRaises(ValueError):
            check_cannon_actions(obs, legal[:50] + legal[51:])
        data = build_input(obs, legal, 2)
        fields = json.loads(data["prompt"])
        self.assertNotIn("imitater", fields["plant_rules"])
        self.assertEqual(compact_choices(fields, obs), legal)
        for i, action in enumerate(legal):
            ticks = 1 if action["type"] == "shovel" else 100
            decision, _ = parse_output(json.dumps(dict(choice=i, n_ticks=ticks)), legal)
            self.assertEqual(decision.action, action)
        with self.assertRaises(AgentError):
            parse_output('{"choice":1,"n_ticks":1}', legal)
        obs["board"]["occupancy"][0][1]["main"] = None
        with self.assertRaises(ProtocolError):
            check_types(obs)
