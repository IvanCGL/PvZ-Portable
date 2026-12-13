#!/usr/bin/env python3
"""Evaluate an agent in an isolated first-time Adventure 1-1 worker."""

import argparse
from contextlib import nullcontext
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys

from pvz_ai import Budgets, CommandError, Environment, ProtocolError, RandomAgent, RuleAgent, Runner, evaluate


def report(result):
    print(json.dumps({"kind": "episode", **asdict(result)}, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--agent", choices=("rule", "random"), default="rule")
    parser.add_argument("--episodes", type=int, default=1)
    parser.add_argument("--seed", type=int, help="Random policy base seed only (engine RNG unchanged)")
    parser.add_argument("--max-decisions", type=int, default=Budgets.max_decisions)
    parser.add_argument("--max-ticks", type=int, default=Budgets.max_ticks, help="Per episode, excluding intro")
    parser.add_argument("--max-seconds", type=float, default=Budgets.max_seconds, help="Per episode, including reset")
    parser.add_argument("--trajectory", type=Path, help="Create a new JSONL file (default off)")
    args = parser.parse_args()
    if args.agent == "rule" and args.seed is not None:
        parser.error("--seed applies only to the random policy")
    if args.episodes <= 0:
        parser.error("--episodes must be positive")
    try:
        limits = Budgets(args.max_decisions, args.max_ticks, args.max_seconds)
    except ValueError as error:
        parser.error(str(error))

    agent = RuleAgent() if args.agent == "rule" else RandomAgent(args.seed)
    env = Environment(args.executable, args.resources)
    try:
        stream = nullcontext()
        if args.trajectory:
            if env.resources in args.trajectory.resolve().parents:
                parser.error("Choose a trajectory path outside the resource directory")
            args.trajectory.parent.mkdir(parents=True, exist_ok=True)
            stream = args.trajectory.open("x", encoding="utf-8")
        with stream as output:
            runner = Runner(env, agent, limits, trajectory=output)
            _, summary = evaluate(runner, args.episodes, on_result=report)
        print(json.dumps({"kind": "summary", **summary}, allow_nan=False))
        if summary["error"]:
            return 3
        return 2 if summary["interrupted"] else 0
    except KeyboardInterrupt:
        return 2
    except (OSError, CommandError, ProtocolError, subprocess.TimeoutExpired) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
