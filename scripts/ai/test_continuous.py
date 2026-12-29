import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

from continuous_pilot import OUT
from pilot_record import steps
from pvz_ai.codex_cli import schema, CodexCLI
from resource_experiment import PATH
from run_continuous import make_agent
from strategy_memory import StrategyMemory, KEYS, contract, valid


def statement(scope):
    return dict(dict.fromkeys(KEYS,"unknown"),scope=scope,goal_status="UNCERTAIN",secondary_goals=[],
                supporting_evidence="unknown",action_relation="unknown",plan_update="ADJUST")


class Continuous(TestCase):
    def test_scope(self):
        self.assertFalse(valid(statement("TEMPORARY"),contract(True)))
        self.assertTrue(valid(statement("TEMPORARY"),contract(False)))
        self.assertTrue(valid(statement("PERSIST"),contract(True)))

    def test_trigger(self):
        s = StrategyMemory()
        o = dict(phase="playing")
        s.elapsed = 11999
        self.assertIsNone(s.reason(o))
        s.elapsed += 1
        self.assertEqual(s.reason(o),"periodic")
        s.hit = dict(rule="seen:test")
        s.last = 6001
        self.assertIsNone(s.reason(o))
        s.last -= 1
        self.assertEqual(s.reason(o),"watch")
        s.reviews = 3
        self.assertIsNone(s.reason(o))
        self.assertEqual(s.reason(dict(phase="seed_selection")),"selection")

    @skipUnless(PATH.exists() and (OUT/"selection/result.json").exists(),"local public archive")
    def test_confirmed(self):
        from read_trajectory import check_compact_call
        with patch.object(CodexCLI,"preflight",lambda self:self):
            agent = make_agent()
        agent.reset(1)
        reviews = []
        for m,d,t in steps(PATH):
            i = m["index"]
            if i>376:
                break
            before = d["before"]
            def generate(_, inputs):
                reply = json.loads(m["output"])
                ctx = json.loads(inputs["prompt"])
                if inputs.get("strategic_review"):
                    reviews.append(i)
                    self.assertIn("resources",ctx)
                    if i>1:
                        self.assertIn("spatial_history",ctx)
                    reply["strategy"] = statement("TEMPORARY" if len(reviews)==3 else "PERSIST")
                    self.assertTrue(valid(reply["strategy"],schema(inputs)["properties"]["strategy"]))
                else:
                    self.assertNotIn("strategy",schema(inputs)["properties"])
                    self.assertNotIn("resources",ctx)
                if i>1:
                    self.assertEqual(ctx["strategy_memory"],agent.strategy.memory)
                return dict(output=json.dumps(reply))
            old = agent.strategy.version
            with patch.object(CodexCLI,"generate",generate):
                decision = agent.decide(before,m["legal_actions"])
            self.assertEqual(old,agent.strategy.version)
            self.assertEqual(decision.action,d["action"])
            row, = agent.drain_calls()
            check_compact_call(row,before,agent.config,row["plan_before"],row["seen_preview"],
                               row["plan_stage"],agent.formation)
            agent.confirm_step(t)
            if reviews[-1]==i:
                self.assertEqual(agent.strategy.version,old+int(len(reviews)!=3))
        self.assertGreaterEqual(len(reviews),4)
        self.assertEqual(reviews[-1],376)
