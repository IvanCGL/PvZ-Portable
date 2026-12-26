"""Offline only. Use confirmed transitions, never future results, for chooser feedback."""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from formation_review import FormationReview, make_profile
from preview_formation import archive, prepare
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.codex_cli import CodexAgent, schema
from pvz_ai.llm_prompt import build_input
from pvz_ai.stage_plan import CONFIG
from read_trajectory import read_episodes
from retrospective import overview, prepare as prepare_review
from summarize_survival import summarize
from test_codex_cli import OFFLINE, events
from test_stage_planning import ENDLESS, FULL_SEEDS, FULL_VERSION, WAIT, chooser, endless, plan, reply

EXPERIENCE = Path(__file__).parent / "experiences/task026-v1.json"
HISTORY = EXPERIENCE.parents[3] / "logs/task031/game.jsonl"


class FormationTests(TestCase):
    def test_profile_is_versioned_and_frozen(self):
        original = make_profile()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "guide.md"
            path.write_text("方法版本 `formation-review-v2`\nOffline test.\n", encoding="utf8")
            with patch("formation_review.GUIDE", path):
                updated = make_profile()
                self.assertEqual(updated["guide_version"], "formation-review-v2")
                self.assertTrue(FormationReview(original).instructions().endswith(original["guide"]))
                self.assertTrue(FormationReview(updated).instructions().endswith(path.read_text()))
        with self.assertRaises(ValueError):
            FormationReview(dict(original, mechanics="modified"))

    def test_window_and_entity_identity(self):
        review = FormationReview(make_profile())
        start = chooser(preview=[])
        gun = dict(id="a", type="cob_cannon", occupied_layer="main", working=True, row=0, col=0, width=2)
        start.update(plants=[gun, dict(gun, id="b", col=4, working=False)],
                     mowers=[dict(row=0, state="available")])
        self.assertIsNone(review.feedback(start))
        playing = dict(start, revision=1, tick=200, phase="playing")
        handoff = dict(playing, revision=2, tick=210, survival_stage=1, phase="stage_transition")
        end = dict(handoff, revision=3, tick=310, phase="seed_selection",
                   plants=[dict(gun, id="c")], mowers=[])
        for before, after, kind in [(start, playing, "select_seeds"), (playing, handoff, "wait"),
                                    (handoff, end, "wait")]:
            self.assertIsNone(review.feedback(end))
            review.confirm(before, dict(type=kind),
                           dict(observation=after, executed_ticks=after["tick"] - before["tick"]))
        delta = review.feedback(end)
        self.assertEqual(delta["working"], {"cob_cannon": [1, 1]})
        self.assertEqual(delta["changed_sites"], [[0, 0, "main", "cob_cannon", "cob_cannon"]])
        self.assertEqual(delta["available_mowers"], [[0], []])
        self.assertEqual(delta["ticks"], 210)
        self.assertIsNone(review.feedback(dict(end, episode_id="other")))
        review.reset()
        review.confirm(handoff, WAIT[0], dict(observation=end, executed_ticks=100))
        self.assertIsNone(review.feedback(end))

    @patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE)
    @patch("pvz_ai.codex_cli.command")
    @patch("pvz_ai.codex_cli.run")
    def test_frozen_profile_and_chooser_only_payload(self, run, *_):
        for experience in (None, EXPERIENCE):
            with self.subTest(experience=experience):
                run.reset_mock()
                self.check_profile(run, experience)

    def check_profile(self, run, experience):
        profile = make_profile()
        agent = CodexAgent(2, stage_planning=True, formation=FormationReview(profile), experience_path=experience)
        self.assertEqual(agent.config["stage_planning"], CONFIG)
        env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"], engine_build="test")
        env.reset.return_value = chooser(preview=[])
        env.get_legal_actions.side_effect = [[], WAIT]
        starting = endless("starting", 0)
        starting.update(plant_catalog=FULL_VERSION, revision=1, tick=200)
        for packet, seed in zip(starting["seed_packets"], FULL_SEEDS):
            packet.update(seed=seed, imitates=None)
        env.step.side_effect = [dict(observation=obs, stop_reason="budget", events=[],
                                     requested_ticks=100, executed_ticks=100)
                                for obs in (starting, dict(starting, revision=2, tick=300))]
        run.side_effect = [(0, events(reply(plan("intent"), True)), b""),
                           (0, events(reply(None)).replace(b'"offline"', b'"second"'), b"")]
        stream = StringIO()
        Runner(env, agent, Budgets(max_decisions=2), stream).run()
        lines = stream.getvalue().splitlines()
        with patch("formation_review.GUIDE", Path("does-not-exist")):
            with TemporaryDirectory() as folder:
                trace = Path(folder) / "offline.jsonl"
                trace.write_text(stream.getvalue())
                report = summarize(trace)
                self.assertEqual(report["result"]["steps"], 2)
                self.assertEqual("action_experience" in report["config"], experience is not None)
                review = overview(trace, [])
                self.assertIsNone(review["loadouts"][0]["previous_stage"])
                self.assertEqual(review["formation_review"], profile)
                meta, payload, _ = prepare_review(review, Path(folder) / "review", 120)
                self.assertEqual(meta["max_requests"], 0)
                self.assertEqual(meta["scope"]["experience_version"] is None, experience is None)
                self.assertEqual(review["action_experience"] is None, experience is None)
                self.assertEqual("没有加载旧行动经验" in payload.decode(), experience is None)
                self.assertEqual("哪些经验适用" in payload.decode(), experience is not None)
            frozen = FormationReview(json.loads(lines[0])["config"]["formation_review"])
        for i, call in zip((1, 4), run.call_args_list):
            data = json.loads(lines[i])["input"]
            payload = call.args[3].decode()
            self.assertEqual(payload, data["instructions"] + "\n\n" + data["prompt"])
            self.assertEqual(frozen.instructions() in payload, i == 1)
            self.assertEqual("previous_stage" in json.loads(data["prompt"]), i == 1)
            self.assertEqual("action_experience" in json.loads(data["prompt"]), experience is not None)
        for change in ("guide", "feedback"):
            row = json.loads(lines[1])
            if change == "guide":
                row["input"]["instructions"] = row["input"]["instructions"][:-1]
            else:
                body = json.loads(row["input"]["prompt"])
                row["input"]["prompt"] = json.dumps(dict(body, previous_stage={"stage": 9}))
            with self.assertRaisesRegex(ValueError, "Formation"):
                list(read_episodes(lines[:1] + [json.dumps(row)] + lines[2:]))

    @skipUnless(HISTORY.is_file(), "Optional local Task031 trajectory")
    def test_archived_prefix(self):
        obs, preview, meta = prepare(HISTORY, EXPERIENCE)
        body = json.loads(preview["prompt"])
        self.assertEqual((meta["flags"], meta["stage"], body["calls_left_including_this"]), (10, 5, 2000))
        self.assertIsNone(body["previous_stage"])
        self.assertEqual(body["selection"], obs["seed_selection"])
        self.assertEqual(len(body["selection"]["candidates"]), 49)
        review = FormationReview(meta["formation_review"])
        with HISTORY.open() as stream:
            next(stream)
            for row in map(json.loads, stream):
                if row["kind"] == "decision":
                    action = row["action"]
                elif row["kind"] == "transition":
                    review.confirm(obs, action, row)
                    obs = row["observation"]
                elif row["kind"] == "model_call":
                    memory = dict(seen_preview=row["seen_preview"],
                                  prior_plan=dict(stage=row["plan_stage"], intent=row["plan_before"]))
                    args = obs, row["legal_actions"], 2001 - row["call"]
                    kw = dict(memory=memory, experience=meta["experience"]["text"])
                    legacy = build_input(*args, **kw)
                    self.assertTrue(legacy == row["input"], row["call"])
                    updated = build_input(*args, **kw, formation=review)
                    self.assertEqual(schema(legacy), schema(updated))
                    if row["call"] == 1:
                        self.assertTrue(updated == preview)
                    elif obs["phase"] == "seed_selection":
                        delta = json.loads(updated["prompt"])["previous_stage"]
                        break
                    else:
                        self.assertTrue(updated == legacy)
            else:
                self.fail("Expected a second chooser")
        self.assertEqual(obs["wave"]["flags_completed"], 12)
        self.assertEqual([delta[k] for k in ("stage", "ticks", "collected", "spent")], [5, 24859, 3875, 3500])
        self.assertEqual(delta["working"]["cob_cannon"], [6, 6])
        self.assertEqual(delta["working"]["pumpkin"], [10, 14])
        self.assertEqual(delta["working"]["spikerock"], [4, 3])

    @skipUnless(HISTORY.is_file(), "Optional local Task031 trajectory")
    @patch("preview_formation.cli.check_runtime", return_value=OFFLINE)
    @patch("preview_formation.cli.command")
    @patch("preview_formation.cli.run")
    def test_preview_one_shot(self, run, *_):
        with TemporaryDirectory() as tmp, patch("preview_formation.cli.PROJECT", Path(tmp).resolve()):
            folder = Path(tmp) / "logs/preview"
            args = prepare(HISTORY, EXPERIENCE)
            response = reply(plan("synthetic"), True)
            run.return_value = (0, events(response), b"")
            archive(folder, *args, send=True)
            result = json.loads((folder / "result.json").read_text())
            self.assertTrue(result["valid"])
            self.assertFalse(result["executed"])
            self.assertEqual((folder / "first_response.json").read_text(), response)
            with self.assertRaises(FileExistsError):
                archive(folder, *args, send=True)
            run.assert_called_once()
