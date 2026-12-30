"""Task 046A-R2. Only the sealed 22-flag chooser, no replay or fallback."""
from collections import Counter
from dataclasses import asdict, replace
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from recover_continuous import (BINARY, VERIFIED, inspect_binary, check, digest, canonical,
                                companion, make_agent, Environment, ENDLESS, Runner, Budgets,
                                save, CodexAgent, CodexCLI, fingerprint, Attempts, AgentLimit,
                                equivalent, read, ROOT)
from recovery_archive import GAME as PREVIOUS, PATH, chain

KEY = "2847c81eca3d3106d0bddbcb7bcae3fd4093aea266a91564c340d8d7d357cc23"
SOURCE = PREVIOUS.parent/"checkpoints"/KEY
SHA = "d5702b3508713e9ccce9345599a8b2791f26c462609030c651001cdace94e12b"
OFFSET = 3081
OUT = ROOT/"task046a-r2"
GAME = OUT/"game.jsonl"


def previous():
    check(digest(PREVIOUS.read_bytes())==SHA,"Unexpected trajectory")
    start, result = chain()
    with PREVIOUS.open() as f:
        for row in map(json.loads,f):
            if row["kind"]=="model_call":
                last = row
    check(result["steps"]==1390 and result["reason"]=="invalid_journal"
          and last["error"]=="invalid_journal" and last["output"] is None
          and last["transport"][-1]["received_response"],"Unexpected stopping point")
    return start,result,last


def raw_evidence(text):
    # Only the assistant message, never process streams or authentication data.
    if not isinstance(text,str):
        return dict(withheld=True)
    raw = text.encode("utf8","surrogatepass")
    record = dict(sha256=digest(raw))
    if re.search(r"(?i)bearer\s+|sk-[a-z0-9_-]{12,}|(?:access_token|authorization|api[_-]?key|password)\W*[:=]|eyJ[\w-]+\.eyJ",text):
        return dict(record,withheld=True)
    return dict(record,text=text)


class JournalAgent(CodexAgent):
    offset = OFFSET

    def decide(self,obs,legal):
        if self.transport.used>=self.transport.limit:
            raise AgentLimit("call_limit")
        number = self.calls+1
        self.attempts = []
        self.diag = dict(step=self.offset+number,tick=obs["tick"],flags=obs["wave"]["flags_completed"],
                         issues=[],messages=[])
        cli = self.backend
        def capture(text):
            record = raw_evidence(text)
            name = f"{self.offset+number}-{len(self.diag['messages'])}.json"
            save(self.folder/"responses"/name,record)
            self.diag["messages"].append(dict(file=name,sha256=record.get("sha256")))
        def send(inputs):
            self.diag["request"] = fingerprint(inputs)
            if number==1:
                self.verify_start(inputs,obs,legal)
                if self.probe:
                    raise AgentLimit("verified")
            backend = replace(cli,journal_sink=self.diag["issues"].extend,capture_message=capture)
            return self.transport.generate(backend,inputs,self.offset+number,self.attempts)

        self.backend = SimpleNamespace(generate=send)
        try:
            return super().decide(obs,legal)
        finally:
            self.backend = cli

    def verify_start(self,inputs,obs,legal):
        from pvz_ai.checkpoints import remap
        equivalent(inputs,self.old,obs["episode_id"])
        check(legal==remap(self.old["legal_actions"],self.old["episode_id"],obs["episode_id"]),"Legal drift")
        with (self.folder/"native.jsonl").open() as stream:
            h=json.loads(next(stream))
        check(h["event"]=="begin" and h["restored"] and h["tick"]==352527
              and h["episode"]==obs["episode_id"]=="cp"+h["run"],"Observer mismatch")
        s=self.strategy
        counts=Counter(p["type"] for p in obs["plants"] if p["working"])
        check(obs["revision"]==OFFSET and obs["tick"]==352527 and obs["phase"]=="seed_selection"
              and obs["wave"]["flags_completed"]==22 and obs["sun"]["balance"]==25
              and sum(m["state"]=="available" for m in obs["mowers"])==6
              and [counts[k] for k in ("cob_cannon","winter_melon","sunflower","twin_sunflower")]==[3,4,5,1]
              and s.version==35 and s.memory["newer_plan_step"]==OFFSET
              and self.history.steps==len(s.ledger.rows)==OFFSET,"Wrong boundary")
        save(self.folder/"verified.json",dict(mode="AUTHORIZED_NEW_3082",old=fingerprint(self.old["input"]),
             new=fingerprint(inputs),state=fingerprint(obs),history=fingerprint(self.history.export()),
             strategy=s.export(),checkpoint=KEY,header=h))
        print("Verified 3081, v35",flush=True)

    def drain_calls(self):
        rows=super().drain_calls()
        for row in rows:
            ok=row["error"] is None
            self.diag.update(core_valid=ok,degraded=ok and bool(self.diag["issues"]),
                             normalized=fingerprint(row["output"]) if row["output"] else None)
            row.update(replayed=False,transport=self.attempts,journal_validation=self.diag)
        return rows


