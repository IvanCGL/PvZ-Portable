"""Synthetic contract and tracking tests, separate from archived run assertions."""
import gzip
from io import StringIO
import json
import unittest
from unittest.mock import Mock

import journal_contract as contract
from decision_journal import evidence, generate, incompatible, index, sites
from knowledge.integration import freeze, inject, replay
from knowledge.spatial import planning_input
from pvz_ai import Budgets, Environment, LLMAgent, Runner
from pvz_ai.codex_cli import CodexCLI, decode, schema
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError
from pvz_ai.protocol import ENDLESS, FULL_SEEDS, FULL_VERSION
from test_endless import endless
from read_trajectory import read_episodes
from test_codex_cli import events
from test_stage_planning import chooser, plan, reply
from test_task041 import GAME, HERE

ARCHIVE = HERE / "diagnostics/journal_041.json.gz"


def detail(relation, **options):
    return dict(dict(relation=relation, sites=[], reason=None, tradeoff=None, resume_when=None,
                     review=None, watch=None), **options)


def synthetic(path):
    """Fabricated public endpoints, exercise the reducer separately from transport."""
    state = dict(survival_stage=0, wave=dict(flags_completed=0), tick=0, revision=0,
                 sun=dict(balance=0, pending=0), plants=[], zombies=[], mowers=[], seed_packets=[dict(seed="pea")])
    yield dict(kind="episode_start", initial=state, config={}, run_id="synthetic", episode_id=0)
    previous = None
    for n, (j, update, seed) in enumerate(path, 1):
        cancel = seed == "cancel"
        action = dict(type="fire_cob" if cancel else "wait")
        changes = []
        if seed and not cancel:
            action = dict(type="plant", row=1, col=1, slot=0)
            changes = [dict(type="planted", seed=seed, row=1, col=1, cost_sun=100)]
        yield dict(kind="model_call", call=n, plan_stage=0, plan_before=previous, plan_proposed=update,
                   error=None, output=json.dumps(dict(choice=0, journal=j)), input={}, legal_actions=[action])
        yield dict(kind="decision", action=action)
        state = dict(state, tick=n, revision=n, sun=dict(balance=100*n, pending=0))
        if seed and not cancel:
            state["plants"] = [dict(id=str(n), type=seed, working=True, row=1, col=1, state="idle", hp=100)]
        if update and not cancel:
            previous = None if update == "clear" else update
        resolution = dict(call=n, operation="replace" if update else "keep", stage=0,
                          committed=bool(update and not cancel), cancelled=cancel)
        yield dict(kind="transition", observation=state, plan_resolution=resolution,
                   index=n, events=changes, stop_reason="budget")


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.start = (detail("INIT", sites=[dict(type="sunflower", row=1, col=1)], watch="sun>=300"),
                      plan("first"), None)
        self.detour = (detail("DEVIATE", reason="临时占位", resume_when="冷却结束"), None, "peashooter")

    def test_restore(self):
        log = index(synthetic([self.start, self.detour, (detail("ADAPT"), plan("second"), None),
                               (detail("FOLLOW", review="RETAIN"), None, "sunflower")]))
        d, = log["deviations"]
        self.assertEqual((d["status"],d["end"],d["related"]), ("RESTORED",4,[4]))
        condition, = log["conditions"]
        self.assertEqual((condition["state"],condition["observed"]), ("MET",3))
        self.assertEqual(condition["reviews"], [dict(step=4, decision="RETAIN")])
        self.assertEqual(log["entries"][2]["changed"], ["stage_goal"])

    def test_revise_and_cancel(self):
        new = detail("REPLAN", reason="变更用途", tradeoff="损失原投资",
                     sites=[dict(type="peashooter", row=1, col=1)])
        goal = dict(plan("new"), target_lineup="new")
        path = [self.start, self.detour, (new, goal, "cancel")]
        log = index(synthetic(path))
        self.assertEqual(log["deviations"][0]["status"], "OPEN")
        last = log["entries"][-1]
        self.assertEqual((last["status"], last["before"], last["after"]), ("CANCELLED",1,1))
        self.assertNotIn("actual",last)
        self.assertEqual(index(synthetic(path+[(new,goal,None)]))["deviations"][0]["status"], "REVISED")
        self.assertEqual(index(synthetic(path+[(new,"clear",None)]))["versions"][-1]["plan"], None)
        self.assertEqual(index(synthetic([]))["deviations"], [])

    def test_mismatch_and_ambiguous(self):
        log = index(synthetic([self.start, ("FOLLOW",None,"peashooter")]))
        self.assertTrue(log["entries"][1]["mismatch"])
        unknown = index(synthetic([(None,plan("first"),None),self.detour]))
        self.assertEqual(unknown["conditions"][0]["state"], "UNKNOWN")
        self.assertEqual(unknown["deviations"][0]["status"], "UNKNOWN")
        self.assertFalse(sites(dict(target_lineup="不在水路2、3列建炮")))
        obs = dict(plants=[],zombies=[dict(side="hostile",type="normal",id="z")])
        self.assertIsNone(evidence("gone:p",obs,[]))
        self.assertEqual(evidence("gone:p",obs,["p"]), {"absent":"p"})
        self.assertEqual(evidence("seen:normal",obs,[]), {"enemy":"z"})

    def test_shovel_and_error(self):
        rows = list(synthetic([self.start, ("FOLLOW",None,None)]))
        action = dict(type="shovel", target_id="original")
        rows[-3]["legal_actions"] = [action]
        rows[-2]["action"] = action
        rows[-4]["observation"]["plants"] = [dict(type="sunflower",row=1,col=1,id="original",state="idle")]
        rows[-1]["events"] = [dict(type="shoveled",seed="sunflower",row=1,col=1)]
        entry = index(rows)["entries"][-1]
        self.assertTrue(entry["mismatch"])
        self.assertNotIn("departures",entry)
        rows[-3].update(error="interrupted",output=None)
        failed = index(rows[:-2])["entries"][-1]
        self.assertEqual(failed["status"],"interrupted")
        self.assertNotIn("actual",failed)

    def test_layers(self):
        cannon = ["cob_cannon",2,1]
        for seed in ("kernel_pult","lily_pad"):
            self.assertFalse(incompatible(cannon,[seed,2,2]))
        for seed in ("pumpkin","sunflower"):
            self.assertTrue(incompatible(cannon,[seed,2,2]))
        self.assertFalse(incompatible(["winter_melon",0,1],["melon_pult",0,1]))
        self.assertFalse(incompatible(["pumpkin",2,1],["cattail",2,1]))

    def test_schema_and_failed_submission(self):
        obs = chooser()
        for enabled in (False, True):
            backend = Mock(config=CodexCLI().config)
            answer = json.loads(reply(plan("first"),True))
            if enabled:
                answer["journal"] = detail("INIT")
            backend.generate.return_value = dict(output=json.dumps(answer))
            agent = LLMAgent(backend, max_retries=0, stage_planning=True, decision_journal=enabled)
            env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
            env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"])
            env.reset.return_value = obs
            env.get_legal_actions.return_value = []
            env.step.side_effect = TimeoutError()
            stream = StringIO()
            Runner(env, agent, Budgets(), stream).run()
            lines = stream.getvalue().splitlines()
            result, = read_episodes(lines)
            self.assertEqual(result["steps"],0)
            self.assertEqual(backend.generate.call_count,1)
            entry, = index(map(json.loads, lines))["entries"]
            self.assertEqual(entry["status"],"UNCONFIRMED")
            self.assertNotIn("actual",entry)
            req = backend.generate.call_args.args[0]
            spec = schema(req)
            self.assertEqual("journal" in spec["required"], enabled)
            self.assertEqual("journal" in req["instructions"], enabled)
            decode(0,events(json.dumps(answer)),b"",spec)
            bad = json.dumps(dict(answer,journal=detail("ADAPT", reason="字"*51)))
            with self.assertRaises(BackendError):
                decode(0,events(bad),b"",spec)
        for value in (None,"FOLLOW",detail("UNKNOWN"),detail("REPLAN",tradeoff="腾空")):
            output = json.dumps(dict(choice=0,n_ticks=100,journal=value,stage_plan=None))
            parse_output(output,[dict(type="wait")],stage_planning=True,journal=True)
        self.assertFalse(contract.valid(detail("INIT", sites=[dict(type="pea",row=True,col=0)])))

    def test_confirmed_combined(self):
        env = Mock(config=Environment("-", "-", mode=ENDLESS, loadout="agent", catalog="full49").config)
        env.start.return_value = dict(state="ready", max_step_ticks=1000, step_actions=["fire_cob"])
        env.reset.return_value = chooser(preview=[])
        env.get_legal_actions.side_effect = [[], [dict(type="wait")]]
        starting = endless("starting", 0)
        starting.update(plant_catalog=FULL_VERSION, revision=1, tick=200)
        for packet, seed in zip(starting["seed_packets"], FULL_SEEDS):
            packet.update(seed=seed, imitates=None)
        env.step.side_effect = [dict(observation=obs, stop_reason="budget", events=[],
                                     requested_ticks=100, executed_ticks=100)
                                for obs in (starting, dict(starting, revision=2, tick=300))]
        backend = Mock(config=CodexCLI().config)
        answers = [(reply(plan("initial"), True),detail("INIT", reason="合成样例")), (reply(None),"FOLLOW")]
        backend.generate.side_effect = [dict(output=json.dumps(dict(json.loads(r),journal=j))) for r,j in answers]
        agent = LLMAgent(backend, max_retries=0, stage_planning=True, decision_journal=True)
        agent.config["mechanics"] = freeze(1600,"decision",spatial=True)
        stream = StringIO()
        Runner(env, agent, Budgets(max_decisions=2), stream).run()
        lines = stream.getvalue().splitlines()
        result, = read_episodes(lines)
        self.assertEqual(result["steps"],2)
        first,second = index(map(json.loads,lines))["entries"]
        self.assertEqual(first["after"],second["before"])
        self.assertEqual(second["declared"],dict(relation="FOLLOW"))
        self.assertNotIn("合成样例",json.loads(lines[4])["input"]["prompt"])
        self.assertIn("spawn.rows", first["knowledge"])
        self.assertNotIn("spawn.rows", second["knowledge"])

    def test_space_alone_and_combined(self):
        obs = chooser()
        base = dict(prompt="{\n\"state\":{}\n}",instructions="test")
        old = freeze(1600,"decision")
        profile = freeze(1600,"decision", spatial=True)
        for inp in (base, contract.attach(base)):
            a = inject(inp,old,obs)
            b = inject(inp,profile,obs)
            self.assertTrue(replay(b,profile,obs,[],None))
            self.assertNotIn("spawn.rows",a["mechanics"]["selected"])
            self.assertTrue(set(profile["spatial"]["facts"]) <= set(b["mechanics"]["selected"]))
            self.assertEqual(planning_input(a,profile)["prompt"],b["prompt"])
            tiny = inject(inp,freeze(10,"decision",spatial=True),obs)
            self.assertEqual(tiny["mechanics"]["omitted"]["spawn.rows"],"budget")


class History(unittest.TestCase):
    def test_archived(self):
        log = json.loads(gzip.decompress(ARCHIVE.read_bytes()))
        self.assertTrue(all(e["declared"] is None for e in log["entries"]))
        self.assertFalse(log["deviations"])
        self.assertEqual(log["entries"][232]["conflicts"], [["cob_cannon",2,2]])
        self.assertEqual(log["entries"][715]["actual"]["type"], "shovel")
        self.assertNotIn("departures", log["entries"][715])
        self.assertEqual(log["entries"][660]["departures"][0][:3], ["cob_cannon",2,5])

    @unittest.skipUnless(GAME.is_file(),"Raw local trajectory")
    def test_reproduce(self):
        self.assertEqual(generate(GAME), json.loads(gzip.decompress(ARCHIVE.read_bytes())))
