#!/usr/bin/env python3
"""One bounded, non-model worker. Use --layers only with the separate engineering binary."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from pvz_ai import Budgets, CommandError, Decision, Environment, Runner
from pvz_ai.agents import AgentLimit
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import SURVIVAL, select_action, step_args
from pvz_ai.transport import require, same_json
from read_trajectory import compact_choices, read_episodes


DECK = ["sunflower", "peashooter", "lily_pad", "pumpkin", "cattail",
        "wall_nut", "repeater", "cherry_bomb", "melon_pult", "snow_pea"]
# An off-deck wall with a ladder, two three-layer cells in opposite removal
# orders, then a Cattail whose supporting pad must reappear under its shell.
DIG = [(0, 0, "main"), (2, 0, "armor"), (2, 0, "main"),
       (2, 1, "main"), (2, 1, "armor"), (2, 1, "base"),
       (3, 0, "main"), (3, 0, "armor"), (3, 0, "base")]


def shovel(uid):
    return dict(type="shovel", target_id=uid)


class CheckedEnvironment(Environment):
    rejected = 0
    dead = None

    def get_legal_actions(self, *, deadline=None):
        def query():
            return super(CheckedEnvironment, self).get_legal_actions(deadline=deadline)

        obs, actions = self._snapshot, query()

        def frozen():
            require(same_json(obs, self.observe(deadline=deadline)) and same_json(actions, query()),
                    "Snapshot or choices changed without a step")

        def reject(action, code, **changed):
            args = dict(step_args(obs, action, 1), **changed)
            try:
                self._request("step", args, deadline=deadline)
            except CommandError as error:
                require(not error.fatal and error.code == code, f"Expected {code}, got {error}")
                self.rejected += 1
            else:
                raise AssertionError("Invalid shovel accepted")
            frozen()

        frozen()
        if obs["phase"] in ("seed_selection", "starting"):
            reject(shovel("missing"), "WRONG_STATE")
        elif obs["phase"] == "playing":
            require(obs["shovel_available"], "Shovel was never enabled")
            ids = [a["target_id"] for a in actions if a["type"] == "shovel"]
            if self.dead:
                reject(shovel(self.dead), "ILLEGAL_ACTION")
                self.dead = None
            if ids and not getattr(self, "tested", False):
                self.tested = True
                target = shovel(ids[0])
                reject(target, "STALE_STATE", revision=obs["revision"] - 1)
                reject(target, "STALE_STATE", episode_id="ep0")
                reject(shovel(ids[0].replace("ep1-", "ep0-")), "ILLEGAL_ACTION")
                reject(shovel("not-a-plant"), "ILLEGAL_ACTION")
                for bad in (shovel(""), shovel(False), dict(type="shovel"), dict(target, row=0)):
                    reject(bad, "INVALID_ARGUMENT")
            for row in obs["board"]["occupancy"]:
                for cell in row:
                    if cell["base"] and (cell["main"] or cell["armor"]):
                        require(cell["base"] not in ids, "Base selectable through another layer")
                        reject(shovel(cell["base"]), "ILLEGAL_ACTION")
        return actions

    def step(self, action, n_ticks, **kwargs):
        result = super().step(action, n_ticks, **kwargs)
        if action["type"] == "shovel":
            self.dead = action["target_id"]
        return result


class Probe:
    name = "shovel_test"

    def __init__(self, layers):
        self.layers = layers
        self.config = dict(engineering="shovel_layers" if layers else "empty_lawn", deck=DECK)

    def reset(self, episode_index):
        self.dug = 0
        self.planted = 0

    def decide(self, obs, actions):
        if obs["phase"] == "seed_selection":
            return Decision(select_action(DECK), 1)
        if obs["phase"] == "starting":
            return Decision({"type": "wait"}, 1000)
        require(obs["phase"] == "playing", "Unexpected phase")
        if self.planted == (1 if self.layers else 2):
            raise AgentLimit("shovel_verified")
        if self.dug < (len(DIG) if self.layers else self.planted):
            row, col, layer = DIG[self.dug] if self.layers else (1, 1, "main")
            uid = obs["board"]["occupancy"][row][col][layer]
            request = build_input(obs, actions, 100)
            require(same_json(compact_choices(json.loads(request["prompt"]), obs), actions), "Bad choices")
            index = actions.index(shovel(uid))
            return parse_output(json.dumps(dict(choice=index, n_ticks=1)), actions)[0]
        spot = (2, 0) if self.layers else (1, 1)
        target = "peashooter" if self.planted else "sunflower"
        for a in actions:
            if (a["type"] == "plant" and (a["row"], a["col"]) == spot
                    and obs["seed_packets"][a["slot"]]["seed"] == target):
                return Decision(a, 100)
        take = next((a for a in actions if a["type"] == "collect_sun"), None)
        return Decision(take or dict(type="wait"), 100)

    def confirm(self, obs, action, step):
        new = step["observation"]
        if action["type"] == "plant":
            self.planted += 1
            r, c = action["row"], action["col"]
            cell = new["board"]["occupancy"][r][c]
            seed = obs["seed_packets"][action["slot"]]["seed"]
            require(any(p["id"] == cell["main"] and p["type"] == seed for p in new["plants"]),
                    "Plant did not land")
            if self.layers:
                require(cell["base"] and cell["base"] == obs["board"]["occupancy"][r][c]["base"],
                        "Lily Pad changed on replant")
        if action["type"] != "shovel":
            return
        event, = step["events"]
        r, c, layer = event["row"], event["col"], event["layer"]
        require(step["executed_ticks"] == 1 and event["ladder_removed"] == (r == 0),
                "Unexpected ladder or duration")
        if r == 0:
            require(event["seed"] == "tall_nut" and "tall_nut" not in DECK, "Missing off-deck case")
        cell = dict(obs["board"]["occupancy"][r][c])
        cell[layer] = None
        if event["restored_lily_pad_id"]:
            cell["base"] = event["restored_lily_pad_id"]
        require(new["board"]["occupancy"][r][c] == cell, "Wrong layer removed or restored")
        self.dug += 1
        print(json.dumps(event), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable")
    parser.add_argument("resources")
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--layers", action="store_true")
    args = parser.parse_args()
    env = CheckedEnvironment(args.executable, args.resources, mode=SURVIVAL, loadout="agent")
    if args.layers:
        env.engineering_fixture = "shovel_layers"
    require(env.resources not in args.trajectory.resolve().parents, "Choose a path outside assets")
    probe = Probe(args.layers)
    with args.trajectory.open("x", encoding="utf-8") as stream:
        runner = Runner(env, probe, Budgets(1000, 20000, 120), stream, on_step=probe.confirm)
        result, = runner.run()
    print(json.dumps(dict(asdict(result), rejections=env.rejected)))
    require(result.reason == "shovel_verified" and probe.dug == (len(DIG) if args.layers else 1),
            "Incomplete engineering run")
    with args.trajectory.open(encoding="utf-8") as stream:
        report, = read_episodes(stream)
    require(report["model_calls"] == 0 and report["steps"] == result.steps, "Unexpected trajectory")


if __name__ == "__main__":
    main()
