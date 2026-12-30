import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from journal_contract import normalize, valid
from journal_continuation import raw_evidence, JournalAgent
from pvz_ai.codex_cli import decode, schema, CodexCLI, BackendError
from pvz_ai.transport_retry import Attempts
from test_codex_cli import events, OFFLINE
from pilot_record import steps
from resume_continuous import PARENT, build, make_agent
from strategy_memory import StrategyMemory

DETAIL = dict(relation="ADAPT",reason="记录",tradeoff=None,resume_when=None,
              sites=[],watch="sun>=50",review=None)
INPUT = dict(choice_count=2,min_ticks=100,max_ticks=1000,stage_schema_version="stage-plan-v1",journal=True)
CORE = dict(choice=1,n_ticks=100,stage_plan=None)


def decoded(answer, inputs=INPUT, soft=True):
    issues=[]
    result=decode(0,events(json.dumps(answer)),b"",schema(inputs),
                  journal_sink=issues.extend if soft else None)
    return json.loads(result["output"]),issues


class Soft(unittest.TestCase):
    def test_valid(self):
        for j in (None,"FOLLOW",DETAIL):
            answer=dict(CORE,journal=j)
            self.assertEqual(decoded(answer),(answer,[]))
            self.assertEqual(decoded(answer),decoded(answer,soft=False))

    def test_corrupt(self):
        for k,v in (("reason","文"*51),("reason",""),("tradeoff","a\nb"),("resume_when","\u200b"),
                    ("relation","OTHER"),("sites",["?"]),("sites",[dict(type="abc",row=6,col=2)]),
                    ("watch",3),("watch","not a condition"),("review","bad")):
            with self.subTest(k=k,v=v):
                answer,issues=decoded(dict(CORE,journal=dict(DETAIL,**{k:v})))
                self.assertEqual(answer,dict(CORE,journal=None))
                self.assertTrue(issues[0]["path"].startswith("journal."+k))
        for answer in (CORE,dict(CORE,journal=123),dict(CORE,journal={})):
            self.assertTrue(decoded(answer)[1])
            with self.assertRaises(BackendError):
                decoded(answer,soft=False)

    def test_reject(self):
        for j in (DETAIL,123):
            for bad in (dict(choice=2),dict(choice=True),dict(n_ticks=0),dict(stage_plan={}),dict(extra=0)):
                with self.assertRaises(BackendError):
                    decoded(dict(CORE,journal=j,**bad))
        with self.assertRaises(BackendError):
            decode(0,events("{"),b"",schema(INPUT),journal_sink=lambda x:None)
        self.assertNotIn("text",raw_evidence("Authorization: Bearer secret"))

    @unittest.skipUnless((PARENT/"game.jsonl").exists(),"local history")
    def test_selection_and_single_action(self):
        m,d,t=next(steps(PARENT/"game.jsonl"))
        original=json.loads(m["output"])
        answer=dict(original,journal=dict(DETAIL,reason="x"*51))
        for bad in (dict(strategy=None),dict(stage_plan=None),dict(seeds=["illegal"]*10)):
            with self.assertRaises(BackendError):
                decoded(dict(answer,**bad),m["input"])
        with patch.object(CodexCLI,"preflight",lambda self:self):
            agent=make_agent(1200,JournalAgent)
        agent.reset(1)
        agent.transport=Attempts(2,lambda _:None)
        agent.backend=CodexCLI(_runtime=OFFLINE,on_trace=agent._capture)
        payload=events(json.dumps(answer))
        def run(argv,folder,trace,body):
            trace.process["started"]=True
            for line in payload.splitlines():
                trace.event(line)
            trace.exited(0)
            return 0,payload,b""
        with TemporaryDirectory() as temp,patch("pvz_ai.codex_cli.run",side_effect=run) as mock:
            agent.folder=Path(temp)
            (agent.folder/"responses").mkdir()
            with patch.object(agent,"verify_start"):
                agent.probe=False
                decision=agent.decide(d["before"],d["legal_actions"])
            self.assertEqual(decision.action,d["action"])
            self.assertEqual(mock.call_count,1)
            row,=agent.drain_calls()
            self.assertTrue(row["journal_validation"]["degraded"])
            self.assertEqual(json.loads(row["output"]),dict(original,journal=None))
            agent.confirm_step(t)
            self.assertEqual((agent.strategy.version,agent.history.steps,agent.strategy.rule),(1,1,None))

    @unittest.skipUnless((PARENT/"game.jsonl").exists(),"local history")
    def test_sidecar(self):
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"copy.jsonl"
            with (PARENT/"game.jsonl").open() as src,target.open("w") as dst:
                for line in src:
                    row=json.loads(line)
                    if row["kind"]=="model_call" and row["index"]==416:
                        out=json.loads(row["output"])
                        new,issues=decoded(dict(out,journal=42),row["input"])
                        self.assertTrue(issues)
                        row["output"]=json.dumps(new)
                        line=json.dumps(row)+"\n"
                    dst.write(line)
                    if row["kind"]=="transition":
                        obs=row["observation"]
                    if row["kind"]=="checkpoint_saved":
                        receipt=row["checkpoint"]
                        break
            data=build(target,receipt,include_runtime=True)["data"]
            s=StrategyMemory.restore(data,obs)
            self.assertEqual(len(s.ledger.rows),416)
            self.assertEqual(s.version,4)

    def test_watch_format(self):
        for rule in ("seen:example","gone:ep1-plant-7","sun>=125"):
            answer=dict(CORE,journal=dict(DETAIL,watch=rule))
            self.assertEqual(normalize(answer),(answer,[]))
        bad=dict(DETAIL,watch="gone:ep1-plant-12?")
        self.assertTrue(valid(bad))
        self.assertIsNone(normalize(dict(CORE,journal=bad))[0]["journal"])

    def test_local_audit(self):
        from journal_archive import OUT, diagnostics, materials, compact, read
        if not (OUT/"review/result.json").exists():
            self.skipTest("requires frozen local review")
        rows=diagnostics()
        self.assertEqual(len(rows),365)
        self.assertTrue(all(r["confirmed"] and r["core_valid"] and r["attempts"]==1 for r in rows))
        self.assertEqual([r["step"] for r in rows if r["degraded"]],[3082,3416])
        data=materials("review")
        self.assertEqual(compact(data).encode(),(OUT/"review/input.txt").read_bytes().splitlines()[-1])
        ranges=[(g["start"]+s["stepOffset"],g["end"]+s["stepOffset"])
                for s in data["sections"] for g in s["stages"]]
        self.assertEqual([i for a,b in ranges for i in range(a,b+1)],list(range(1,3447)))
        self.assertEqual(read(OUT/"summary.jsonl")["outcome"],"lost")
