"""Offline synthetic boundary and model-format checks. No backend or worker."""

import json
from unittest import TestCase
from unittest.mock import Mock

from pvz_ai import RuleAgent, RandomAgent, Environment, LLMAgent, ProtocolError
from pvz_ai.agents import AgentError
from pvz_ai.codex_cli import CodexCLI, decode, schema
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.llm_prompt import build_input, PLANT_RULES
from pvz_ai.protocol import CANDIDATES, SURVIVAL, allowed, check_types, check_step, select_action
from read_trajectory import check_compact_call, check_spatial_state, check_survival_boundary, compact_choices
from test_codex_cli import events
from test_survival import state, step


def boundary(phase, rev, tick):
    obs = state(1, 1, phase, rev, tick, 0)
    obs.update(loadout_control="agent", seed_selection=None)
    if phase == "seed_selection":
        candidates = [dict(seed=n, available=True, carried_ticks=15 if n == "pumpkin" else 0,
                           on_install_ticks=15 if n == "pumpkin" else 0, cost_sun=100, recharge_ticks=751)
                      for n in CANDIDATES]
        obs.update(seed_packets=[], seed_selection=dict(count=10, candidates=candidates, distinct=True,
                   ordered=True, previous=list(RuleAgent.decks[0]), enemy_preview=None, imitater=False))
    else:
        for p, name in zip(obs["seed_packets"], RuleAgent.decks[1]):
            p["seed"] = name
    return obs


