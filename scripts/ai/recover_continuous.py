"""Replay only the six confirmed actions from the pinned twelve-flag checkpoint."""
from dataclasses import asdict
import json
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from continuation_archive import PATH, read, read_episodes
from resume_continuous import (ROOT, BINARY, VERIFIED, inspect_binary, check, digest, canonical,
                               companion, make_agent, Environment, ENDLESS, Runner, Budgets, save)
from pvz_ai.codex_cli import CodexAgent, CodexCLI, schema
from pvz_ai.codex_diagnostics import digest as fingerprint
from pvz_ai.checkpoints import remap
from pvz_ai.transport_retry import Attempts, eligible
from pvz_ai.agents import AgentLimit

KEY = "fc68bcea2f359d833137183b3c60fe300a5eb41cc69058658e503e4f7915105b"
SHA = "3b4fdc5828999e2fb1bd852b287622c518d814873546525340dd6a5cfbc5fc4d"
SOURCE = PATH.parent/"checkpoints"/KEY
OUT = ROOT/"task046a-r"
OFFSET = 1691
REPLAY = 6


def prefix():
    check(digest(PATH.read_bytes())==SHA,"Wrong parent")
    with PATH.open() as f:
        result, = read_episodes(f)
    check(result["reason"]=="api_timeout" and result["steps"]==1031 and result["model_calls"]==1032
          and result["run_id"]=="19c69d343213435bb43ec6356da8db85","Wrong endpoint")
    rows = []
    with PATH.open() as f:
        for row in map(json.loads,f):
            if row.get("index",0)>1025:
                rows.append(row)
    last = rows[-1]
    check(len(rows)==19 and last["output"] is None and eligible(last["error"],last["error_details"])
          and fingerprint(last["input"])==last["error_details"]["request"]["input_sha256"]
          and fingerprint(schema(last["input"]))==last["error_details"]["request"]["schema_sha256"],
          "No safe pending request")
    return result,rows


def equivalent(actual, old, episode):
    actual = json.loads(canonical(actual))
    expected = remap(old["input"],old["episode_id"],episode)
    expected["prompt"] = old["input"]["prompt"].replace(old["episode_id"],episode)
    a,b = [json.loads(x["prompt"]) for x in (actual,expected)]
    check(a==b,"Public request drift")
    expected["prompt"]=actual["prompt"]
    check(actual==expected,"Request drift: "+str([k for k in actual if actual[k]!=expected.get(k)]))


class Recovery(CodexAgent):
    def decide(self, obs, legal):
        i = self.calls
        self.attempts = []
        cli = self.backend
        if i>REPLAY and self.transport.used>=self.transport.limit:
            raise AgentLimit("call_limit")
        def send(inputs):
            if i<=REPLAY:
                old = self.rows[3*i]
                equivalent(inputs,old,obs["episode_id"])
                check(legal==remap(old["legal_actions"],old["episode_id"],obs["episode_id"]),"Legal drift")
                if i<REPLAY:
                    return dict(output=old["output"])
                check(self.strategy.version==20 and obs["revision"]==1697 and obs["tick"]==200293
                      and self.history.steps==1697 and len(self.strategy.ledger.rows)==1697,"Incomplete replay")
                with (self.folder/"native.jsonl").open() as stream:
                    events = list(map(json.loads,stream))
                header = events[0]
                check(header["event"]=="begin" and header["restored"] and header["tick"]==198885
                      and header["episode"]==obs["episode_id"] and obs["episode_id"]=="cp"+header["run"],
                      "Observer mismatch")
                save(self.folder/"verified.json",dict(mode="VERIFIED_REPLAY_CONTINUATION",
                     revision=1697, replay_seq=events[-1]["seq"], tick=obs["tick"], state=fingerprint(obs), history=fingerprint(self.history.export()),
                     strategy=self.strategy.export(), legal=fingerprint(legal), request=fingerprint(old["input"])))
                print("VERIFIED_REPLAY_CONTINUATION",flush=True)
                if self.probe:
                    raise AgentLimit("verified")
                inputs = old["input"]
            return self.transport.generate(cli,inputs,OFFSET+i+1,self.attempts,int(i==REPLAY))
        self.backend = SimpleNamespace(generate=send)
        try:
            decision = super().decide(obs,legal)
            if i<REPLAY:
                d = self.rows[3*i+1]
                check(obs==remap(d["before"],d["episode_id"],obs["episode_id"])
                      and decision.action==remap(d["action"],d["episode_id"],obs["episode_id"])
                      and decision.n_ticks==d["requested_ticks"],"Replay action drift")
            return decision
        finally:
            self.backend = cli

    def confirm_step(self,step):
        if self.calls<=REPLAY:
            t = self.rows[3*self.calls-1]
            check(step==remap({k:t[k] for k in step},t["episode_id"],step["observation"]["episode_id"]),
                  "Replay transition drift")
        return super().confirm_step(step)

    def drain_calls(self):
        rows = super().drain_calls()
        for row in rows:
            if row["call"]==REPLAY+1:
                row["wire_input"] = self.rows[-1]["input"]
            row.update(replayed=row["call"]<=REPLAY,transport=self.attempts)
        return rows


def run(folder,probe):
    proof = inspect_binary(BINARY,True)
    check(proof["compatible"] and proof["sha256"]==VERIFIED,"Binary mismatch")
    parent,rows = prefix()
    copy = shutil.copytree(SOURCE,folder/"source"/KEY)
    companion(copy).parent.mkdir()
    shutil.copyfile(companion(SOURCE),companion(copy))
    manifest = read(copy/"manifest.json")
    check(manifest["run_id"]==parent["run_id"] and manifest["boundary"]["revision"]==OFFSET
          and manifest["boundary"]["tick"]==198885,"Wrong checkpoint")
    agent = make_agent(2975,Recovery)
    with PATH.open() as f:
        old = json.loads(next(f))["config"]
    for key,value in old.items():
        if key not in ("max_calls","cli_version","continuous_runtime"):
            check(canonical(value)==canonical(agent.config[key]),"Profile mismatch "+key)
    agent.rows,agent.folder,agent.probe = rows,folder,probe
    agent.config.update(continuous_runtime=True,transport_v1=dict(offset=OFFSET,replay=REPLAY,
        pending_sha256=fingerprint(rows[-1]["input"]),limit=4000-parent["model_calls"],backoff=[3,10]))
    with (folder/"transport.jsonl").open("x") as audit,(folder/"game.jsonl").open("x") as stream:
        agent.transport = Attempts(4000-parent["model_calls"],lambda x:print(json.dumps(x),file=audit,flush=True))
        env = Environment(BINARY,ROOT.parent/"assets",mode=ENDLESS,loadout="agent",catalog="full49")
        budgets = Budgets(4000-parent["decisions"]+REPLAY,600000-parent["ticks"]+1408,
                          14400-parent["elapsed_s"],None)
        runner = Runner(env,agent,budgets,trajectory=stream,checkpoint_dir=folder/"checkpoints",
                        resume_checkpoint=copy,resume_memory_mode="required")
        runner.observer_path = (folder/"native.jsonl").resolve()
        result, = runner.run(1)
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
        OUT.mkdir()
        result = run(OUT,False)
        raise SystemExit({"error":3,"interrupted":2}.get(result.outcome,0))
    else:
        raise SystemExit("Specify probe or live")
