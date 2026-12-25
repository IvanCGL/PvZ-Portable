"""Offline experience checks. Synthetic CLI and environment, plus optional historical inputs."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from pvz_ai import Budgets, Environment, Runner
from pvz_ai.codex_cli import CodexAgent, load_experience, schema
from pvz_ai.llm_prompt import build_input
from read_trajectory import compact_choices, read_episodes
from retrospective import overview, prepare
from summarize_survival import summarize
from test_codex_cli import OFFLINE, events
from test_stage_planning import ENDLESS, FULL_SEEDS, FULL_VERSION, WAIT, chooser, endless, plan, reply

FILE = Path(__file__).parent / "experiences/task026-v1.json"
HISTORY = FILE.parents[3] / "logs/task025/game.jsonl"


class ExperienceTests(TestCase):
    @patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE)
    def test_no_silent_fallback(self, preflight):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "edited.json"
            for content in ('{"text":"one","text":"two"}', '{}', json.dumps(dict(load_experience(FILE), text="changed"))):
                file.write_text(content)
                with self.assertRaises(ValueError):
                    CodexAgent(1, experience_path=file)
        preflight.assert_not_called()

    @patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE)
    @patch("pvz_ai.codex_cli.command")
    @patch("pvz_ai.codex_cli.run")
    def test_frozen_payload_and_history(self, run, *_):
        exp = load_experience(FILE)
        env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"], engine_build="test")
        env.reset.return_value = chooser(preview=["normal"])
        env.get_legal_actions.side_effect = [[], WAIT]
        playing = endless("playing", 0)
        playing.update(plant_catalog=FULL_VERSION, revision=1, tick=200)
        for packet, seed in zip(playing["seed_packets"], FULL_SEEDS):
            packet.update(seed=seed, imitates=None, active=True, cooldown_ticks=0)
        env.step.side_effect = [dict(observation=obs, stop_reason=reason, events=[], requested_ticks=100, executed_ticks=100)
                                for obs, reason in [(playing, "stage_started"), (dict(playing, revision=2, tick=300), "budget")]]
        run.side_effect = [(0, events(reply(plan("intent"), True)), b""),
                           (0, events(reply(None)).replace(b'"offline"', b'"second"'), b"")]
        with TemporaryDirectory() as tmp:
            file, log = Path(tmp) / "selected.json", Path(tmp) / "synthetic.jsonl"
            file.write_bytes(FILE.read_bytes())
            agent = CodexAgent(2, stage_planning=True, experience_path=file)
            file.write_text("{}")  # Neither live calls nor later analysis may read this replacement.
            with log.open("x") as stream:
                result, = Runner(env, agent, Budgets(max_decisions=2), stream).run()
            self.assertEqual(result.steps, 2, result.detail)
            self.assertEqual(summarize(log)["config"]["action_experience"], exp)
            overview_data = overview(log, [[2, 2]])
            self.assertEqual(overview_data["selection_plans"][1]["intent"], plan("intent"))
            self.assertEqual(overview_data["ending"]["reason"], "decision_limit")
            self.assertEqual(overview_data["windows"][0]["steps"][0][:3], [2, 100, ["wait"]])
            self.assertEqual(overview_data["plant_cells"], {2: {}})
            meta, payload, _ = prepare(overview_data, Path(tmp) / "offline", 120)
            self.assertEqual(meta["max_requests"], 0)
            self.assertEqual(json.loads(payload.splitlines()[-1])["action_experience"], exp["text"])
            self.assertNotIn(exp["source_review"], payload.decode())
            lines = log.read_text().splitlines()
            for i, call in zip((1, 4), run.call_args_list):
                record = json.loads(lines[i])["input"]
                payload = call.args[3].decode()
                self.assertEqual(payload, record["instructions"] + "\n\n" + record["prompt"])
                body = json.loads(record["prompt"])
                self.assertEqual(body["action_experience"], exp["text"])
                self.assertNotIn(exp["source_review"], payload)
                self.assertNotIn(exp["method_version"], payload)
            self.assertEqual(body["prior_plan"]["intent"], plan("intent"))
            self.assertEqual(body["seen_preview"]["enemy_preview"], ["normal"])
            for i in (0, 1, 4):
                altered = json.loads(lines[i])
                if i:
                    req = altered["input"]
                    req["prompt"] = json.dumps(dict(json.loads(req["prompt"]), action_experience="changed"))
                else:
                    altered["config"]["action_experience"]["text"] = "changed"
                with self.assertRaisesRegex(ValueError, "experience"):
                    list(read_episodes(lines[:i] + [json.dumps(altered)] + lines[i+1:]))

    @skipUnless(HISTORY.is_file(), "Optional local Task025 trajectory")
    def test_recorded_inputs(self):
        exp = load_experience(FILE)
        self.assertEqual(sha256(exp["text"].encode()).hexdigest(), exp["text_sha256"])
        seen = []
        with HISTORY.open() as stream:
            config = json.loads(next(stream))["config"]
            for row in map(json.loads, stream):
                if row.get("index") not in (1, 2, 607):
                    continue
                if row["kind"] == "model_call":
                    call = row
                elif row["kind"] == "decision":
                    obs, legal = row["before"], row["legal_actions"]
                    args = obs, legal, config["max_calls"] - call["call"] + 1
                    memory = dict(seen_preview=call["seen_preview"],
                                  prior_plan=dict(stage=call["plan_stage"], intent=call["plan_before"]))
                    original = build_input(*args, memory=memory)
                    self.assertEqual(original, call["input"])
                    updated = build_input(*args, memory=memory, experience=exp["text"])
                    self.assertEqual(schema(updated), schema(original))
                    body = json.loads(updated["prompt"])
                    self.assertEqual(body.pop("action_experience"), exp["text"])
                    self.assertEqual(body, json.loads(original["prompt"]))
                    self.assertEqual(compact_choices(body, obs), legal)
                    payloads = [x["instructions"] + "\n\n" + x["prompt"] for x in (original, updated)]
                    self.assertNotIn(exp["source_review"], payloads[1])
                    print(row["index"], obs["phase"], "characters, UTF-8 bytes", [(len(x), len(x.encode())) for x in payloads])
                    seen.append(row["index"])
        self.assertEqual(seen, [1, 2, 607])
