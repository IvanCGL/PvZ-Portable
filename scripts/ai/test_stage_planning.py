"""Stage planning contract. No real model requests, including the optional native test."""

from io import StringIO
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from pvz_ai import Budgets, Environment, LLMAgent, Runner
from pvz_ai.agents import AgentError
from pvz_ai.codex_cli import CodexCLI, CodexAgent, decode, schema
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import ENDLESS, FULL_SEEDS, FULL_VERSION, check_types
from pvz_ai.stage_plan import FIELDS, StageMemory
from read_trajectory import check_spatial_state, compact_choices, read_episodes
from summarize_survival import summarize
from test_codex_cli import OFFLINE, events
from test_endless import endless


WAIT = [{"type": "wait"}]


def plan(tag):
    return dict(target_lineup="future " + FULL_SEEDS[-2], stage_goal=tag,
                build_order="test order", rethink_if="test condition")


def chooser(stage=0, preview=None):
    obs = endless("seed_selection", stage)
    obs.update(plant_catalog=FULL_VERSION, revision=0, tick=100)
    spec = obs["seed_selection"]
    card = dict(spec["candidates"][0], carried_ticks=0, on_install_ticks=0)
    cards = [dict(card, seed=n) for n in FULL_SEEDS[:-1]]
    cards.append(dict(seed="imitater", targets=cards[:40], available=True))
    spec.update(candidates=cards, imitater=True, previous=spec["previous"] if stage else [],
                enemy_preview=preview)
    return obs


def reply(value, select=False):
    payload = dict(seeds=list(FULL_SEEDS[:10])) if select else dict(choice=0)
    return json.dumps(dict(payload, n_ticks=100, stage_plan=value))


def offline(*answers):
    backend = Mock(config=CodexCLI().config)
    backend.generate.side_effect = [dict(output=a) if isinstance(a, str) else a for a in answers]
    return LLMAgent(backend, max_calls=100, max_retries=0, stage_planning=True)


