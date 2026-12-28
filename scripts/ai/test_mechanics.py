"""Public-state injection tests with synthetic backend only."""
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import Mock

from knowledge.integration import Knowledge, assemble, context, freeze, inject, replay, verify
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.codex_cli import schema
from pvz_ai.llm_prompt import build_input
from read_trajectory import read_episodes
from test_stage_planning import ENDLESS, FULL_SEEDS, FULL_VERSION, WAIT, chooser, endless, offline, plan, reply


class IntegrationTests(TestCase):
    def test_facets(self):
        kb = Knowledge()
        self.assertEqual(len(kb.facets), 7)
        self.assertEqual(kb.entries["attack.winter"]["facet"]["values"]["flags"], 6)
        self.assertEqual(kb.query(id="attack.winter", subject="zombie.screen_door")[0]["status"], "partial")
        for key, f in kb.facets.items():
            self.assertTrue(f["question"])
            self.assertEqual(key in freeze()["cards"], "confirmed" in f)

    def test_budget_and_preview(self):
        obs = chooser(preview=["bungee", "catapult", "screen_door"])
        base = build_input(obs, [], 10)
        self.assertNotIn("mechanics", base)
        profile = freeze()
        extra = inject(base, profile, obs)
        self.assertEqual(schema(base), schema(extra))
        self.assertEqual(extra, inject(base, profile, dict(obs, hidden_future="x")))
        receipt = extra["mechanics"]
        self.assertIn("attack.winter", receipt["selected"])
        self.assertEqual(receipt["selected"].count("interaction.umbrella"), 1)
        self.assertTrue(receipt["omitted_budget"])
        self.assertLessEqual(receipt["bytes"], 1600)
        self.assertTrue(replay(extra, profile, obs, [], None))
        tiny = inject(base, freeze(1), obs)
        self.assertEqual(tiny["prompt"], base["prompt"])
        profile["budget"] = 123
        self.assertFalse(verify(profile))

    def test_review(self):
        obs = chooser()
        c = context(obs, [{"type": "cob_fired"}], review=True)
        self.assertIn("timing.cob", assemble(freeze(), [c], 100, review=True)["selected"])

    def test_confirmed_history(self):
        for version in ("legacy", "decision"):
            with self.subTest(version=version):
                self.check_confirmed_history(version)

    def check_confirmed_history(self, version):
        env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"])
        env.reset.return_value = chooser(preview=["gargantuar"])
        env.get_legal_actions.side_effect = [[], WAIT]
        state = endless("starting", 0)
        state.update(plant_catalog=FULL_VERSION, revision=1, tick=200)
        for p, seed in zip(state["seed_packets"], FULL_SEEDS):
            p.update(seed=seed, imitates=None)
        env.step.side_effect = [dict(observation=o, stop_reason="budget", events=[],
                                     requested_ticks=100, executed_ticks=100)
                                for o in (state, dict(state, revision=2, tick=300))]
        agent = offline(reply(plan("original"), True), reply(None))
        agent.config["mechanics"] = freeze(version=version)
        stream = StringIO()
        Runner(env, agent, Budgets(max_decisions=2), stream).run()
        lines = stream.getvalue().splitlines()
        result, = read_episodes(lines)
        self.assertEqual(result["steps"], 2)
        self.assertEqual(agent.backend.generate.call_count, 2)
        row = json.loads(lines[1])
        self.assertIn("movement.throw", row["input"]["mechanics"]["selected"])
        row["input"]["mechanics"]["selected"] = []
        lines[1] = json.dumps(row)
        with self.assertRaises(ValueError):
            list(read_episodes(lines))
