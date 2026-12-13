#!/usr/bin/env python3
"""Check budget boundaries, resets, recording and a lost reply with real SDL workers."""

import argparse
from dataclasses import asdict
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from pvz_ai import Budgets, CommandError, Decision, Environment, RandomAgent, RuleAgent, Runner, evaluate
from pvz_ai.transport import require, same_json
from read_trajectory import read_episodes
from smoke_reset_observe import check_initial


class CountingAgent:
    name = "counter"
    config = {}

    def __init__(self):
        self.resets = []

    def reset(self, episode_index):
        self.resets.append(episode_index)
        self.count = 0

    def decide(self, observation, legal_actions):
        require(observation["revision"] == self.count, "Agent memory leaked")
        if self.count == 0:
            check_initial(observation)
        self.count += 1
        # A strategy modifying its local inputs cannot tamper with the saved trajectory.
        observation.clear()
        return Decision(legal_actions.pop(0), 100)


class SlowAgent(CountingAgent):
    def decide(self, observation, legal_actions):
        time.sleep(10)
        return super().decide(observation, legal_actions)


def budgets_and_reset(env):
    policy = CountingAgent()
    trace = StringIO()
    runner = Runner(env, policy, Budgets(max_ticks=107), trajectory=trace)
    results, summary = evaluate(runner, 2)
    require(policy.resets == [1, 2] and results[0].episode_id != results[1].episode_id,
            "Expected two clean resets on one worker")
    require(all(r.ticks == 107 and r.decisions == r.steps == 2 and r.reason == "tick_limit"
                for r in results), "Final request not clipped to seven ticks")
    require(summary["interrupted"] == 2 and summary["win_rate_denominator"] == 0
            and summary["win_rate"] is None and not env.running, "Invalid interrupted summary or close")
    trace.seek(0)
    require(list(read_episodes(trace)) == [asdict(r) for r in results], "Trajectory mismatch")

    with env:
        obs = env.reset()
        actions = env.get_legal_actions()
        policy = RandomAgent(42)
        for index in (1, 2, 1):
            policy.reset(index)
            fresh = RandomAgent(42)
            fresh.reset(index)
            require([policy.decide(obs, actions) for _ in range(12)] ==
                    [fresh.decide(obs, actions) for _ in range(12)], "Random policy leaked RNG state")
        try:
            env.step(actions[0], True)
        except ValueError:
            pass
        else:
            raise AssertionError("Boolean tick budget accepted")
        try:
            env.step({"type": "collect_sun", "id": "missing"}, 1)
        except CommandError as error:
            require(not error.fatal and error.code == "ILLEGAL_ACTION", "Wrong rejection")
        else:
            raise AssertionError("Unknown sun accepted")
        require(same_json(env.observe(), obs), "Rejection changed state")
        result = Runner(env, RuleAgent(), Budgets(max_decisions=1)).run_episode(1)
        require(result.reason == "decision_limit" and result.steps == result.ticks == 1, "Decision budget")
        result = Runner(env, SlowAgent(), Budgets(max_seconds=1)).run_episode(1)
        require(result.reason == "wall_limit" and result.steps == 0 and result.elapsed_s < 5
                and env.running and env.observe()["revision"] == 0, "Wall budget failed to bound agent")
    print("PASS per-episode memory and RNG reset, tick clipping, decision/wall limits, rejections, traces")


def lost_reply(env):
    # Discard a real successful step response, then close stdin. The client only sees EOF.
    env.start()
    game = env._game
    saves = Path(env._session.name)
    receive = game.receive
    executed = []

    def lose_step(request_id, timeout):
        response = receive(request_id, timeout)
        if "executed_ticks" in response.get("result", {}):
            executed.append(response["result"]["observation"]["revision"])
            game.process.stdin.close()
            return receive(request_id, timeout)
        return response

    game.receive = lose_step
    trace = StringIO()
    results, summary = evaluate(Runner(env, RuleAgent(), trajectory=trace), 2)
    require(executed == [1] and len(results) == summary["error"] == 1 and summary["lost"] == 0
            and results[0].reason == "communication_error" and results[0].decisions == 1
            and results[0].steps == results[0].ticks == 0, "Lost response counted, misreported or retried")
    require(not env.running and game.process.poll() is not None and not saves.exists(), "Worker leaked")
    trace.seek(0)
    require(list(read_episodes(trace)) == [asdict(results[0])], "Missing unconfirmed decision")
    print("PASS discarded real step reply, EOF classified as error, no retry, no worker/session leak")


def startup_failure(executable):
    with TemporaryDirectory() as root:
        env = Environment(executable, Path(root) / "missing-assets")
        results, summary = evaluate(Runner(env, RuleAgent()), 2)
        require(len(results) == summary["error"] == 1 and results[0].reason == "STARTUP_FAILED"
                and results[0].episode_id is None and not env.running and env._session is None,
                "Failed handshake was retried or counted as a game")
    print("PASS fatal engine startup error, no phantom game outcome or retry")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    args = parser.parse_args()
    env = Environment(args.executable, args.resources)
    budgets_and_reset(env)
    lost_reply(env)
    startup_failure(args.executable)


if __name__ == "__main__":
    main()