class LoadoutTests(TestCase):
    def test_profile_and_identity(self):
        fixed, dynamic = [Environment("-", "-", mode=SURVIVAL, loadout=x).config["fixture_setup"]
                          for x in ("fixed", "agent")]
        self.assertEqual(fixed["purchases"], dynamic["purchases"])
        self.assertEqual((dynamic["slots"], dynamic["unlocked_seeds"]), (10, 49))
        self.assertEqual(list(CANDIDATES), dynamic["candidates"])
        self.assertTrue(set(CANDIDATES) <= PLANT_RULES.keys())
        self.assertIsNone(dynamic["fixed_deck"])
        obs = boundary("seed_selection", 5, 700)
        for agent in (RuleAgent(), RandomAgent(16)):
            agent.reset(1)
            self.assertTrue(allowed(obs, [], agent.decide(obs, []).action))
        action = select_action(RuleAgent.decks[1])
        self.assertTrue(allowed(obs, [], action))  # twin without sunflower
        next(c for c in obs["seed_selection"]["candidates"] if c["seed"] == "pumpkin")["available"] = False
        self.assertFalse(allowed(obs, [], action))

    def test_format(self):
        obs = boundary("seed_selection", 5, 700)
        request = build_input(obs, [], 500)
        spec = schema(request)
        self.assertEqual(spec["required"], ["seeds", "n_ticks"])
        self.assertEqual(compact_choices(json.loads(request["prompt"]), obs), [])
        names = list(RuleAgent.decks[1])
        for invalid in (names[:9], names + ["cattail"], names[:9] + ["imitater"], [0]*10, names[:9]+names[:1]):
            text = json.dumps(dict(seeds=invalid, n_ticks=150))
            with self.assertRaises(BackendError):
                decode(0, events(text), b"", spec)
            with self.assertRaises(AgentError):
                parse_output(text, [], seed_ids=request["seed_ids"])
        for ticks in (True, 99, 1001):
            with self.assertRaises(BackendError):
                decode(0, events(json.dumps(dict(seeds=names, n_ticks=ticks))), b"", spec)
        response = decode(0, events(json.dumps(dict(seeds=names, n_ticks=100))), b"", spec)
        decision, _ = parse_output(response["output"], [], seed_ids=request["seed_ids"])
        self.assertEqual(decision.action, select_action(names))
        self.assertEqual(decision.n_ticks, 100)

    def test_synthetic_model_choice_and_reader(self):
        obs = boundary("seed_selection", 5, 700)
        names = list(reversed(RuleAgent.decks[0]))
        backend = Mock(config=CodexCLI(timeout_seconds=90).config)
        backend.generate.return_value = {"output": json.dumps(dict(seeds=names, n_ticks=500))}
        agent = LLMAgent(backend, max_calls=2, max_retries=0)
        choice = agent.decide(obs, [])
        record, = agent.drain_calls()
        self.assertEqual(check_compact_call(record, obs, agent.config, None), ([], choice.action, 500))
        self.assertTrue(allowed(obs, [], choice.action))
        self.assertEqual(choice.action, select_action(names))
        record["input"]["seed_ids"].reverse()
        with self.assertRaises(ValueError):
            check_compact_call(record, obs, agent.config, None)
        backend.generate.return_value = {"output": json.dumps(dict(seeds=names[:9], n_ticks=500))}
        with self.assertRaisesRegex(AgentError, "invalid_seeds"):
            agent.decide(obs, [])
        bad, = agent.drain_calls()
        self.assertEqual((bad["error"], bad["call"], backend.generate.call_count), ("invalid_seeds", 2, 2))

    def test_warning_and_same_deck(self):
        old = boundary("seed_selection", 5, 700)
        old["seed_selection"]["previous"] = list(RuleAgent.decks[1])
        action = select_action(RuleAgent.decks[1])
        self.assertTrue(allowed(old, [], action))
        response = step(boundary("playing", 6, 1100), 700, 400, "stage_started")
        check_step(old, response, 700, action)
        old.update(survival_stage=0, wave=dict(spawned=0, total=10, flags_completed=0))
        old["seed_selection"]["previous"] = []
        risky = [n for n in CANDIDATES if n not in ("sunflower", "lily_pad", "twin_sunflower")][:10]
        choice = select_action(risky)
        self.assertTrue(allowed(old, [], choice))
        response["observation"].update(survival_stage=0, wave=old["wave"])
        for packet, name in zip(response["observation"]["seed_packets"], risky):
            packet["seed"] = name
        response["events"] = [dict(type="warning_accepted", key=f"[SEED_CHOOSER_{key}_WARNING]")
                              for key in ("SUN", "POOL")]
        check_step(old, response, 700, choice)
        check_survival_boundary(old, response["observation"], response)

    def test_split_and_direct_entry(self):
        choose = boundary("seed_selection", 7, 999)
        action = select_action(RuleAgent.decks[1])
        for before, result, act in [
                (choose, step(boundary("playing", 8, 1300), 900, 301, "stage_started"), action),
                (choose, step(boundary("starting", 8, 1000), 1, 1, "budget"), action),
                (boundary("starting", 8, 1000), step(boundary("playing", 9, 1300), 900, 300, "stage_started"),
                 dict(type="wait"))]:
            check_types(before)
            check_spatial_state(before)
            check_step(before, result, result["requested_ticks"], act)
            check_survival_boundary(before, result["observation"], result)
            result["observation"]["seed_packets"].reverse()
            with self.assertRaises(ProtocolError):
                check_step(before, result, result["requested_ticks"], act)

    def test_battle_rules_and_layers(self):
        obs = boundary("playing", 9, 1300)
        for i, (name, layer) in enumerate([("lily_pad", "base"), ("sunflower", "main"), ("pumpkin", "armor")]):
            obs["board"]["occupancy"][2][1][layer] = str(i)
            obs["plants"].append(dict(id=str(i), row=2, col=1, type=name, hp=300, state="idle", asleep=False))
        check_types(obs)
        check_spatial_state(obs)
        actions = [dict(type="wait"), dict(type="plant", slot=0, row=2, col=1)]
        req = build_input(obs, actions, 202)
        prompt = json.loads(req["prompt"])
        self.assertNotIn("selection", prompt)
        self.assertNotIn("seed_ids", req)
        self.assertIn("sunflower", prompt["plant_rules"])
        self.assertNotIn("cattail", prompt["plant_rules"])
        self.assertEqual(compact_choices(prompt, obs), actions)
        self.assertEqual(schema(req)["required"], ["choice", "n_ticks"])
        obs["board"]["occupancy"][2][1]["armor"] = None
        with self.assertRaises(ValueError):
            check_spatial_state(obs)
