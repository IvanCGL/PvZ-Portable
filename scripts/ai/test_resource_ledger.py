import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from observer_preflight import inspect_binary, MARKERS
from dataclasses import replace

from pilot_record import steps
from resource_experiment import PATH, NODES, reconstruct, replay, decide, schema, summary
from resource_ledger import ResourceLedger, Objective, GoalTracker, quote, flow, eta, producers, category


def plant(name, col, working=True, **kw):
    return dict(id=(name, col), type=name, row=2, col=col, width=1, working=working,
                occupied_layer="base" if name == "lily_pad" else "main", **kw)


def board(*plants):
    return dict(episode_id=1, revision=0, tick=0, phase="playing", plants=plants, seed_packets=[],
                board=dict(terrain=[["water"]*9]*6, features=[]), sun=dict(balance=100, pending=25),
                collectible_sun=[dict(value_sun=50)])


class Accounting(unittest.TestCase):
    def test_unverified_binary(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "binary"
            path.write_bytes(b" ".join(MARKERS))
            self.assertFalse(inspect_binary(path, True)["compatible"])
            self.assertTrue(inspect_binary(path, False)["compatible"])

    def test_production(self):
        o = board(plant("sunflower",0), plant("twin_sunflower",1), plant("sunflower",2,imitated=True),
                  plant("sunflower",3,False), plant("imitater",4,False), plant("twin_sunflower",5,False))
        self.assertEqual(producers(o),dict(normal=2,twin=1,equivalent=4,cells=5))
        r = ResourceLedger(o)
        self.assertEqual((r.snapshot()["available"], r.snapshot()["uncollected"]), (125,50))
        r.confirm(dict(type="wait"), dict(observation=dict(o, revision=1, tick=10,
                  sun=dict(balance=125,pending=0)), executed_ticks=10))
        self.assertEqual(r.snapshot()["total"]["income"],0)
        self.assertEqual(r.adjustment,0)
        self.assertEqual(category("unknown"), "other")

    def test_window(self):
        rows = [(0,500,False,0,0),(500,1000,True,25,0),(1000,4000,True,0,50)]
        w = flow(rows,750,4000,60)
        self.assertEqual((w["income"],w["active"],w["net"]), (0,3250,-50))
        self.assertEqual(eta(100,w), [None,None])
        self.assertEqual(eta(100, flow(rows,1000,4000,30)), [None,None])
        self.assertEqual(eta(100,flow(rows,0,4000,30)),[None,140])
        self.assertEqual(eta(100,flow(rows,500,1000,30)),[None,None])

    def test_goal(self):
        t = GoalTracker()
        g = Objective("pair",1,"test",1,0,(2,0),150,900)
        a = board(plant("kernel_pult",4))
        b = board(plant("lily_pad",0))
        b.update(tick=100,sun=dict(balance=100,pending=0))
        def snap(o):
            return t.snapshot(o, ResourceLedger(o).snapshot())
        self.assertEqual(snap(a)["status"],"undeclared")
        t.set_goal(g,a)
        self.assertEqual(snap(a)["remaining"],750)
        t.confirm(a,b,25,[dict(type="planted",seed="lily_pad",imitates=None,row=2,col=0)])
        self.assertEqual((snap(b)["gap"],snap(b)["related"]), (775,25))
        self.assertEqual(snap(b)["remaining"],725)
        a["tick"] = 200
        t.confirm(b,a,0,[])
        self.assertEqual(snap(a)["remaining"],750)
        self.assertEqual(quote(board(plant("cob_cannon",4)),g)["remaining"],800)
        self.assertEqual(quote(board(plant("lily_pad",0),plant("kernel_pult",0)),g)["remaining"],625)
        self.assertEqual(snap(board(plant("cob_cannon",0)))["status"],"complete")
        t.set_goal(replace(g,version=2,origin=(2,2)),b)
        self.assertEqual(snap(b)["related"],0)
        t.set_goal(replace(g,status="abandoned"),b)
        self.assertEqual(snap(b)["status"],"abandoned")


@unittest.skipUnless(PATH.exists(),"local Task045 archive")
class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points, cls.cases = reconstruct()

    def test_endpoints(self):
        for index, values in [(375,(6025,5925,150,13,0)),(-1,(10500,10100,450,7,4))]:
            r = self.points[index]["resources"]
            self.assertEqual((r["total"]["income"],r["total"]["spent"],r["available"],r["normal"],r["twin"]),values)
        self.assertEqual(r["stage_categories"],dict(economy=900,offense=1650,defense=950,consumables=600,infrastructure=75))
        self.assertEqual(max(p["resources"]["available"] for p in self.points[375:]),475)
        self.assertTrue(all(p["resources"]["cash_adjustment"]==0 for p in self.points))
        self.assertEqual(self.points[376]["resources"]["stage"]["spent"],0)
        self.assertNotIn("gap",self.points[375]["goal"])
        self.assertEqual(self.points[376]["goal"]["gap"],750)
        self.assertEqual(self.points[451]["goal"]["objective"]["version"],2)
        self.assertEqual(self.points[452]["goal"]["objective"]["version"],3)
        self.assertTrue(any(p["hp"]==44 and p["type"]=="melon_pult" for p in self.cases[512][2]["plants"]))

    def test_opportunities(self):
        battle = [p for p in self.points[376:] if p["phase"] == "playing"]
        self.assertEqual(len(battle), 278)
        self.assertEqual(sum(bool(p["goal"]["legal"]) for p in battle), 254)
        self.assertTrue(all(p["goal"]["remaining"] == 750 for p in battle))
        self.assertEqual(self.points[-1]["goal"]["other"], 4175)
        self.assertEqual(self.points[-1]["goal"]["related"], 0)
        self.assertEqual(self.points[-1]["goal"]["minimum"], 425)
        self.assertEqual(self.points[-2]["resources"]["pending"], 25)

    def test_isolation(self):
        for m,d,_ in steps(PATH):
            i = m["index"]
            if i not in NODES:
                continue
            arms,legal,o = self.cases[i]
            self.assertEqual(m["input"],arms["A"])
            a,b = arms["A"],arms["B"]
            self.assertEqual(dict(b,prompt=a["prompt"]),a)
            self.assertEqual(schema(a),schema(b))
            p = self.points[i-1]
            extra = summary(p["resources"],p["goal"])
            self.assertEqual(json.loads(b["prompt"]),dict(json.loads(a["prompt"]),**extra))
            if i==376:
                self.assertNotIn("900",json.dumps(extra))
            for arm in arms.values():
                self.assertEqual(decide(arm,legal,o,m["output"]), d["action"])
            def prefix():
                with PATH.open() as f:
                    for line in f:
                        r=json.loads(line)
                        if r["kind"]=="model_call" and r["index"]==i:
                            yield json.dumps({k:r[k] for k in ("index","kind","input","legal_actions")})
                            raise AssertionError("read beyond decision")
                        yield line
            self.assertEqual(replay(prefix(),stop=i)[1][i],self.cases[i])
