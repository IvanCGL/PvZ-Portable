"""Explicit one-episode experiment. No restore, fallback binary, or retries."""
from dataclasses import asdict
import json

from continuous_pilot import OUT, ROOT, BINARY, check, profile, save
from formation_review import FormationReview
from observer_preflight import inspect_binary
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.codex_cli import CodexAgent
from pvz_ai.protocol import ENDLESS
from strategy_memory import VERSION


def make_agent(max_calls=1200, agent_type=CodexAgent):
    agent = agent_type(max_calls, stage_planning=True, mechanics=1600, mechanics_version="decision",
                       formation=FormationReview(profile()), decision_journal=True,
                       spatial_knowledge=True, spatial_history=True, melon_range=True)
    agent.config["continuous_strategy"] = VERSION
    return agent


def main():
    proof = inspect_binary(BINARY,True)
    check(proof["compatible"] and OUT.resolve()==ROOT.resolve()/"task046", "Preflight mismatch")
    check(not any((OUT/name).exists() for name in
                  ("game.jsonl","native.jsonl","checkpoints","summary.jsonl")), "Run already exists")
    agent = make_agent()
    env = Environment(BINARY, ROOT.parent/"assets", mode=ENDLESS,loadout="agent",catalog="full49")
    check(env.executable==BINARY.resolve() and env.resources not in OUT.resolve().parents,"Isolation")
    save(OUT/"preflight.json",proof)
    save(OUT/"memo.txt",agent.formation.profile["initial_strategy_memo"].encode())
    with (OUT/"game.jsonl").open("x") as stream:
        runner = Runner(env,agent,Budgets(1200,140000,5400,4),trajectory=stream,
                        checkpoint_dir=OUT/"checkpoints")
        runner.observer_path = (OUT/"native.jsonl").resolve()
        result, = runner.run(1)
        save(OUT/"summary.jsonl",(json.dumps(asdict(result))+"\n").encode())
        print(result.outcome,result.reason,result.steps,flush=True)
        return 2 if result.outcome=="interrupted" else 3 if result.outcome=="error" else 0


if __name__=="__main__":
    raise SystemExit(main())
