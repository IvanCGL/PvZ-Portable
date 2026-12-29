"""One pinned continuation. No fresh-game path and no automatic retries."""
from collections import Counter
from dataclasses import asdict
import json

from agent_memory import build, companion, seal
from continuous_pilot import ROOT, BINARY, OUT as PARENT, check, digest, save
from observer_preflight import inspect_binary, VERIFIED
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.checkpoints import canonical, read_bundle
from pvz_ai.protocol import ENDLESS
from run_continuous import make_agent

OUT = ROOT/"task046a"
RUN = "69209e251d594e768accfa5b9f7adec2"
KEY = "637df8bcd74b48de69889c3d1ecb07be16b03e8d5a6146e5508f0f84128b22cf"
SOURCE = PARENT/"checkpoints"/KEY
HASH = "5e6ea408ab99ab820a917179356cbf2dbab558d58db9facfa624883d03c15e02"
LIMITS = Budgets(4000,600000,14400,None)


def rebuild():
    path = PARENT/"game.jsonl"
    check(digest(path.read_bytes())==HASH,"Unexpected parent")
    manifest = json.loads((SOURCE/"manifest.json").read_text())
    receipt, obs, _ = read_bundle(SOURCE,manifest["compat"])
    check(receipt["id"]==KEY and manifest["run_id"]==RUN
          and manifest["compat"]["binary_sha256"]==VERIFIED, "Wrong chain")
    parent = json.loads(companion(SOURCE).read_text())
    upgraded = build(path, receipt, include_runtime=True)
    data = dict(upgraded["data"],rebuilt=False)
    data.pop("strategy_runtime")
    check(parent==seal(data), "Parent sidecar mismatch")
    return upgraded, receipt, obs


def inspect_input(inputs, obs, agent):
    p = json.loads(inputs["prompt"])
    counts = Counter(x["type"] for x in obs["plants"] if x["working"])
    s = agent.strategy
    check(obs["phase"]=="seed_selection" and obs["wave"]["flags_completed"]==4
          and obs["tick"]==81977 and obs["revision"]==666 and obs["sun"]==dict(balance=100,pending=0)
          and counts["sunflower"]==10 and counts["cob_cannon"]==6 and counts["winter_melon"]==1
          and sum(m["state"]=="available" for m in obs["mowers"])==6,"Wrong four-flag endpoint")
    check(p["initial_strategy_memo"]==(PARENT/"memo.txt").read_text()
          and p["strategy_memory"]==s.memory and s.version==7 and s.memory["newer_plan_step"]==662
          and p["prior_plan"]==agent.stage_memory.context()["prior_plan"]
          and p["prior_plan"]["intent"]==json.loads(companion(SOURCE).read_text())["data"]["audit"]["versions"][-1]["plan"]
          and p["previous_stage"]["stage"]==1 and p["spatial_history"]["step"]==666
          and p["seen_preview"]["enemy_preview"]==obs["seed_selection"]["enemy_preview"]
          and p["resources"]==s.context(obs)["resources"] and len(s.ledger.rows)==666
          and p["resources"]["stage"][1:]==[3650,4200,-550]
          and p["review_context"]["trigger"]=="selection" and "action_experience" not in p
          and p["calls_left_including_this"]==4000 and agent.calls==0, "Incomplete strategic restore")


class Continuation(Runner):
    def _play(self, obs, result, deadline, max_step_ticks):
        check(self._parent["id"]==KEY and not result.checkpoint_warnings,"Unexpected import")
        with self.observer_path.open() as f:
            header = json.loads(next(f))
        check(header["event"]=="begin" and header["restored"] and header["run"]==self.run_id
              and header["tick"]==obs["tick"] and header["episode"]==obs["episode_id"]
              and header["build"]==self._compat["engine_build"],"Observer mismatch")
        agent = self.agent
        agent.stage_memory.observe(obs)
        inputs = agent.prepare_input(obs,self.env.get_legal_actions(deadline=deadline),4000,None)
        inspect_input(inputs,obs,agent)
        save(OUT/"first-input.json",canonical(inputs))
        print("Verified",self.run_id,obs["tick"],digest(canonical(inputs)),flush=True)
        super()._play(obs,result,deadline,max_step_ticks)


def main():
    proof = inspect_binary(BINARY,True)
    check(proof["compatible"] and proof["sha256"]==VERIFIED and OUT.resolve()==ROOT.resolve()/"task046a",
          "Wrong binary or output directory")
    upgraded,_,_ = rebuild()
    agent = make_agent(4000)
    with (PARENT/"game.jsonl").open() as stream:
        config = json.loads(next(stream))["config"]
    for k in ("formation_review","mechanics","continuous_strategy","journal","spatial_history",
              "stage_planning","melon_range","model","reasoning_effort","prompt_version"):
        check(canonical(config[k])==canonical(agent.config[k]),"Different profile: "+k)
    agent.config["continuous_runtime"] = True
    OUT.mkdir()
    save(OUT/"preflight.json",proof)
    save(OUT/"import.json",canonical(upgraded))
    env = Environment(BINARY, ROOT.parent/"assets",mode=ENDLESS,loadout="agent",catalog="full49")
    with (OUT/"game.jsonl").open("x") as stream:
        runner = Continuation(env,agent,LIMITS,trajectory=stream,checkpoint_dir=OUT/"checkpoints",
                              resume_checkpoint=SOURCE,resume_agent_memory=OUT/"import.json",
                              resume_memory_mode="required")
        runner.observer_path = (OUT/"native.jsonl").resolve()
        result, = runner.run(1)
        save(OUT/"summary.jsonl",(json.dumps(asdict(result))+"\n").encode())
        print(result.outcome,result.reason,result.steps,result.detail,flush=True)
        return 2 if result.outcome=="interrupted" else 3 if result.outcome=="error" else 0


if __name__=="__main__":
    raise SystemExit(main())
