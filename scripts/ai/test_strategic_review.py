import json
import unittest

from pilot_record import steps
from resource_experiment import PATH, replay
from strategic_review import (ORDER, NODES, PROMPT, attach, cli, compact, material,
                              prepare, spec, valid, validate)


class Contract(unittest.TestCase):
    def test_order(self):
        self.assertEqual(len(ORDER),12)
        for i in NODES:
            self.assertEqual(sorted((a,s) for n,a,s in ORDER if n==i),
                             [("A",1),("A",2),("B",1),("B",2)])

    def test_cli_decode(self):
        from test_codex_cli import events
        a = attach(dict(instructions="", choice_count=2, min_ticks=100, max_ticks=200), True)
        rule = spec(a)
        strategy = dict.fromkeys(rule["properties"]["strategy"]["required"], "未知")
        strategy.update(goal_status="ACTIVE", plan_update="KEEP", secondary_goals=[])
        raw = dict(choice=0, n_ticks=100, strategy=strategy)
        self.assertEqual(json.loads(cli.decode(0,events(compact(raw)),b"",rule)["output"]),raw)
        strategy["goal_status"] = "FORCED"
        with self.assertRaises(cli.BackendError):
            cli.decode(0,events(compact(raw)),b"",rule)

    def test_structure(self):
        a = dict(instructions="No explanations.",choice_count=2,min_ticks=100,max_ticks=200)
        self.assertIs(attach(a),a)
        self.assertEqual(spec(a),cli.schema(a))
        b = attach(a,True)
        self.assertNotIn("No explanations",b["instructions"])
        rule = spec(b)["properties"]["strategy"]
        v = dict.fromkeys(rule["required"],"未知")
        v.update(goal_status="UNCERTAIN",plan_update="KEEP",secondary_goals=[])
        self.assertTrue(valid(v,rule))
        self.assertFalse(valid(dict(v,primary_goal=""),rule))
        self.assertFalse(valid(dict(v,tradeoff="字"*91),rule))
        self.assertFalse(valid(dict(v,secondary_goals=[dict(goal="a",status="ACTIVE")]),rule))
        self.assertFalse(valid(dict(v,secondary_goals=[dict(goal="a",status="DEFERRED")]*3),rule))
        self.assertFalse(valid(dict(v,unexpected=True),rule))


@unittest.skipUnless(PATH.exists(),"local Task045 history")
class Prefix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = material()

    def test_prefix(self):
        for i in NODES:
            def truncated():
                with PATH.open() as f:
                    for line in f:
                        m = json.loads(line)
                        if m["kind"]=="model_call" and m["index"]==i:
                            yield compact({k:m[k] for k in ("kind","index","legal_actions","input")})
                            raise AssertionError("future")
                        yield line
            points,cases = replay(truncated(),stop=i,nodes=NODES)
            self.assertEqual(prepare(points,cases,i),self.cases[i])
            self.assertEqual(points[-1]["goal"]["objective"]["version"],{376:1,452:2,628:3}[i])

    def test_arms(self):
        for m,d,_ in steps(PATH):
            i = m["index"]
            if i not in NODES:
                continue
            arms,legal,o = self.cases[i]
            a,b = arms["A"],arms["B"]
            self.assertEqual(a["prompt"],m["input"]["prompt"])
            self.assertEqual(a,dict(b,prompt=a["prompt"]))
            self.assertEqual(spec(a),spec(b))
            self.assertTrue(a["instructions"].endswith(PROMPT))
            ctx = json.loads(b["prompt"])
            goal = ctx.pop("objective")
            ctx.pop("resources")
            self.assertEqual(ctx,json.loads(a["prompt"]))
            self.assertEqual(goal["gap"],{376:None,452:900,628:525}[i])
            if i==376:
                self.assertNotIn("900",compact(goal))
            reply = json.loads(m["output"])
            s = dict.fromkeys(spec(a)["properties"]["strategy"]["required"],"未知")
            s.update(goal_status="ACTIVE",plan_update="ADJUST",secondary_goals=[])
            for arm in arms.values():
                raw = compact(dict(reply,strategy=s)).encode()
                self.assertEqual(validate(arm,legal,o,raw),d["action"])
