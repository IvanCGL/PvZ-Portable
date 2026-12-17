"""Hard Pool: offline contracts, including negative checks. No game or model."""

from copy import deepcopy
import json
from pathlib import Path
import re
from unittest import TestCase

from pvz_ai import Environment, ProtocolError
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import HARD, HARD_TYPES, ENDLESS_TYPES, check_types
from read_trajectory import check_spatial_state, compact_choices
from summarize_survival import combat_changes
from test_loadout import boundary


def hard(phase="playing", stage=1, spawned=0, flags=2):
    obs = boundary(phase, 7, 321)
    obs.update(mode=HARD, survival_stage=stage, observation_version="pool-hard-v1",
               shovel_available=phase == "playing",
               wave=dict(spawned=spawned, total=20, flags_completed=flags, target_flags=10))
    obs["board"]["features"] = []
    return obs


class HardTests(TestCase):
    def test_fixture_guard(self):
        with self.assertRaises(ValueError):
            Environment("-", "-", mode=HARD)
        env = Environment("-", "-", mode=HARD, loadout="agent")
        self.assertEqual(env.config["fixture_setup"]["target_flags"], 10)
        self.assertEqual(len(env.config["fixture_setup"]["candidates"]), 16)
        hello = dict(state="ready", engine_version="test", engine_build="test", modes=["adventure",
                     "pool_survival_normal", HARD], capabilities=["reset", "observe", "get_legal_actions", "step"],
                     step_actions=["plant", "wait", "collect_sun", "select_seeds", "shovel"],
                     hard_fixtures=["pool_survival_agent_10"], adventure_levels=[1, 4, 21], max_step_ticks=1000)
        env._validate("hello", {}, hello)
        with self.assertRaisesRegex(ProtocolError, "Engineering"):
            env._validate("hello", {}, dict(hello, engineering_fixture="hard_boundaries"))

    def test_flags(self):
        for phase, wave, flags in (("playing", 10, 8), ("playing", 11, 9), ("playing", 20, 9),
                                   ("finishing", 20, 9), ("finishing", 20, 10), ("won", 20, 10)):
            obs = hard(phase, 4, wave, flags)
            check_types(obs)
            check_spatial_state(obs)
        for obs in (hard("playing", 4, 20, 10), hard("won", 4, 20, 9), hard("won", 1, 20, 4),
                    hard("stage_transition", 4, 20, 10), hard("seed_selection", 1, 0, 1)):
            with self.assertRaises(ProtocolError):
                check_types(obs)
            with self.assertRaises(ValueError):
                check_spatial_state(obs)

    def test_preview_and_residue(self):
        obs = hard("seed_selection")
        for preview in (None, ["digger", "ducky_tube"]):
            obs["seed_selection"]["enemy_preview"] = preview
            check_types(obs)
            packet = build_input(obs, [], 100)
            self.assertNotIn("No enemy preview", packet["instructions"])
            fields = json.loads(packet["prompt"])
            self.assertEqual(fields["selection"]["enemy_preview"], preview)
            self.assertEqual(compact_choices(fields, obs), [])
        obs = hard()
        obs["board"]["features"] = [dict(type="ice", row=1, left_px=345, right_px=800, first_col=3),
                                    dict(type="ladder", row=0, col=4)]
        p = dict(row=0, col=4, state="squished", type="peashooter", id="a", hp=300, asleep=False)
        obs["plants"] = [p, dict(p, id="b", state="idle", type="sunflower")]
        obs["board"]["occupancy"][0][4]["main"] = "b"
        check_types(obs)
        check_spatial_state(obs)
        actions = [dict(type="wait"), dict(type="shovel", target_id="b")]
        packet = build_input(obs, actions, 100)
        fields = json.loads(packet["prompt"])
        self.assertNotIn("Zombies move left", packet["instructions"])
        self.assertEqual(compact_choices(fields, obs), actions)
        self.assertIsNone(fields["state"]["plants"][0][2])
        fields["state"]["board"]["features"] = []
        with self.assertRaises(ValueError):
            compact_choices(fields, obs)
        obs["board"]["occupancy"][0][4]["main"] = "a"
        with self.assertRaises(ProtocolError):
            check_types(obs)

    def test_loss_attribution(self):
        before = hard()
        before["plants"] = [dict(id="s", row=0, col=1, type="sunflower", hp=250, state="idle"),
                            dict(id="b", row=0, col=2, type="cherry_bomb", hp=300, state="arming")]
        before["board"]["occupancy"][0][1]["main"] = "s"
        after = deepcopy(before)
        after["plants"] = []
        wait = dict(type="wait")
        self.assertEqual(combat_changes(before, after, wait)[0], before["plants"][:1])
        self.assertFalse(combat_changes(before, after, dict(type="shovel", target_id="s"))[0])
        before["seed_packets"][0]["seed"] = "twin_sunflower"
        self.assertFalse(combat_changes(before, after, dict(type="plant", row=0, col=1, slot=0))[0])
        after["plants"] = [dict(before["plants"][0], hp=100)]
        self.assertEqual(combat_changes(before, after, wait)[:2], ([], before["plants"][:1]))
        after["plants"][0]["state"] = "squished"
        self.assertEqual(combat_changes(before, after, wait)[:2], (before["plants"][:1], []))

    def test_native_mapping_and_prompt(self):
        src = Path(__file__).resolve().parents[2] / "src"
        ai = (src / "Lawn/AIAdventure.cpp").read_text()
        names = re.findall(r'case ZOMBIE_\w+: return "(\w+)";', ai)
        self.assertEqual(set(names), ENDLESS_TYPES)
        names = HARD_TYPES
        phases = set(re.findall(r'PHASE_(?:BUNGEE|DIGGER|JACK_IN_THE_BOX|POGO|BOBSLED|DOLPHIN|GARGANTUAR|IMP|BALLOON|LADDER|CATAPULT)_\w+',
                                (src / "ConstEnums.h").read_text()))
        for phase in phases - {"PHASE_DIGGER_CUTSCENE", "PHASE_BUNGEE_CUTSCENE"}:
            self.assertIn(f'case {phase}: return "{phase[6:].lower()}";', ai)
        chooser = ai.split("Json AIAdventure::Selection", 1)[1].split("AIAdventure::TrySelect", 1)[0]
        self.assertIn("ZOMBIE_WAVE_CUTSCENE", chooser)
        self.assertNotIn("mZombiesInWave", chooser)
        self.assertNotIn("mZombieAllowed", chooser)
        obs = hard()
        z = dict(row=2, x_px=810, y_px=222, body_x_px=880, body_col=10, state="walking", water="dry",
                 facing="left", space="ground", eating=False, chilled=False,
                 health=dict(body=90, helmet=0, shield=0, flying=0))
        obs["zombies"] = [dict(z, id=name, type=name) for name in sorted(names)]
        check_types(obs)
        actions = [dict(type="wait")]
        fields = json.loads(build_input(obs, actions, 100)["prompt"])
        self.assertEqual(compact_choices(fields, obs), actions)
        self.assertEqual([r[4] for r in fields["state"]["zombies"]], sorted(names))
        fields["state"]["zombies"][0][-4] = "right"
        with self.assertRaises(ValueError):
            compact_choices(fields, obs)