def run(folder,probe):
    check(inspect_binary(BINARY,True)["sha256"]==VERIFIED,"Wrong build")
    start,parent,last=previous()
    a=read(PATH.parent/"summary.jsonl")
    r=read(PREVIOUS.parent/"chain.json")
    limit=4000-a["model_calls"]-r["physical"]
    budgets=Budgets(4000-a["decisions"]-r["new_actions"],600000-a["ticks"]-r["new_ticks"],
                    14400-a["elapsed_s"]-parent["elapsed_s"],None)
    copy=shutil.copytree(SOURCE,folder/"source"/KEY)
    companion(copy).parent.mkdir()
    shutil.copyfile(companion(SOURCE),companion(copy))
    check(read(copy/"manifest.json")["run_id"]==parent["run_id"],"Parent mismatch")
    agent=make_agent(budgets.max_decisions,JournalAgent)
    for k,v in start["config"].items():
        if k not in ("max_calls","cli_version","continuous_runtime","transport_v1"):
            check(canonical(v)==canonical(agent.config[k]),"Config mismatch "+k)
    agent.old,agent.folder,agent.probe=last,folder,probe
    agent.config.update(continuous_runtime=True,journal_soft_v1=True,
                        transport_v1=dict(offset=OFFSET,replay=0,limit=limit,backoff=[3,10]))
    (folder/"responses").mkdir(mode=0o700)
    with (folder/"transport.jsonl").open("x") as audit,(folder/"game.jsonl").open("x") as stream:
        agent.transport=Attempts(limit,lambda x:print(json.dumps(x),file=audit,flush=True))
        env=Environment(BINARY,ROOT.parent/"assets",mode=ENDLESS,loadout="agent",catalog="full49")
        runner=Runner(env,agent,budgets,trajectory=stream,checkpoint_dir=folder/"checkpoints",
                      resume_checkpoint=copy,resume_memory_mode="required")
        runner.observer_path=(folder/"native.jsonl").resolve()
        result,=runner.run(1)
        save(folder/"summary.jsonl",asdict(result))
        print(result.outcome,result.reason,result.steps,result.detail,flush=True)
        if probe:
            check(result.reason=="verified" and not agent.transport.used,"Probe failed")
        return result


if __name__=="__main__":
    if sys.argv[1:]==["probe"]:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp,patch.object(CodexCLI,"preflight",lambda self:self), \
                patch.object(CodexCLI,"generate",side_effect=AssertionError):
            run(Path(tmp),True)
    elif sys.argv[1:]==["live"]:
        OUT.mkdir(mode=0o700)
        result=run(OUT,False)
        raise SystemExit({"error":3,"interrupted":2}.get(result.outcome,0))
    else:
        raise SystemExit("Specify probe or live")
