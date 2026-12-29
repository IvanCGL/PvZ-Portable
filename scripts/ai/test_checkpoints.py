"""Offline publication, identity, memory and failure checks. No CLI or game."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import TestCase
from unittest.mock import Mock, patch

from pvz_ai import Budgets, CommandError, Environment, EpisodeResult, ProtocolError, Runner
from pvz_ai import checkpoints as cp
from pvz_ai.stage_plan import StageMemory
from read_trajectory import read_episodes, verify_bundles
from review_loadouts import extract
from summarize_survival import summarize
from test_stage_planning import FULL_SEEDS, WAIT, chooser, endless, offline, plan, reply
from test_survival import step


def traced_agent(*answers):
    agent = offline(*answers)
    agent.config["synthetic_responses"] = True
    drain = agent.drain_calls

    def calls():
        records = drain()
        for row in records:
            row.update(session_hash=f'offline-{row["call"]}', timing={"synthetic": True})
        return records

    agent.drain_calls = calls
    return agent


class CheckpointTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "checkpoints"
        local_logs = patch.object(cp, "LOGS", self.root.parent)
        local_logs.start()
        self.addCleanup(local_logs.stop)
        self.obs = chooser(1)
        self.obs.update(revision=38, tick=4250, plants=[{"id": "ep1-plant-8"}])
        self.memory = StageMemory()
        self.memory.observe(self.obs)
        self.memory.plan, self.memory.plan_stage = plan("ep1-plant-8"), 0
        self.env = Mock(config={}, resources=self.root.parent / "assets")
        self.env.observe.return_value = self.obs
        self.env.get_legal_actions.return_value = []
        self.env.save_checkpoint.return_value = {"boundary.v4": b"native", "handoff.cbor": b"handoff"}
        self.result = EpisodeResult("source", 1, "ep1", steps=38, decisions=38, ticks=4000)
        self.started = monotonic()

    def publish(self, duration=20):
        return cp.save(self.root, self.env, {}, self.obs, self.memory, self.result, 0, None,
                       self.started, self.started + duration)

    def test_unconfirmed_or_stale_never_saves(self):
        self.memory.propose(self.obs, 1, None)
        with self.assertRaisesRegex(ProtocolError, "Unconfirmed"):
            self.publish()
        self.memory.pending = None
        self.result.decisions += 1
        with self.assertRaisesRegex(ProtocolError, "Unconfirmed"):
            self.publish()
        self.result.decisions -= 1
        self.env.observe.return_value = dict(self.obs, tick=4251)
        with self.assertRaisesRegex(ProtocolError, "Stale"):
            self.publish()
        self.env.save_checkpoint.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_stage_can_advance_during_handoff_before_selection(self):
        self.memory.plan_stage = 1
        receipt = self.publish()
        self.assertEqual(receipt["memory"]["prior_plan"]["stage"], 1)
        restored = StageMemory()
        self.load(receipt, restored)
        self.assertEqual((restored.plan_stage, restored.plan), (1, self.memory.plan))

    def load(self, receipt, memory, **kwargs):
        branch = "b" * 32
        obs = cp.remap(self.obs, "ep1", "cp" + branch)
        self.env.load_checkpoint.return_value = self.env.observe.return_value = obs
        return cp.restore(self.root / receipt["id"], self.env, {}, memory, branch, self.started+20, **kwargs)

    def test_bad_plan_degrades_and_chooser_rebuilds(self):
        for intent, stage, reason in ((None, None, "plan_missing"), ({"bad": 1}, 0, "plan_invalid"),
                                      (plan("valid"), True, "plan_stage_invalid"),
                                      (plan("valid"), 2, "plan_stage_invalid")):
            with self.subTest(reason=reason, stage=stage):
                self.memory.plan, self.memory.plan_stage = intent, stage
                self.memory.preview = None
                receipt = self.publish()
                self.assertEqual(receipt["manifest"]["warnings"], [reason, "preview_rebuilt"])
                self.assertEqual(receipt["memory"], self.memory.context())
                self.assertIsNone(self.memory.plan)
                self.assertIsNone(self.memory.preview["enemy_preview"])

    def test_extra_files_ignored_and_required_files_protected(self):
        self.obs["seed_selection"]["enemy_preview"] = []
        receipt = self.publish()
        self.assertEqual(receipt["manifest"]["warnings"], ["preview_rebuilt"])
        self.assertEqual(receipt["memory"]["seen_preview"]["enemy_preview"], [])
        folder = self.root / receipt["id"]
        extra = folder / ".DS_Store"
        extra.write_bytes(b"unrelated")
        trace = self.root / "receipt.jsonl"
        trace.write_text(json.dumps(dict(kind="checkpoint_saved", checkpoint=receipt)))
        verify_bundles(trace, self.root)
        restored = StageMemory()
        self.load(receipt, restored)
        self.assertEqual(restored.plan, self.memory.plan)
        self.assertEqual(set(self.env.load_checkpoint.call_args.args[0]), {"boundary.v4", "handoff.cbor"})
        for name in cp.FILES | {"manifest.json"}:
            file = folder / name
            original = file.read_bytes()
            file.write_bytes(original + b"!")
            with self.assertRaises(ProtocolError):
                cp.read_bundle(folder, {})
            with self.assertRaises(ValueError):
                verify_bundles(trace, self.root)
            file.unlink()
            with self.assertRaises(ProtocolError):
                cp.read_bundle(folder, {})
            extra.write_bytes(original)
            file.symlink_to(extra)
            with self.assertRaises(ProtocolError):
                cp.read_bundle(folder, {})
            with self.assertRaises(ValueError):
                verify_bundles(trace, self.root)
            file.unlink()
            file.write_bytes(original)

    def rewrite_controller(self, receipt, raw):
        # Synthetic, temporary bundles only. Recompute hashes to reach semantic checks.
        folder = self.root / receipt["id"]
        manifest = deepcopy(receipt["manifest"])
        manifest["sha256"]["controller.json"] = cp.digest(raw)
        data = cp.canonical(manifest)
        (folder / "controller.json").write_bytes(raw)
        (folder / "manifest.json").write_bytes(data)
        target = self.root / cp.digest(data)
        folder.rename(target)
        return target

    def test_import_missing_or_malformed_memory_keeps_source(self):
        cases = [({}, ["plan_missing", "preview_rebuilt"]),
                 (dict(memory="not an object"), ["plan_missing", "preview_rebuilt"]),
                 (dict(memory=dict(seen_preview=self.memory.preview, prior_plan=dict(stage=0, intent={}))),
                  ["plan_invalid"])]
        for fields, warnings in cases:
            with self.subTest(fields=fields):
                self.env.observe.return_value = self.obs
                raw = cp.canonical(dict(observation=self.obs, **fields))
                folder = self.rewrite_controller(self.publish(), raw)
                memory, imported = StageMemory(), {}
                obs, receipt = self.load({"id": folder.name}, memory, import_log=imported)
                self.assertEqual("memory" in receipt, "memory" in fields)
                self.assertEqual(receipt.get("memory"), fields.get("memory"))
                self.assertIsNone(memory.plan)
                self.assertEqual(memory.preview["episode_id"], obs["episode_id"])
                self.assertEqual(imported, dict(memory=memory.context(), warnings=warnings))
                self.assertEqual((folder / "controller.json").read_bytes(), raw)

    def test_native_files_and_engineering_marker_remain_required(self):
        folder = self.root / self.publish()["id"]
        with self.assertRaisesRegex(cp.ValidationError, "Incompatible"):
            cp.read_bundle(folder, {"engineering_fixture": "full_plants"})
        self.env.save_checkpoint.return_value["handoff.cbor"] = b""
        with self.assertRaisesRegex(cp.ValidationError, "Incomplete native"):
            self.publish()
        self.assertEqual(list(self.root.iterdir()), [folder])

    def test_unparseable_or_missing_observation_fails_even_with_matching_hash(self):
        for raw in (b"{", b"{}", b'{"observation":null}', b'{"memory":null,"memory":{}}'):
            folder = self.rewrite_controller(self.publish(), raw)
            with self.assertRaises(ProtocolError):
                cp.read_bundle(folder, {})
        self.env.load_checkpoint.assert_not_called()

    def test_no_partial_publication(self):
        with patch.object(cp, "read_bundle", side_effect=OSError("readback failed")):
            with self.assertRaises(OSError):
                self.publish()
        with self.assertRaises(TimeoutError):
            self.publish(0)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_new_prefix_and_commit_only_after_matching_board(self):
        receipt = self.publish()
        folder = self.root / receipt["id"]
        branch = "b" * 32
        obs = cp.remap(self.obs, "ep1", "cp" + branch)
        self.env.observe.return_value = obs
        self.env.load_checkpoint.return_value = changed = deepcopy(obs)
        changed["sun"]["balance"] += 1
        memory = StageMemory()
        with self.assertRaisesRegex(ProtocolError, "Restored state"):
            cp.restore(folder, self.env, {}, memory, branch, self.started+20)
        self.assertIsNone(memory.episode)
        self.env.load_checkpoint.return_value = obs
        actual, restored = cp.restore(folder, self.env, {}, memory, branch, self.started+20)
        self.assertEqual(receipt, restored)
        self.assertEqual(actual["plants"][0]["id"], "cp" + branch + "-plant-8")
        self.assertEqual(memory.plan, self.memory.plan)  # No ID rewriting in free text.
        self.assertEqual(memory.preview["episode_id"], actual["episode_id"])
        self.assertIsNone(memory.pending)
        self.assertEqual(memory.plan_stage, 0)

    def test_failed_load_cannot_reset_or_request_decisions(self):
        self.env.start.return_value = {"state": "ready"}
        agent = Mock(config={"stage_planning": cp.CONFIG})
        agent.stage_memory = StageMemory()
        runner = Runner(self.env, agent, Budgets(), resume_checkpoint=self.root / "missing")
        with patch.object(cp, "compatibility", return_value={}):
            result, = runner.run()
        self.assertEqual((result.outcome, result.model_calls, result.steps), ("error", 0, 0))
        self.assertEqual(result.reason, "checkpoint_validation_error")
        self.env.reset.assert_not_called()
        self.env.load_checkpoint.assert_not_called()
        agent.decide.assert_not_called()
        self.env.close.assert_called_once()

    def configure_worker(self):
        env = self.env
        env.config = Environment("-", "-", mode=cp.ENDLESS, loadout="agent", catalog="full49").config
        env.executable = Path(__file__)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"],
                                      engine_build="test", engine_version="test", checkpoint_format=cp.FORMAT,
                                      capabilities=["save_checkpoint", "load_checkpoint"])
        return cp.compatibility(env, env.start.return_value)

    def test_import_preserves_source_and_checks_first_request(self):
        compat = self.configure_worker()
        self.obs["plants"] = []
        saved = cp.save(self.root, self.env, compat, self.obs, self.memory, self.result, 0, None,
                        self.started, self.started + 20)
        stale = dict(prior_plan={"stage": 2, "intent": plan("wrong stage")},
                     seen_preview=dict(self.memory.preview, enemy_preview=["normal"]))
        raw = cp.canonical(dict(observation=self.obs, memory=stale))
        folder = self.rewrite_controller(saved, raw)
        trace = self.root / "resume.jsonl"

        def load(files, branch, deadline):
            obs = cp.remap(self.obs, "ep1", "cp" + branch)
            self.env.observe.return_value = obs
            self.env.step.return_value = step(self.active("starting", obs["episode_id"], 39, 4350, 1),
                                              100, 100, "budget")
            return obs

        self.env.load_checkpoint.side_effect = load
        with trace.open("x") as log:
            result, = Runner(self.env, traced_agent(reply(plan("new"), True)), Budgets(max_decisions=1),
                             log, resume_checkpoint=folder).run()
        self.assertEqual(result.reason, "decision_limit", result.detail)
        report = summarize(trace)
        verify_bundles(trace, self.root)
        self.assertEqual(report["resumed_from"]["memory"], stale)
        self.assertEqual((folder / "controller.json").read_bytes(), raw)
        self.assertIsNone(report["memory"]["initial_plan"])
        issues = ["plan_stage_invalid", "preview_rebuilt"]
        self.assertEqual(report["checkpoint_import"]["warnings"], issues)
        lines = trace.read_text().splitlines()
        prompt = json.loads(json.loads(lines[1])["input"]["prompt"])
        self.assertIsNone(prompt["prior_plan"])
        self.assertIsNone(prompt["seen_preview"]["enemy_preview"])
        self.assertEqual(prompt["seen_preview"]["episode_id"], result.episode_id)
        portable = extract(trace, "offline")
        self.assertIsNone(portable["stage_memory"]["imported"])
        self.assertEqual(portable["continuation"]["parent"]["warnings"], issues)
        start = json.loads(lines[0])
        start["checkpoint_import"]["warnings"] = []
        with self.assertRaisesRegex(ValueError, "import"):
            list(read_episodes([json.dumps(start), *lines[1:]]))

    @staticmethod
    def active(phase, episode, revision, tick, stage):
        obs = endless(phase, stage)
        obs.update(episode_id=episode, plant_catalog=cp.FULL_VERSION, revision=revision, tick=tick)
        for p, seed in zip(obs["seed_packets"], FULL_SEEDS):
            p.update(seed=seed, imitates=None, cooldown_ticks=0, active=True)
        return obs

    def setup_handoff(self):
        self.configure_worker()
        self.env.reset.return_value = chooser()
        playing = self.active("playing", "ep1", 1, 200, 0)
        one = self.active("playing", "ep1", 2, 300, 0)
        one["wave"].update(flags_completed=1, spawned=11)
        end = self.active("stage_transition", "ep1", 3, 400, 0)
        end["wave"].update(flags_completed=2, spawned=20)
        repick = dict(chooser(1, []), revision=4, tick=500)
        repick["seed_selection"]["previous"] = list(FULL_SEEDS[:10])
        self.env.observe.return_value = repick
        self.env.get_legal_actions.side_effect = [[], WAIT, WAIT, WAIT, []]
        self.env.step.side_effect = [step(o, 100, 100, reason) for o, reason in (
            (playing, "stage_started"), (one, "budget"), (end, "stage_transition"), (repick, "seed_selection"))]
        agent = traced_agent(reply(plan("ok"), True), reply(None), reply(None), reply(None))

        return agent, repick

    def test_memory_autosave_and_branch_replay(self):
        from agent_memory import build, companion
        from decision_journal import generate
        from spatial_history import VERSION
        agent, boundary = self.setup_handoff()
        agent.config["spatial_history"] = VERSION
        path = self.root.parent / "parent.jsonl"
        with path.open("x") as stream:
            result, = Runner(self.env, agent, Budgets(evaluation_flag_cap=2), stream,
                             checkpoint_dir=self.root).run()
        self.assertEqual(result.reason, "flag_limit", result.detail)
        receipt, = summarize(path)["checkpoints"]
        folder = self.root / receipt["id"]
        self.assertTrue(companion(folder).is_file())
        # The loader must not parse a byte of the unfinished next decision.
        with path.open("a") as stream:
            stream.write("invalid future record")
        self.assertEqual(build(path, receipt)["data"]["history"],
                         json.loads(companion(folder).read_bytes())["data"]["history"])

        def load(files, branch, deadline):
            obs = cp.remap(boundary, "ep1", "cp" + branch)
            self.env.observe.return_value = obs
            self.env.step.side_effect = [step(self.active("starting", obs["episode_id"], 5, 600, 1),
                                              100, 100, "budget")]
            return obs

        self.env.load_checkpoint.side_effect = load
        self.env.get_legal_actions.side_effect = [[], []]
        self.env.start.return_value["state"] = "ready"
        child = traced_agent(reply(plan("child"), True))
        child.config["spatial_history"] = VERSION
        trace = self.root.parent / "child.jsonl"
        with trace.open("x") as stream:
            result, = Runner(self.env, child, Budgets(max_decisions=1), stream,
                             resume_checkpoint=folder, resume_memory_mode="required").run()
        self.assertEqual(result.reason, "decision_limit", result.detail)
        self.assertEqual((result.model_calls, result.steps, child.history.steps), (1,1,5))
        self.assertEqual(summarize(trace)["memory"]["initial_plan"]["intent"], plan("ok"))
        log = generate(trace)
        self.assertEqual((log["entries"][0]["step"],log["entries"][0]["after"]), (5,2))
        first, call = map(json.loads, trace.read_text().splitlines()[:2])
        self.assertEqual(first["memory_status"], "FULL")
        self.assertEqual(json.loads(call["input"]["prompt"])["spatial_history"]["step"],4)

    def test_save_degradation_visible_to_readers(self):
        agent, repick = self.setup_handoff()

        def corrupt_cache(before, action, transition):
            if transition["observation"] is repick:
                agent.stage_memory.plan = {"broken": True}
                agent.stage_memory.preview = None

        trace = self.root.parent / "save.jsonl"
        with trace.open("x") as log:
            result, = Runner(self.env, agent, Budgets(evaluation_flag_cap=2), log,
                             on_step=corrupt_cache, checkpoint_dir=self.root).run()
        self.assertEqual(result.reason, "flag_limit", result.detail)
        report = summarize(trace)
        verify_bundles(trace, self.root)
        self.assertIsNone(report["memory"]["final_plan"])
        receipt, = report["checkpoints"]
        self.assertIsNone(receipt["memory"]["prior_plan"])
        self.assertEqual(receipt["memory"]["seen_preview"]["enemy_preview"], [])
        self.assertEqual(extract(trace, "offline")["continuation"]["saves"][0]["warnings"],
                         ["plan_invalid", "preview_rebuilt"])

    def test_native_failures_have_checkpoint_reasons(self):
        self.configure_worker()
        runner = Runner(self.env, traced_agent(), Budgets(), resume_checkpoint=self.root)
        failure = CommandError(dict(code="ENGINE_ERROR", fatal=True, message="native load", details={}))
        with patch.object(cp, "restore", side_effect=failure):
            result, = runner.run()
        self.assertEqual(result.reason, "checkpoint_load_error")
        self.assertIn("ENGINE_ERROR", result.detail)
        self.configure_worker()
        with patch.object(cp, "restore", side_effect=ProtocolError("bad JSONL frame")):
            result, = runner.run()
        self.assertEqual(result.reason, "communication_error")
        self.configure_worker()
        self.env.reset.return_value = chooser()
        self.env.get_legal_actions.return_value = []
        self.env.step.return_value = step(dict(chooser(1), revision=1), 100, 100, "seed_selection")
        runner = Runner(self.env, traced_agent(reply(plan("ok"), True)), Budgets(), checkpoint_dir=self.root)
        with patch.object(cp, "save", side_effect=OSError("write failed")):
            result, = runner.run()
        self.assertEqual(result.reason, "checkpoint_save_error")
        self.assertEqual(result.steps, 1)
        self.assertFalse(self.root.exists())

    def test_cap_at_loaded_node_never_calls_agent(self):
        agent = Mock()
        env = Mock(config={"fixture": {"mode": cp.ENDLESS}})
        runner = Runner(env, agent, Budgets(evaluation_flag_cap=2))
        result = EpisodeResult("branch", 1)
        runner._play(self.obs, result, self.started+20, 1000)
        self.assertEqual(result.reason, "flag_limit")
        agent.decide.assert_not_called()
        env.step.assert_not_called()
