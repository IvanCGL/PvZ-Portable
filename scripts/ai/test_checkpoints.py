"""Offline publication, identity, memory and failure checks. No CLI or game."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import TestCase
from unittest.mock import Mock, patch

from pvz_ai import Budgets, EpisodeResult, ProtocolError, Runner
from pvz_ai import checkpoints as cp
from pvz_ai.stage_plan import StageMemory
from test_stage_planning import chooser, plan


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

    def test_unconfirmed_or_changed_preview(self):
        self.memory.propose(self.obs, 1, None)
        with self.assertRaisesRegex(ProtocolError, "Unconfirmed"):
            self.publish()
        self.memory.pending = None
        self.obs["seed_selection"]["enemy_preview"] = []
        with self.assertRaisesRegex(ProtocolError, "preview"):
            self.publish()
        self.env.save_checkpoint.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_stage_can_advance_during_handoff_before_selection(self):
        self.memory.plan_stage = 1
        receipt = self.publish()
        self.assertEqual(receipt["memory"]["prior_plan"]["stage"], 1)
        self.memory.plan_stage = 2
        with self.assertRaisesRegex(ProtocolError, "plan stage"):
            self.publish()
        self.assertEqual(len(list(self.root.iterdir())), 1)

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
        self.env.reset.assert_not_called()
        self.env.load_checkpoint.assert_not_called()
        agent.decide.assert_not_called()
        self.env.close.assert_called_once()

    def test_cap_at_loaded_node_never_calls_agent(self):
        agent = Mock()
        env = Mock(config={"fixture": {"mode": cp.ENDLESS}})
        runner = Runner(env, agent, Budgets(evaluation_flag_cap=2))
        result = EpisodeResult("branch", 1)
        runner._play(self.obs, result, self.started+20, 1000)
        self.assertEqual(result.reason, "flag_limit")
        agent.decide.assert_not_called()
        env.step.assert_not_called()
