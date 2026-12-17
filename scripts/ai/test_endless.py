"""Endless protocol and budget boundaries. No subprocess or model calls."""

from copy import deepcopy
import json
from time import monotonic
from unittest import TestCase
from unittest.mock import Mock

from pvz_ai import Budgets, Environment, ProtocolError, Runner
from pvz_ai.llm_prompt import build_input, pool_facts
from pvz_ai.protocol import ENDLESS, check_types, check_step
from pvz_ai.runner import EpisodeResult
from read_trajectory import check_spatial_state, compact_choices
from test_hard import hard


def endless(phase="playing", stage=5):
    state = hard(phase, stage, 0, 2 * stage)
    state.update(mode=ENDLESS, observation_version="pool-endless-v1")
    state["wave"]["target_flags"] = None
    return state


class EndlessTests(TestCase):
    def test_cap_before_calls(self):
        obs = endless("seed_selection", 10)
        env = Environment("-", "-", mode=ENDLESS, loadout="agent")
        with self.assertRaisesRegex(ProtocolError, "Engineering"):
            env._validate("hello", {}, dict(state="ready", engine_version="test", engine_build="test",
                modes=["adventure", "pool_survival_normal", "pool_survival_hard", ENDLESS],
                capabilities=["reset", "observe", "get_legal_actions", "step"], adventure_levels=[1, 4, 21],
                step_actions=["plant", "wait", "collect_sun", "select_seeds", "shovel"],
                max_step_ticks=1000, engineering_fixture="endless_boundaries"))
        runner = Runner(env, Mock(), Budgets(evaluation_flag_cap=20))
        result = EpisodeResult("test", 1)
        runner._play(obs, result, monotonic() + 5, 1000)
        self.assertEqual((result.outcome, result.reason, result.decisions), ("interrupted", "flag_limit", 0))
        runner.agent.decide.assert_not_called()
        for cap in (True, -2, 0, 19, 20.0):
            with self.assertRaises(ValueError):
                Budgets(evaluation_flag_cap=cap)

    def test_nonterminal(self):
        for n in (5, 10, 11):
            obs = endless("seed_selection", n)
            obs["seed_selection"]["enemy_preview"] = ["bungee", "redeye_gargantuar"]
            check_types(obs)
            check_spatial_state(obs)
            self.assertIn("No final flag", build_input(obs, [], 100)["instructions"])
        fake = endless("won", 4)
        fake["wave"].update(flags_completed=10, spawned=20)
        capped = endless()
        capped["wave"]["target_flags"] = 20
        for obs in (fake, capped, hard("playing", 5, 0, 10)):
            with self.assertRaises(ProtocolError):
                check_types(obs)
            with self.assertRaises(ValueError):
                check_spatial_state(obs)

    def test_active_and_detached(self):
        obs = endless()
        p = dict(row=0, col=0, id="p", type="peashooter", type_layer="main", occupied_layer="main",
                 hp=300, state="idle", working=False, bungee_state="grabbed", asleep=False)
        obs["plants"] = [p]
        cell = obs["board"]["occupancy"][0][0]
        cell["main"] = "p"
        check_types(obs)
        self.assertEqual(pool_facts(obs)["sustained_shooters_by_row"]["0"], 0)
        p.update(occupied_layer=None, bungee_state="rising")
        obs["plants"].append(dict(p, id="q", occupied_layer="main", working=True, bungee_state="none"))
        cell["main"] = "q"
        check_types(obs)
        check_spatial_state(obs)
        self.assertEqual(pool_facts(obs)["sustained_shooters_by_row"]["0"], 1)
        actions = [dict(type="wait"), dict(type="shovel", target_id="p")]
        fields = json.loads(build_input(obs, actions, 1)["prompt"])
        self.assertEqual(compact_choices(fields, obs), actions)
        fields["legal_actions"]["shovel"][0][-1] = "q"
        with self.assertRaises(ValueError):
            compact_choices(fields, obs)

    def test_crosshair_is_not_a_hold(self):
        obs = endless()
        p = dict(row=0, col=1, id="p", type="sunflower", type_layer="main", occupied_layer="main",
                 hp=300, state="idle", working=True, bungee_state="none", asleep=False)
        obs["plants"] = [p]
        obs["board"]["occupancy"][0][1]["main"] = p["id"]
        z = dict(id="z", type="bungee", row=0, x_px=120, y_px=80, body_x_px=160, body_col=1,
                 state="bungee_at_bottom", target_col=1, target_plant_id=None, altitude_px=0,
                 water="dry", facing="left", eating=False, chilled=False, space="ground",
                 health=dict(body=450, helmet=0, shield=0, flying=0))
        obs["zombies"] = [z]
        check_types(obs)
        check_spatial_state(obs)
        z.update(target_plant_id=p["id"])
        with self.assertRaises(ProtocolError):
            check_types(obs)
        with self.assertRaises(ValueError):
            check_spatial_state(obs)
        z.update(state="bungee_grabbing")
        p.update(bungee_state="grabbed", working=False)
        check_types(obs)
        check_spatial_state(obs)
        z.update(target_col=2)
        with self.assertRaises(ProtocolError):
            check_types(obs)
        with self.assertRaises(ValueError):
            check_spatial_state(obs)

    def test_debit(self):
        obs = endless()
        new = deepcopy(obs)
        new.update(tick=obs["tick"]+1, revision=obs["revision"]+1)
        card = obs["seed_packets"][0]
        card["cost_sun"] = 350
        event = dict(type="planted", tick=obs["tick"], seed=card["seed"], row=1, col=0,
                     plant_id=obs["episode_id"]+"-plant-3", cost_sun=350, sun_delta=-350)
        step = dict(observation=new, requested_ticks=1, executed_ticks=1, events=[event], stop_reason="budget")
        action = dict(type="plant", row=1, col=0, slot=0)
        check_step(obs, step, 1, action)
        event["sun_delta"] = -150
        with self.assertRaises(ProtocolError):
            check_step(obs, step, 1, action)
