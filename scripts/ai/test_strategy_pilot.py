import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from formation_review import FormationReview, make_profile
from pvz_ai.codex_cli import schema
from pvz_ai.llm_prompt import build_input
from pvz_ai.stage_plan import StageMemory
from strategy_memo import with_strategy
from strategy_pilot import ROOT, selection
from test_stage_planning import chooser, endless, FULL_VERSION, FULL_SEEDS, WAIT, plan


class PilotTests(TestCase):
    def test_candidates(self):
        data = selection()
        self.assertEqual(set(data), {"rules", "candidates"})
        self.assertEqual(data["candidates"].count("**小规模实验**"), 3)
        self.assertNotRegex(data["candidates"], "条件比较与选择|最可靠的是|最值得探索的是|Task|玩家|第4旗")

    def test_chooser_only(self):
        text = (ROOT.parent / "docs/reports/TASK_045_STRATEGY_SELECTION.md").read_text()
        memo = text.split("## 战略备忘录\n")[1]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "memo"
            path.write_text(memo)
            base = make_profile()
            trial = with_strategy(base, path)
            path.write_text(memo + "!")
            with self.assertRaises(ValueError):
                with_strategy(base, path)
        memory = StageMemory()
        for stage in (0, 1):
            obs = chooser(stage, [])
            memory.observe(obs)
            battle = endless("playing", stage)
            battle.update(plant_catalog=FULL_VERSION, revision=obs["revision"] + 1, tick=200)
            for packet, seed in zip(battle["seed_packets"], FULL_SEEDS):
                packet.update(seed=seed, imitates=None)
            for state, legal in ((obs, []), (battle, WAIT)):
                a, b = [build_input(state, legal, 1200, memory=memory.context(), formation=FormationReview(p))
                        for p in (base, trial)]
                self.assertEqual(schema(a), schema(b))
                fields = json.loads(b["prompt"])
                self.assertNotIn("action_experience", fields)
                self.assertNotIn("initial_strategy_memo", json.loads(a["prompt"]))
                self.assertNotIn("## 选择摘要", b["prompt"])
                if state is obs:
                    self.assertEqual(fields["initial_strategy_memo"], memo)
                    if stage:
                        self.assertEqual(fields["prior_plan"]["intent"], revised)
                    memory.propose(obs, 1, plan("first"))
                    memory.confirm(dict(observation=battle, events=[]))
                else:
                    self.assertEqual(a, b)
                    self.assertEqual(fields["prior_plan"]["intent"], plan("first"))
                    revised = dict(plan("next"), target_lineup="revised")
                    memory.propose(state, 2, revised)
                    memory.confirm(dict(observation=dict(state, revision=state["revision"]+1), events=[]))

    def test_local_archives(self):
        from strategy_pilot import OUT, archived, materials, PROMPTS
        from strategic_discovery import compact, COMMON
        from pilot_record import steps, stage_stats
        if not (OUT / "review/result.json").is_file():
            self.skipTest("Requires completed local pilot")
        sessions = set()
        for label, file in (("selection", "STRATEGY_SELECTION"), ("review", "MODEL_REVIEW")):
            folder = OUT / label
            data, text, session = archived(folder)
            sessions.add(session)
            expected = "\n".join([PROMPTS[label], COMMON, compact(materials(label))])
            self.assertEqual(expected.encode(), (folder / "input.txt").read_bytes())
            self.assertEqual(text.encode(), (ROOT.parent / f"docs/reports/TASK_045_{file}.md").read_bytes())
        path = OUT / "game.jsonl"
        for call, decision, tr in steps(path):
            sessions.add(call["session_hash"])
            prompt = json.loads(call["input"]["prompt"])
            self.assertNotIn("action_experience", prompt)
            self.assertNotIn("比较直接等待", call["input"]["instructions"])
            self.assertEqual("initial_strategy_memo" in prompt, tr["index"] in (1, 376))
            if "initial_strategy_memo" in prompt:
                self.assertEqual(prompt["initial_strategy_memo"], (OUT / "memo.txt").read_text())
            if tr["index"] == 376:
                self.assertEqual(prompt["previous_stage"]["spent"], 5925)
                self.assertEqual(prompt["spatial_history"]["step"], 375)
        self.assertEqual(len(sessions), 657)
        self.assertEqual([(g["flags"], g["end"]) for g in stage_stats(path)], [(2, 150), (4, 450)])