class StagePlanningTests(unittest.TestCase):
    def test_schema_and_strict_decoding(self):
        for selecting in (True, False):
            obs, actions = (chooser(), []) if selecting else (endless(), WAIT)
            obs["plant_catalog"] = FULL_VERSION
            agent = StageMemory()
            agent.observe(obs)
            for p in obs["seed_packets"]:
                p["imitates"] = None
            req = build_input(obs, actions, 5, memory=agent.context())
            spec = schema(req)
            self.assertIn("stage_plan", spec["required"])
            maximum = dict.fromkeys(FIELDS, "甲" * 300)
            for value in [maximum] + ([] if selecting else [None, "clear"]):
                answer = decode(0, events(reply(value, selecting)), b"", spec)
                decision, got = parse_output(answer["output"], actions, seed_ids=req.get("seed_ids"),
                                             stage_planning=True)
                self.assertEqual(got, value)
                self.assertEqual(decision.action["type"], "select_seeds" if selecting else "wait")
            invalid = [{}, [], False, "replace", dict(maximum, extra=True), dict(maximum, stage_goal=" "),
                       dict(maximum, build_order="slot #3"), dict(maximum, rethink_if="x"*301)]
            for value in invalid + ([None, "clear"] if selecting else []):
                with self.assertRaises(BackendError):
                    decode(0, events(reply(value, selecting)), b"", spec)
                with self.assertRaises(AgentError):
                    parse_output(reply(value, selecting), actions, seed_ids=req.get("seed_ids"), stage_planning=True)
            missing = json.loads(reply(maximum, selecting))
            missing.pop("stage_plan")
            with self.assertRaises(BackendError):
                decode(0, events(json.dumps(missing)), b"", spec)
            plain = build_input(obs, actions, 5)
            self.assertNotIn("stage_plan", schema(plain)["properties"])
            self.assertNotIn("seen_preview", json.loads(plain["prompt"]))
            self.assertEqual(compact_choices(json.loads(req["prompt"]), obs), actions)

    def test_scope_and_transition(self):
        a, b = plan("first"), plan("next")
        agent = offline(reply(a, True), reply(None), reply(None), reply(b, True), reply("clear"))
        first, second = chooser(0, ["normal"]), chooser(1, None)
        for preview in ([], None, ["normal"]):
            check_types(chooser(preview=preview))
            check_spatial_state(chooser(preview=preview))
        agent.decide(first, [])
        mem = agent.stage_memory
        self.assertIsNone(mem.plan)
        self.assertEqual(mem.preview["enemy_preview"], ["normal"])
        first["seed_selection"]["enemy_preview"].clear()
        self.assertEqual(mem.preview["enemy_preview"], ["normal"])
        obs = endless("starting", 0)
        obs.update(plant_catalog=FULL_VERSION, revision=1)
        for packet in obs["seed_packets"]:
            packet["imitates"] = None
        agent.confirm_step(dict(observation=obs, events=[]))
        self.assertEqual(mem.plan, a)
        for phase in ("starting", "playing"):
            obs["phase"] = phase
            agent.decide(obs, WAIT)
            fields = json.loads(agent.drain_calls()[-1]["input"]["prompt"])
            self.assertEqual(fields["state"]["plants"], [])
            self.assertEqual(fields["prior_plan"]["intent"], a)
            self.assertEqual(fields["seen_preview"]["enemy_preview"], ["normal"])
            obs["revision"] += 1
            self.assertFalse(agent.confirm_step(dict(observation=obs, events=[]))["committed"])
        mem.observe(dict(obs, phase="stage_transition", survival_stage=1))
        self.assertIsNone(mem.preview)
        agent.decide(second, [])
        fields = json.loads(agent.drain_calls()[0]["input"]["prompt"])
        self.assertIsNone(fields["seen_preview"]["enemy_preview"])
        self.assertEqual(fields["prior_plan"], dict(stage=0, intent=a))
        obs.update(revision=1, survival_stage=1)
        self.assertEqual(mem.plan, a)
        agent.confirm_step(dict(observation=obs, events=[]))
        self.assertEqual(mem.plan, b)
        agent.decide(obs, WAIT)
        self.assertEqual(mem.plan, b)
        agent.confirm_step(dict(observation=dict(obs, revision=2), events=[]))
        self.assertIsNone(mem.plan)
        mem.observe(chooser(2, []))
        self.assertEqual(mem.preview["enemy_preview"], [])
        mem.propose(obs, 6, a)
        agent.reset(2)
        self.assertEqual(agent.stage_memory.context(), dict(seen_preview=None, prior_plan=None))
        self.assertIsNone(agent.stage_memory.pending)

    def test_reader_checks_real_input_and_commit_order(self):
        # A valid short trace with synthetic replies. Alter each link independently.
        env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"])
        env.reset.return_value = chooser(preview=[])
        env.get_legal_actions.side_effect = [[], WAIT]
        starting = endless("starting", 0)
        starting.update(plant_catalog=FULL_VERSION, revision=1, tick=200)
        for packet, seed in zip(starting["seed_packets"], FULL_SEEDS):
            packet.update(seed=seed, imitates=None)
        env.step.side_effect = [dict(observation=obs, stop_reason="budget", events=[],
                                     requested_ticks=100, executed_ticks=100)
                                for obs in (starting, dict(starting, revision=2, tick=300))]
        stream = StringIO()
        agent = offline(reply(plan("original"), True), reply(None))
        Runner(env, agent, Budgets(max_decisions=2), stream).run()
        lines = stream.getvalue().splitlines()
        result, = read_episodes(lines)
        self.assertEqual(result["steps"], 2)
        self.assertEqual(agent.stage_memory.context()["prior_plan"]["intent"], plan("original"))
        for index, key, value in [(2, "plan_resolution", {}), (3, "plan_resolution", None),
                                  (4, "plan_stage", 1), (4, "plan_before", plan("other")),
                                  (4, "seen_preview", None), (4, "plan_proposed", "clear")]:
            altered = lines.copy()
            altered[index] = json.dumps(dict(json.loads(lines[index]), **{key: value}))
            with self.assertRaises(ValueError):
                list(read_episodes(altered))
        call = json.loads(lines[4])
        prompt = json.loads(call["input"]["prompt"])
        self.assertEqual(prompt["seen_preview"]["enemy_preview"], [])
        for key in ("seen_preview", "prior_plan"):
            call["input"]["prompt"] = json.dumps(dict(prompt, **{key: None}))
            with self.assertRaisesRegex(ValueError, "Stage memory"):
                list(read_episodes(lines[:4] + [json.dumps(call)] + lines[5:]))

    def test_no_growth_or_cancelled_commit(self):
        mem = StageMemory()
        obs = chooser(0, [])
        mem.observe(obs)
        obs["phase"] = "playing"
        for i in range(1000):
            mem.propose(obs, i+1, plan(f"{i:04}"))
            obs["revision"] += 1
            result = mem.confirm(dict(observation=obs, events=[]))
            self.assertTrue(result["committed"])
            if not i:
                size = len(json.dumps(mem.context()))
            self.assertEqual(len(json.dumps(mem.context())), size)
        mem.propose(obs, 1001, "clear")
        result = mem.confirm(dict(observation=dict(obs, revision=1001), events=[dict(type="cob_cancelled")]))
        self.assertFalse(result["committed"])
        self.assertEqual(mem.plan, plan("0999"))
        mem.propose(obs, 1002, "clear")
        with self.assertRaises(ValueError):
            mem.confirm(dict(observation=dict(obs, episode_id="stale", revision=1001), events=[]))
        self.assertEqual(mem.plan, plan("0999"))
        mem.observe(dict(obs, episode_id="another"))
        self.assertIsNone(mem.plan)

    def test_failed_decisions_and_unconfirmed_steps(self):
        good = reply(plan("pending"), True)
        obs = chooser(preview=["normal"])
        for bad in (BackendError("api_timeout"), "{}", reply(None, True),
                    json.dumps(dict(json.loads(good), seeds=["unknown"] * 10))):
            agent = offline(bad)
            with self.assertRaises(AgentError):
                agent.decide(obs, [])
            self.assertEqual(agent.stage_memory.preview["enemy_preview"], ["normal"])
            self.assertIsNone(agent.stage_memory.pending)
            self.assertIsNone(agent.stage_memory.plan)
        for error in (TimeoutError(), ConnectionError()):
            env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
            env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"])
            env.reset.return_value = obs
            env.get_legal_actions.return_value = []
            env.step.side_effect = error
            agent = offline(good)
            stream = StringIO()
            Runner(env, agent, Budgets(), stream).run()
            result, = read_episodes(stream.getvalue().splitlines())
            self.assertEqual(result["steps"], 0)
            self.assertEqual(env.step.call_count, 1)
            self.assertIsNone(agent.stage_memory.pending)
            self.assertIsNone(agent.stage_memory.plan)
            self.assertNotIn("plan_resolution", stream.getvalue())

    @unittest.skipUnless(os.getenv("PVZ_STAGE_TEST_LOG"), "Opt-in local accelerated worker")
    def test_native_handoff(self):
        # The model side is synthetic. Only the game and confirmed transitions are real.
        from smoke_full_plants import lab
        path = Path(os.environ["PVZ_STAGE_TEST_LOG"])
        requests = []

        def generate(inputs, trace):
            fields = json.loads(inputs["prompt"])
            requests.append(fields)
            state = fields["state"]
            selection = "selection" in fields
            update = plan(str(state["survival_stage"])) if selection else None
            if len(requests) in (3, 5):
                update = "clear" if len(requests) == 3 else plan("test replacement")
            trace.session_hash = "offline-" + str(len(requests))
            return decode(0, events(reply(update, selection)), b"", schema(inputs))

        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
             patch.object(CodexCLI, "_generate", side_effect=generate), path.open("x") as log:
            agent = CodexAgent(120, stage_planning=True)
            agent.config["synthetic_responses"] = True
            Runner(lab(), agent, Budgets(120, 10000, 90), log).run()
        report = summarize(path)
        self.assertEqual(report["result"]["reason"], "tick_limit")
        entries = [f for f in requests if "selection" in f]
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[1]["prior_plan"]["intent"], plan("test replacement"))
        self.assertEqual(requests[-1]["prior_plan"]["intent"], plan("1"))
        self.assertEqual(report["memory"]["operations"]["clear"], 1)
        print("Engineering only", len(requests), "synthetic responses", report["memory"]["seen"])
