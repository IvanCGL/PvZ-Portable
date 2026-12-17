#!/usr/bin/env python3
"""One isolated, accelerated fixture. No model. --check only reads an existing trace."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from pvz_ai import Budgets, Decision, Environment, Runner
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import HARD, select_action
from read_trajectory import check, compact_choices, read_episodes


class HardProbe:
    name = "hard_test"
    deck = ["sunflower", "peashooter", "lily_pad", "cattail", "winter_melon",
            "melon_pult", "pumpkin", "cherry_bomb", "repeater", "tall_nut"]
    config = dict(engineering="hard_boundaries", deck=deck, accelerated=True)

    def reset(self, episode_index):
        self.moves = 0

    def decide(self, obs, actions):
        if obs["phase"] == "seed_selection":
            return Decision(select_action(self.deck), 1000)
        if obs["phase"] == "playing":
            self.moves += 1
            if self.moves == 1:
                return Decision(dict(type="shovel", target_id=obs["board"]["occupancy"][4][0]["main"]), 1)
            if self.moves == 2:
                return Decision(dict(type="plant", slot=0, row=4, col=0), 1)
            return Decision(dict(type="wait"), 10)
        return Decision(dict(type="wait"), 500)


def verify(path):
    with path.open() as lines:
        result, = read_episodes(lines)
    previews, phases, flags, features, places = [], {}, set(), set(), []
    dug = None
    diggers = set()
    checks = set()
    origins = {}
    with path.open() as lines:
        start = json.loads(next(lines))
        check(start["engine"]["engineering_fixture"] == "hard_boundaries" and start["agent"] == "hard_test",
              "Expected an engineering trace")
        entry_only = start["budgets"]["max_decisions"] == 4
        for record in map(json.loads, lines):
            if record["kind"] == "transition":
                after = record["observation"]
                for event in record["events"]:
                    if event["type"] == "shoveled":
                        check(event["ladder_removed"] and event["seed"] == "tall_nut", "Missing ladder removal")
                        dug = (event["row"], event["col"])
                if after["phase"] == "won":
                    check(after["wave"]["flags_completed"] == 10, "Premature terminal")
                    checks.add("terminal")
            if record["kind"] != "decision":
                continue
            obs, actions = record["before"], record["legal_actions"]
            request = build_input(obs, actions, 1000)
            fields = json.loads(request["prompt"])
            check(compact_choices(fields, obs) == actions, "Prompt changed actions")
            flags.add(obs["wave"]["flags_completed"])
            if obs["phase"] == "seed_selection":
                preview = fields["selection"]["enemy_preview"]
                check(preview and "ducky_tube" in preview and "flag" not in preview, "Wrong street actors")
                previews.append((obs["wave"]["flags_completed"], preview))
            if obs["phase"] == "playing" and obs["wave"]["spawned"] == 20:
                check(obs["wave"]["flags_completed"] == obs["survival_stage"] * 2 + 1, "Early flag credit")
                checks.add(obs["survival_stage"])
            for z in obs["zombies"]:
                if entry_only and z["type"] in ("digger", "zamboni"):
                    origins.setdefault(z["type"], []).append(z["body_x_px"] - int(z["x_px"]))
                if z["type"] == "digger" and obs["survival_stage"] == 0:
                    diggers.add(z["id"])
                if z["type"] in ("digger", "balloon", "imp", "gargantuar"):
                    phases.setdefault(z["state"], (obs["tick"], z["space"], z["facing"]))
                if z["state"] == "digger_walking" and obs["survival_stage"] == 0:
                    places.append(z["body_col"])
            for feature in obs["board"]["features"]:
                if feature["type"] == "ladder" or feature["first_col"] is not None:
                    features.add(feature["type"])
            if record["action"]["type"] == "plant":
                check(dug == (record["action"]["row"], record["action"]["col"]) == (4, 0),
                      "Expected a confirmed shovel at the same cell")
            if record["index"] == 4:
                cell = [p for p in fields["state"]["plants"] if p[:2] == [4, 0]]
                check(len(cell) == 2 and any(p[2] is None and p[5] == "squished" for p in cell)
                      and any(p[2:4] == ["main", "sunflower"] for p in cell), "Residue confused with new plant")
    print(json.dumps(dict(previews=previews, observed=phases, features=sorted(features), flags=sorted(flags))))
    if entry_only:
        check(result["reason"] == "decision_limit" and result["steps"] == 4 and result["model_calls"] == 0
              and set(origins) == {"digger", "zamboni"}
              and all(len(v) == 3 and len(set(v)) == 1 for v in origins.values()), "Stale body origins")
        print("Entry offsets (px)", origins)
        return
    check(result["model_calls"] == 0 and result["outcome"] == "won"
          and [f for f, _ in previews] == [0, 2, 4, 6, 8] and flags >= set(range(10)), "Incomplete handoff")
    check(checks == {"terminal", 0, 1, 2, 3, 4} and dug == (4, 0), "Missing settlement or shovel")
    check(features == {"ice", "ladder"} and "imp_getting_thrown" in phases
          and phases["balloon_flying"][1] == "air", "Missing special state")
    order = ["digger_tunneling", "digger_rising", "digger_stunned", "digger_walking"]
    check([phases[k][1:] for k in order] == [("underground", "left"), ("off_ground", "right"),
          ("ground", "right"), ("ground", "right")] and len(diggers) == 1 and places[-1] > places[0]
          and [phases[k][0] for k in order] == sorted(phases[k][0] for k in order), "Missing Digger sequence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--entry-only", action="store_true", help="Four steps to verify initial actor geometry")
    parser.add_argument("--executable", default="build-mac/hard-test/pvz-portable")
    parser.add_argument("--resources", default="assets")
    args = parser.parse_args()
    if not args.check:
        env = Environment(args.executable, args.resources, mode=HARD, loadout="agent")
        env.engineering_fixture = HardProbe.config["engineering"]
        check(env.resources not in args.trajectory.resolve().parents, "Use a path outside assets")
        with args.trajectory.open("x", encoding="utf-8") as trace:
            result, = Runner(env, HardProbe(), Budgets(4 if args.entry_only else 2000, 50000, 180), trace).run()
            print(json.dumps(asdict(result)))
    verify(args.trajectory)
