#!/usr/bin/env python3
"""Repack one archived day-v2 request. No game process, step or replay."""

import argparse
import json
from pathlib import Path
import sys

from pvz_ai import FoundationModels, LLMAgent
from pvz_ai.llm_prompt import build_input
from read_trajectory import check, check_call, compact_choices, equal


def archived_request(path, call):
    state = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["kind"] == "episode_start":
                config, state = row["config"], row["initial"]
                check(config["prompt_version"] == "adventure-day-v2", "Expected a day-v2 source")
            elif row["kind"] == "transition":
                state = row["observation"]
            elif row["kind"] == "model_call" and row["call"] == call:
                check_call(row, state, config)
                old = json.loads(row["input"]["prompt"])
                actions = []
                for index, (label, value) in enumerate(old["legal_actions"].items()):
                    if isinstance(value, list):
                        value = dict(type="plant", slot=value[0], row=value[1], col=value[2])
                    check(label == f'{value["type"]}_{index}', "Unexpected archived label")
                    actions.append(value)
                return state, actions, row, old["calls_left_including_this"]
    raise ValueError("Missing call")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--call", type=int, default=276)
    parser.add_argument("--llm-config", type=Path, default=Path(__file__).with_name("llm.example.json"))
    parser.add_argument("--generate", action="store_true", help="One real compact generation, no retry")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    state, actions, row, remaining = archived_request(args.trajectory, args.call)
    backend = FoundationModels.load(args.llm_config)
    agent = LLMAgent(backend, max_calls=remaining, max_retries=0, planning=args.plan)
    inputs = build_input(state, actions, remaining, agent.plan)
    restored = compact_choices(json.loads(inputs["prompt"]), state)
    check(equal(restored, actions), "Compact action order differs from source")
    report = {"source": row["run_id"], "call": args.call, "choices": len(actions), "config": agent.config,
              "historical_usage": row["usage"], "historical_error": row["error"],
              "legacy_preflight": backend.measure(row["input"]), "compact_preflight": backend.measure(inputs)}
    if args.generate:
        try:
            decision = agent.decide(state, actions)
        finally:
            record, = agent.drain_calls()
            report["model_call"] = record
            print(json.dumps(report, allow_nan=False), flush=True)
        decoded = check_call(record, state, agent.config, agent.plan)
        check(equal(decoded, (actions, decision.action, decision.n_ticks)), "Decoded request mismatch")
    else:
        print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
