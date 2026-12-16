"""Offline fixtures for boundary accounting. No worker or backend is launched."""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from pvz_ai import Budgets, Environment, ProtocolError, RuleAgent, Runner
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import SURVIVAL, SURVIVAL_DECK, check_step, check_types
from read_trajectory import check_spatial_state, compact_choices, read_episodes
from summarize_survival import summarize


def state(stage, flags, phase, rev, tick, wave=10):
    empty = dict(base=None, main=None, armor=None, overlay=None)
    board = dict(rows=6, cols=9, terrain=[["water" if r in (2, 3) else "grass"] * 9 for r in range(6)],
                 occupancy=[[dict(empty) for _ in range(9)] for _ in range(6)],
                 geometry=dict(left_px=40, top_px=80, cell_width_px=80, cell_height_px=85))
    done = phase in ("won", "lost")
    return dict(episode_id="ep1", mode=SURVIVAL, adventure_level=None, survival_stage=stage,
                phase=phase, tick=tick, revision=rev, terminal=dict(done=done, outcome=phase if done else None),
                wave=dict(spawned=wave, total=10, flags_completed=flags), tutorial="off", board=board,
                plants=[], zombies=[], mowers=[], collectible_sun=[], sun=dict(balance=50, pending=0),
                seed_packets=[dict(slot=i, seed=seed, cost_sun=100, active=False, cooldown_ticks=99)
                              for i, seed in enumerate(SURVIVAL_DECK)])


def step(obs, requested, executed, reason):
    return dict(observation=obs, requested_ticks=requested, executed_ticks=executed,
                events=[], stop_reason=reason)


class SurvivalTests(unittest.TestCase):
    def test_separate_profiles(self):
        setup = Environment("unused", "unused", mode=SURVIVAL).config["fixture_setup"]
        self.assertEqual((setup["slots"], setup["unlocked_seeds"]), (10, 49))
        self.assertEqual(setup["purchases"]["packet_upgrade"], 4)
        self.assertEqual(sum(setup["purchases"].values()), 13)
        self.assertNotIn("pool_cleaner", setup["purchases"])
        self.assertEqual(setup["purchases"]["imitater"], 1)
        adventure = Environment("unused", "unused", level=21).config["fixture_setup"]
        self.assertEqual(adventure["purchases"], [])
        self.assertEqual(adventure["fixed_deck"], list(SURVIVAL_DECK[:6]))
        with self.assertRaises(ValueError):
            Environment("unused", "unused", mode=SURVIVAL, level=21)

    def test_legal_prompt_and_layers(self):
        obs = state(2, 2, "playing", 18, 9000)
        for i, (seed, layer) in enumerate([("lily_pad", "base"), ("repeater", "main")]):
            obs["plants"].append(dict(id=str(i), type=seed, row=2, col=0, hp=300, state="idle", asleep=False))
            obs["board"]["occupancy"][2][0][layer] = str(i)
        actions = [dict(type="wait"), dict(type="plant", slot=7, row=2, col=0)]
        check_spatial_state(obs)
        req = build_input(obs, actions, 950)
        prompt = json.loads(req["prompt"])
        self.assertEqual(prompt["state"]["survival_stage"], 2)
        self.assertEqual(prompt["calls_left_including_this"], 950)
        self.assertNotIn("plan", prompt)
        self.assertNotIn("Adventure 3-1", req["instructions"])
        self.assertEqual(compact_choices(prompt, obs), actions)
        prompt["state"]["survival_stage"] = 0
        with self.assertRaises(ValueError):
            compact_choices(prompt, obs)

    def test_results(self):
        for obs in (state(0, 0, "playing", 1, 1), state(3, 4, "stage_transition", 8, 10),
                    state(4, 4, "finishing", 9, 11), state(4, 5, "finishing", 10, 12),
                    state(4, 5, "won", 11, 13), state(2, 2, "lost", 2, 5)):
            check_types(obs)
            check_spatial_state(obs)
        for obs in (state(0, 1, "playing", 1, 1), state(0, 1, "won", 2, 5),
                    state(4, 4, "won", 2, 5), state(4, 5, "stage_transition", 3, 6)):
            with self.assertRaises(ProtocolError):
                check_types(obs)
            with self.assertRaises(ValueError):
                check_spatial_state(obs)
        check_step(state(4, 5, "finishing", 8, 11), step(state(4, 5, "won", 9, 21), 500, 10, "terminal"), 500)
        check_step(state(0, 0, "playing", 1, 5), step(state(0, 0, "lost", 2, 6), 100, 1, "terminal"), 100)
        with self.assertRaises(ProtocolError):
            check_step(state(0, 0, "playing", 1, 5), step(state(1, 1, "playing", 2, 6), 1, 1, "budget"), 1)

    def test_budget_through_repick_and_error(self):
        env = Mock(config=Environment("unused", "unused", mode=SURVIVAL).config)
        env.start.side_effect = lambda: dict(state="ready", max_step_ticks=1000, engine_build="offline")
        env.reset.return_value = state(0, 0, "playing", 0, 700, 0)
        env.get_legal_actions.return_value = [dict(type="wait")]
        steps = [step(state(0, 1, "stage_transition", 1, 760), 80, 60, "stage_transition"),
                 step(state(1, 1, "stage_transition", 2, 1760, 0), 1000, 1000, "budget"),
                 step(state(1, 1, "playing", 3, 1770, 0), 15, 10, "stage_started"),
                 step(state(1, 1, "playing", 4, 1775, 0), 5, 5, "budget")]
        before = env.reset.return_value
        for item in steps:
            check_step(before, item, item["requested_ticks"])
            before = item["observation"]
        env.step.side_effect = steps
        log = StringIO()
        Runner(env, RuleAgent(), Budgets(6, 1075, 5), trajectory=log).run()
        log.seek(0)
        result, = read_episodes(log)
        self.assertEqual((result["outcome"], result["reason"], result["ticks"], result["steps"]),
                         ("interrupted", "tick_limit", 1075, 4))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "boundary.jsonl"
            path.write_text(log.getvalue())
            report = summarize(path, details=True)
            self.assertEqual([s["ticks"] for s in report["stages"]], [1070, 5])
            self.assertEqual(report["repicks"][0]["ticks"], 1010)
            self.assertEqual(report["repicks"][0]["after"]["stage"], 1)
        self.assertEqual(env.reset.call_count, 1)
        env.step.side_effect = [steps[0], ProtocolError("unconfirmed")]
        result, = Runner(env, RuleAgent(), Budgets(6, 1075, 5)).run()
        self.assertEqual((result.outcome, result.reason, result.steps), ("error", "communication_error", 1))
        self.assertEqual(env.step.call_count, 6)


if __name__ == "__main__":
    unittest.main()
