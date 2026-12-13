#!/usr/bin/env python3
"""Play first-time Adventure 1-1 through the public JSONL interface."""

import argparse
from pathlib import Path
import subprocess
import sys

from pvz_ai import Budgets, CommandError, Environment, ProtocolError, RuleAgent, Runner


def progress(obs, action, step):
    if obs["revision"] == 0:
        print(f'{obs["episode_id"]} tick={obs["tick"]} sun={obs["sun"]["balance"]}', flush=True)
    new = step["observation"]
    if action["type"] != "wait" or obs["wave"] != new["wave"] or obs["phase"] != new["phase"]:
        target = f' col={action["col"]}' if "col" in action else ""
        if "id" in action:
            target = f' id={action["id"]}'
        print(f'tick={new["tick"]} rev={new["revision"]} {action["type"]}{target} '
              f'phase={new["phase"]} sun={new["sun"]["balance"]} pending={new["sun"]["pending"]} '
              f'plants={len(new["plants"])} zombies={len(new["zombies"])} '
              f'wave={new["wave"]["spawned"]}/{new["wave"]["total"]}', flush=True)


def play(env, max_steps):
    runner = Runner(env, RuleAgent(), Budgets(max_decisions=max_steps), on_step=progress)
    result = runner.run_episode(1)
    if result.outcome in ("won", "lost"):
        obs = env.observe()
        print(f'outcome={result.outcome} episode={obs["episode_id"]} tick={obs["tick"]}', flush=True)
        fresh = env.reset()
        print(f'reset={fresh["episode_id"]} tick={fresh["tick"]} sun={fresh["sun"]["balance"]}')
        return 0 if result.outcome == "won" else 1
    print(f"{result.outcome}: {result.reason} {result.detail}", file=sys.stderr)
    return 2 if result.outcome == "interrupted" else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--max-steps", type=int, default=1000)
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    try:
        with Environment(args.executable, args.resources) as env:
            return play(env, args.max_steps)
    except (KeyboardInterrupt, ConnectionError, TimeoutError, subprocess.TimeoutExpired) as error:
        print(f"Interrupted: {error}", file=sys.stderr)
        return 2
    except (CommandError, ProtocolError, OSError, KeyError, TypeError, IndexError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
