"""Offline memory, branch identity and public endpoint regression tests."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent_memory import check_memory, install, publish, seal
from decision_journal import index
from pvz_ai.checkpoints import ValidationError, canonical, location, remap
from spatial_history import History, LEGACY, VERSION
from test_decision_journal import detail, synthetic
from test_stage_planning import offline, plan


def plant(kind="sunflower", n=1, **kw):
    return dict(dict(id=f"ep1-plant-{n}", type=kind, row=1, col=2, hp=300,
                     width=2 if kind == "cob_cannon" else 1, occupied_layer="main",
                     working=True, state="idle", bungee_state="none"), **kw)


def state(n, *plants):
    return dict(episode_id="ep1", revision=n, tick=n*100, survival_stage=n//2,
                sun=dict(balance=100), mowers=[], wave=dict(flags_completed=n//2*2), plants=list(plants))


def advance(h, before, after, *events):
    h.confirm(before, dict(observation=after, events=events))


HELD = plant(occupied_layer=None, working=False, bungee_state="rising")


class Departures(unittest.TestCase):
    def test_direct_and_multicell(self):
        h = History()
        advance(h, state(0, plant("cob_cannon")), state(1))
        self.assertEqual(h.departures[0]["cells"], ((1,2),(1,3)))
        self.assertEqual(len(h.lost), 1)

    def test_legacy_and_delays(self):
        for delay in (1, 4):
            for version in (LEGACY, VERSION):
                h = History(version)
                before = state(0, plant())
                for i in range(1, delay+1):
                    after = state(i, HELD)
                    advance(h, before, after)
                    self.assertFalse(h.summary(after)["changes"])
                    before = after
                advance(h, before, state(delay+1, plant(n=2)))
                self.assertEqual(len(h.departures), int(version == VERSION))
                if h.departures:
                    loss, = h.departures
                    self.assertEqual((loss["detached"]["step"], loss["confirmed"]["step"]), (1,delay+1))

    def test_return_and_damage(self):
        h = History()
        frames = [state(0,plant()), state(1,HELD), state(2,plant()),
                  state(3,plant(hp=280)), state(4,plant(hp=255))]
        for a,b in zip(frames,frames[1:]):
            advance(h,a,b)
        self.assertFalse(h.pending or h.lost)
        self.assertEqual(list(h.groups.values()), [[[],2,45]])
        self.assertEqual(h.ticks[1][2],300)

    def test_squish_then_disappear(self):
        h = History()
        after = state(1,plant(occupied_layer=None,state="squished"))
        advance(h,state(0,plant()),after)
        self.assertEqual(h.departures[0]["code"], "压")
        advance(h,after,state(2))
        self.assertEqual(len(h.departures),1)

    def test_exclusions(self):
        for kind in ("imitater","squash","potato_mine","cherry_bomb"):
            h = History()
            advance(h,state(0,plant(kind)),state(1))
            self.assertFalse(h.lost)
        h = History()
        advance(h,state(0,plant()),state(1),dict(type="shoveled",target_id=plant()["id"]))
        advance(h,state(1,plant("kernel_pult"),plant("kernel_pult",2,col=3)),
                state(2,plant("cob_cannon",3)),dict(type="planted",seed="cob_cannon",row=1,col=2))
        self.assertFalse(h.pending or h.lost)

    def test_pending_roundtrip_and_isolation(self):
        h = History()
        advance(h,state(0,plant()),state(1,plant(working=False)))
        advance(h,state(1,plant(working=False)),state(2,HELD))
        snapshot = json.loads(canonical(h.export()))
        with self.assertRaises(ValueError):
            History.restore(snapshot,state(2,plant(n=2)))
        for branch in ("cpA","cpB"):
            before = remap(state(2,HELD),"ep1",branch)
            restored = History.restore(snapshot,before)
            advance(restored,before,remap(state(3),"ep1",branch))
            loss, = restored.departures
            self.assertEqual(loss["id"],branch+"-plant-1")
            self.assertEqual([loss[k]["step"] for k in ("working","last","detached","confirmed")],[0,1,2,3])
        self.assertEqual(snapshot, json.loads(canonical(h.export())))
        self.assertFalse(h.departures)
        agent = offline()
        agent.config["spatial_history"] = VERSION
        agent.history = h
        agent.reset(2)
        self.assertFalse(agent.history.pending or agent.history.steps)


class Sidecars(unittest.TestCase):
    def setUp(self):
        h = History()
        self.obs = state(1,plant())
        advance(h,state(0,plant()),self.obs)
        self.plan = plan("ep1-plant-1")
        rows = list(synthetic([(detail("INIT", watch="gone:ep1-plant-1"), self.plan, None)]))
        rows[-1]["observation"]["plants"] = [plant()]
        log = index(rows,keep_ids=True)
        self.audit = {k: log[k] for k in ("versions","deviations","conditions")}
        b = location(self.obs)
        self.receipt = dict(id="key", manifest=dict(boundary=b, run_id="source", spent=dict(steps=1), history=[]),
                            memory=dict(prior_plan=dict(stage=0,intent=self.plan)))
        self.data = json.loads(canonical(dict(format="agent-memory-v1",checkpoint="key",run="source",boundary=b,
                                              history=h.export(),audit=self.audit,feedback=None,previous={},
                                              committed=True,events=[])))

    def test_branch_and_reviews(self):
        for review in ("RETAIN","DROP","REVISE"):
            rows = list(synthetic([(detail("FOLLOW",review=review),None,None)]))
            rows[0].update(agent_memory=seal(self.data),initial=remap(self.obs,"ep1","cpA"))
            rows[1]["plan_before"] = self.plan
            log = index(rows)
            c, = log["conditions"]
            self.assertEqual(c["rule"],"gone:cpA-plant-1")
            self.assertEqual(c["observed"],2)
            self.assertEqual(c["reviews"],[dict(step=2,decision=review)])
            self.assertEqual(log["versions"][-1]["plan"],self.plan)
            self.assertEqual(log["entries"][0]["local_step"],1)
        self.data["audit"]["conditions"][0].update(state="MET",observed=1)
        self.assertNotIn("trigger",index(rows)["entries"][0])

    def test_mismatch_future_corruption(self):
        for field in ("run","checkpoint","format"):
            with self.assertRaises(ValidationError):
                check_memory(seal(dict(self.data,**{field:"wrong"})),self.receipt,self.obs)
        envelope = seal(self.data)
        bad = deepcopy(envelope)
        bad["data"]["history"]["occupied"][0][0] = 1
        with self.assertRaises(ValidationError):
            check_memory(bad,self.receipt,self.obs)
        for change in ("audit","history"):
            d = deepcopy(self.data)
            if change == "audit":
                d["audit"]["conditions"][0]["observed"] = 2
            else:
                d["history"]["changes"].append(["x",[[1,2]],[[0,2,"离"]],0,0])
            with self.assertRaises(ValidationError):
                check_memory(seal(d),self.receipt,self.obs)

    def test_auto_required_and_explicit_game_only(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.json"
            agent = offline()
            agent.config["spatial_history"] = VERSION
            self.assertEqual(install(agent,self.obs,self.receipt,path,"auto")["memory_status"],"GAME_ONLY")
            with self.assertRaises(ValidationError):
                install(agent,self.obs,self.receipt,path,"required")
            publish(path,seal(self.data))
            with self.assertRaises(FileExistsError):
                publish(path,seal(self.data))
            self.assertEqual(install(agent,self.obs,self.receipt,path,"auto")["memory_status"],"FULL")
            self.assertEqual(agent.history.steps,1)
            path.write_bytes(b"{")
            with self.assertRaises(ValidationError):
                install(agent,self.obs,self.receipt,path,"required")
            self.assertEqual(install(agent,self.obs,self.receipt,path,"game-only")["memory_status"],"GAME_ONLY")
