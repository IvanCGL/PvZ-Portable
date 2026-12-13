#!/usr/bin/env python3
"""Play first-time Adventure 1-1 through the public JSONL interface."""

import argparse
from itertools import count
from pathlib import Path
import subprocess
import sys
import tempfile

from smoke_handshake import Game, SmokeFailure, ready, require, same_json
from smoke_plant_step import WAIT, step_args
from smoke_reset_observe import FIXTURE, check_initial, success


def choose(obs, actions):
    """Collect visible sun, plant from left to right, otherwise wait."""
    for action in actions:
        if action["type"] == "collect_sun":
            return action, 1
    for action in actions:
        if action["type"] == "plant":
            return action, 1
    require(WAIT in actions, "No legal action at a nonterminal boundary")
    return WAIT, 1000 if obs["phase"] == "finishing" else 80


class Adventure:
    def __init__(self, game):
        self.game = game
        self.ids = count()
        ready(game, 90)

    def call(self, command, args=None):
        timeout = 90 if command in ("reset", "step") else 5
        return success(self.game, command, f"a{next(self.ids)}", timeout, args)

    def reset(self):
        obs = self.call("reset", FIXTURE)["observation"]
        check_initial(obs)
        return obs

    def legal(self, obs):
        reply = self.call("get_legal_actions")
        require(reply["episode_id"] == obs["episode_id"] and type(reply["revision"]) is int
                and reply["revision"] == obs["revision"] and reply["selection"] is None,
                "Legal actions do not match observation")
        return reply["actions"]

    def step(self, obs, action, ticks):
        reply = self.call("step", step_args(obs, action, ticks))
        new = reply["observation"]
        executed = reply["executed_ticks"]
        require(type(reply["requested_ticks"]) is int and reply["requested_ticks"] == ticks
                and type(executed) is int and 0 < executed <= ticks
                and new["tick"] - obs["tick"] == executed and new["revision"] == obs["revision"] + 1
                and new["episode_id"] == obs["episode_id"] and new["adventure_level"] == 1
                and reply["events"] == [], "Invalid step accounting")
        phase = new["phase"]
        if phase in ("won", "lost"):
            stop = "terminal"
        elif phase == "finishing" and obs["phase"] == "playing":
            stop = "finishing"
        else:
            require(phase == obs["phase"] and executed == ticks, "Unexpected phase or short step")
            stop = "budget"
        require(reply["stop_reason"] == stop and new["terminal"] == {
            "done": stop == "terminal", "outcome": phase if stop == "terminal" else None
        }, "Incorrect stop reason or outcome")
        return new

    def close(self):
        require(self.call("close")["closing"] is True, "Close failed")
        self.game.expect_exit(0)


def play(client, max_steps):
    obs = client.reset()
    print(f'{obs["episode_id"]} tick={obs["tick"]} sun={obs["sun"]["balance"]}', flush=True)
    for _ in range(max_steps):
        action, budget = choose(obs, client.legal(obs))
        new = client.step(obs, action, budget)
        if action != WAIT or obs["wave"] != new["wave"] or obs["phase"] != new["phase"]:
            target = f' col={action["col"]}' if "col" in action else ""
            if "id" in action:
                target = f' id={action["id"]}'
            print(f'tick={new["tick"]} rev={new["revision"]} {action["type"]}{target} '
                  f'phase={new["phase"]} sun={new["sun"]["balance"]} pending={new["sun"]["pending"]} '
                  f'plants={len(new["plants"])} zombies={len(new["zombies"])} '
                  f'wave={new["wave"]["spawned"]}/{new["wave"]["total"]}', flush=True)
        obs = new
        if obs["terminal"]["done"]:
            require(same_json(client.call("observe")["observation"], obs), "Final observation changed")
            outcome = obs["terminal"]["outcome"]
            print(f'outcome={outcome} episode={obs["episode_id"]} tick={obs["tick"]}', flush=True)
            fresh = client.reset()
            require(fresh["episode_id"] != obs["episode_id"], "Reset reused old episode")
            print(f'reset={fresh["episode_id"]} tick={fresh["tick"]} sun={fresh["sun"]["balance"]}')
            return 0 if outcome == "won" else 1
    print("Interrupted by step limit without a terminal result", file=sys.stderr)
    return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--max-steps", type=int, default=1000)
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    try:
        with tempfile.TemporaryDirectory(prefix="pvz-ai-play-") as saves:
            with Game(args.executable.resolve(), args.resources.resolve(), Path(saves), 10) as game:
                client = Adventure(game)
                status = play(client, args.max_steps)
                client.close()
                return status
    except (KeyboardInterrupt, ConnectionError, TimeoutError, subprocess.TimeoutExpired) as error:
        print(f"Interrupted: {error}", file=sys.stderr)
        return 2
    except (SmokeFailure, OSError, KeyError, TypeError, IndexError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
