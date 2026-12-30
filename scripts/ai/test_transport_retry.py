import json
import unittest
from unittest.mock import patch
from pvz_ai.codex_cli import CodexCLI, BackendError
from pvz_ai.agents import AgentLimit
from pvz_ai.transport_retry import Attempts, audit
from test_codex_cli import events, OFFLINE


class Retry(unittest.TestCase):
    def simulate(self, outcomes, limit=5, prior=0):
        self.rows = []
        inputs = dict(choice_count=2,min_ticks=100,max_ticks=1000,prompt="frozen",instructions="choose")
        def run(argv,folder,trace,payload):
            kind = outcomes.pop(0)
            trace.process["started"]=True
            trace.location="stream"
            if kind=="timeout":
                trace.process["cleanup_returncode"]=-9
                raise BackendError("api_timeout")
            status = int(kind=="exit")
            raw = events("bad" if kind=="json" else json.dumps(dict(choice=7 if kind=="illegal" else 1,n_ticks=100)))
            if kind=="notice":
                raw = b'{"type":"error","message":"reconnecting"}\n'+raw
            if isinstance(kind,dict):
                raw = json.dumps(dict(kind,type="turn.failed")).encode()
            for line in raw.splitlines():
                trace.event(line)
            trace.exited(status)
            return status,raw,b""
        with patch("pvz_ai.codex_cli.run",run),patch("time.sleep"):
            result = Attempts(limit,lambda x:None).generate(CodexCLI(_runtime=OFFLINE),inputs,1,self.rows,prior)
        cfg = dict(limit=limit,replay=0,offset=0,backoff=[3,10])
        if not prior:
            audit(cfg,dict(call=1,replayed=False,transport=self.rows,input=inputs,usage=result["usage"],error=None),0)
        return result

    def test_success(self):
        for case in ("ok","notice","exit"):
            self.simulate([case])
            self.assertEqual(len(self.rows),1)

    def test_retry(self):
        for n in (1,2):
            self.simulate(["timeout"]*n+["ok"])
            self.assertEqual(len(self.rows),n+1)
            self.assertEqual(len(set((r["input_sha256"],r["schema_sha256"]) for r in self.rows)),1)
        self.simulate([dict(status=429,headers={"Retry-After":"19"}),"ok"])
        self.assertEqual(self.rows[1]["backoff_seconds"],19)
        self.simulate([dict(status=503),"ok"])

    def test_limits(self):
        for prior in (0,1):
            with self.assertRaises(BackendError):
                self.simulate(["timeout"]*3,prior=prior)
            self.assertEqual(len(self.rows),3-prior)
        with self.assertRaises(AgentLimit):
            self.simulate(["timeout","ok"],limit=1)
        self.assertEqual(len(self.rows),1)

    def test_no_resample(self):
        for item in ("illegal","json",dict(status=401),dict(status=403),dict(message="trace 503"),
                     dict(code="context_length_exceeded"),dict(status=429,message="quota exceeded"),dict(code="insufficient_quota",status=429)):
            with self.assertRaises(BackendError):
                self.simulate([item,"ok"])
            self.assertEqual(len(self.rows),1)

    def test_one_confirmation(self):
        from continuous_pilot import OUT
        from pilot_record import steps
        from run_continuous import make_agent
        if not (OUT/"game.jsonl").exists():
            self.skipTest("local pilot only")
        from types import SimpleNamespace
        m,d,t=next(steps(OUT/"game.jsonl"))
        with patch.object(CodexCLI,"preflight",lambda self:self):
            agent=make_agent()
        agent.reset(1)
        rows=[]
        def run(argv,folder,trace,payload):
            self.assertIsNone(agent.strategy.ledger)
            self.assertEqual((agent.strategy.version,agent.history.steps,agent.strategy.rule),(0,0,None))
            trace.process["started"]=True
            trace.location="stream"
            if not rows:
                trace.process["cleanup_returncode"]=-9
                raise BackendError("api_timeout")
            raw=events(m["output"])
            for line in raw.splitlines():
                trace.event(line)
            trace.exited(0)
            return 0,raw,b""
        agent.backend=SimpleNamespace(generate=lambda inputs:Attempts(2,lambda x:None).generate(
            CodexCLI(_runtime=OFFLINE),inputs,1,rows))
        with patch("pvz_ai.codex_cli.run",run),patch("time.sleep"):
            decision=agent.decide(d["before"],d["legal_actions"])
        self.assertEqual(decision.action,d["action"])
        agent.confirm_step(t)
        self.assertEqual((len(rows),agent.calls,agent.strategy.version,agent.history.steps,
                          len(agent.strategy.ledger.rows)),(2,1,1,1,1))

    def test_three_segments(self):
        from recovery_archive import GAME, OUT, PATH, PARENT, read, materials, OFFSET, REPLAY
        if not (OUT/"chain.json").exists():
            self.skipTest("local recovery archive only")
        parent=read(PATH.parent/"ledger.json")
        ledger=read(OUT/"ledger.json")
        first=read(PARENT/"ledger.json")
        self.assertEqual(OFFSET,len(first)+len(parent)-REPLAY)
        for i in range(REPLAY):
            for k in ("tick","version","total","windows","stage","by_source","available","categories"):
                self.assertEqual(ledger[i][k],parent[i-REPLAY][k])
        with GAME.open() as stream:
            executed=sum(json.loads(line)["kind"]=="transition" for line in stream)
        self.assertEqual(len(ledger),executed)
        if read(OUT/"summary.jsonl")["outcome"]!="lost":
            with self.assertRaisesRegex(ValueError,"Not a natural loss"):
                materials("review")
