"""No inference. Check the exact public inputs before submitting the frozen batch."""
import gzip
import json
import unittest

import candidate_batch as d


class Batch(unittest.TestCase):
    def test_order_and_shape(self):
        order = d.schedule()
        self.assertEqual(len(set(order)),18)
        for i in d.BOUNDARIES:
            for arm in "ABC":
                self.assertEqual(sorted(order.index(f"{i}{arm}{s}")%3 for s in range(1,4)),[0,1,2])
        fields = d.schema()["properties"]["options"]["items"]
        target = fields["properties"]["targets"]["items"]
        for intent in d.INTENTS:
            d.cf.validate(dict(type="sunflower",row=0,col=1,use="test",intent=intent),target)
        for row in (6,True,-1):
            with self.assertRaises(ValueError):
                d.cf.validate(dict(type="sunflower",row=row,col=1,use="test",intent="KEEP"),target)

    @unittest.skipUnless(d.cf.TRACE.exists(),"needs raw Task041 inputs")
    def test_boundary(self):
        nodes = d.build()
        baseline = dict(d.cf.records())
        for i,n in nodes.items():
            self.assertEqual(n["snapshot"],baseline[i])
            p = d.requests(n)
            self.assertEqual(p["A"],d.cf.base(baseline[i],d.TASK))
            self.assertTrue(p["C"].startswith(p["B"]))
            self.assertEqual(json.loads(p["C"][len(p["B"])+len(("\n"+d.NOTE+"\n").encode()):]),n["history"])
            for arm,raw in p.items():
                snapshot = json.loads(raw.split(b"\n\n")[0])
                self.assertEqual(snapshot["public"]["state"],baseline[i]["public"]["state"])
                self.assertEqual(snapshot["public"]["prior_plan"],baseline[i]["public"]["prior_plan"])
                self.assertEqual("spawn.rows" in snapshot["public"]["mechanics"]["facts"],arm!="A")
                self.assertEqual(d.NOTE.encode() in raw,arm=="C")
                for text in ("Task042","Task 042","Task041","Level 3",'"options":'):
                    self.assertNotIn(text.encode(),raw)
            for _,_,losses,_,_ in n["history"]["changes"]:
                self.assertTrue(all(x[1]<=i for x in losses))
        self.assertFalse(nodes[232]["history"]["changes"])
        self.assertIn("previous_stage",nodes[1210]["snapshot"]["public"])
        self.assertEqual([len(x[2]) for x in nodes[1210]["history"]["changes"] if x[0]=="cob_cannon"],[3,2])
        run, = json.loads(gzip.decompress(d.cf.REPLAY.read_bytes()))["runs"]
        run["frames"][233] = {}
        self.assertEqual(d.history(run,232),nodes[232]["history"])

    def test_costs(self):
        from candidate_review import analyze
        run, = json.loads(gzip.decompress(d.cf.REPLAY.read_bytes()))["runs"]
        targets = [dict(type=t,intent=a,row=r,col=c) for t,a,r,c in [
            ("cob_cannon","KEEP",1,4),("cob_cannon","REBUILD_IF_LOST",1,4),
            ("cob_cannon","BUILD_LATER",2,5),("cob_cannon","BUILD_LATER",2,8),
            ("pumpkin","BUILD_LATER",2,6),("umbrella_leaf","REMOVE",2,4),
            ("cob_cannon","DEFER",3,5),("winter_melon","REPLACE",2,4)]]
        prior = [c for c in run["stage_memory"]["changes"] if c["frame"]==1210][0]
        node = dict(snapshot=dict(public=dict(prior_plan=dict(intent=prior["intent"]))),
                    history=d.history(run,1210))
        answer = dict(options=[dict(targets=targets)])
        data = dict(nodes={"1210":node},calls={"1210A1":dict(ok=True,raw=json.dumps(answer))})
        analyze(data,run)
        o = data["calls"]["1210A1"]["output"]["options"][0]
        q = o["quotes"]
        self.assertEqual([x["build"] for x in q[:4]],[0,None,925,None])
        self.assertEqual(q[2]["past"][0][-1],3)
        self.assertIn([3,5],o["check_pairs"])
        self.assertEqual(q[5]["remove"],100)
        self.assertIsNone(q[6]["build"])
        self.assertEqual(q[7]["removed"],["umbrella_leaf"])

    def test_published(self):
        from candidate_review import ARCHIVE, NOTES, verify, analyze, summarize, render, read
        if not ARCHIVE.exists():
            self.skipTest("not yet archived")
        data = json.loads(gzip.decompress(ARCHIVE.read_bytes()))
        analyze(data,verify(data))
        notes = read(NOTES)
        groups = summarize(data,notes)
        self.assertEqual(len(groups),6)
        page = render(data,notes,groups)
        self.assertNotIn("fetch(",page)
        self.assertNotIn("session_hash",page)
        data["calls"]["232A1"]["input_bytes"] += 1
        with self.assertRaises(ValueError):
            verify(data)
