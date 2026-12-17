#!/usr/bin/env python3
"""Isolated accelerated native checks. --check reads a trace without launching a worker."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from pvz_ai import Budgets, Decision, Environment, Runner
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import ENDLESS, select_action
from read_trajectory import check, compact_choices, read_episodes


class EndlessProbe:
    name = "endless_test"
    deck = ["sunflower", "twin_sunflower", "lily_pad", "cattail", "winter_melon",
            "melon_pult", "pumpkin", "cherry_bomb", "repeater", "tall_nut"]
    config = dict(engineering="endless_boundaries", deck=deck, accelerated=True)

    def reset(self, episode_index):
        self.entry = None

    def decide(self, obs, actions):
        if obs["phase"] == "seed_selection":
            return Decision(select_action(self.deck), 1000)
        if obs["phase"] != "playing":
            return Decision({"type": "wait"}, 500)
        if not obs["survival_stage"]:
            if self.entry is None:
                self.entry = obs["tick"]
            age = obs["tick"] - self.entry
            if age == 0:
                return Decision({"type": "wait"}, 1)
            if age == 1:
                return Decision(dict(type="plant", slot=1, row=0, col=1), 1)
            if age == 2:
                uid = obs["board"]["occupancy"][0][1]["main"]
                return Decision(dict(type="shovel", target_id=uid), 1)
            for p in obs["plants"]:
                if p["bungee_state"] != "rising":
                    continue
                if p["type"] == "pumpkin":
                    dig = dict(type="shovel", target_id=p["id"])
                    if dig in actions:
                        return Decision(dig, 1)
                if p["type"] == "twin_sunflower":
                    plant = dict(type="plant", slot=0, row=0, col=0)
                    if plant in actions:
                        return Decision(plant, 1)
            if age < 700:
                return Decision({"type": "wait"}, 5)
        return Decision({"type": "wait"}, 50)


def verify(path):
    with path.open() as lines:
        result, = read_episodes(lines)
    checks, stages, prices = set(), [], []
    with path.open() as lines:
        first = json.loads(next(lines))
        check(first["engine"].get("engineering_fixture") == EndlessProbe.config["engineering"]
              and first["agent"] == EndlessProbe.name, "Expected isolated fixture")
        base_prices = {c["seed"]: c["cost_sun"] for c in first["initial"]["seed_selection"]["candidates"]}
        for r in map(json.loads, lines):
            if r["kind"] == "decision":
                before = r["before"]
                legal = r["legal_actions"]
                fields = json.loads(build_input(before, legal, 1000)["prompt"])
                check(compact_choices(fields, before) == legal, "Wrong compact actions")
                if before["phase"] == "seed_selection":
                    stages.append(before["survival_stage"])
                continue
            if r["kind"] != "transition":
                continue
            obs = r["observation"]
            check(not obs["terminal"]["done"] and obs["wave"]["target_flags"] is None, "False terminal")
            quoted = {c["seed"]: c["cost_sun"] for c in obs["seed_packets"]}
            if obs["phase"] == "seed_selection":
                if obs["survival_stage"] == 5 and obs["wave"]["flags_completed"] == 10:
                    checks.add("past_hard")
            elif not obs["survival_stage"]:
                # Compare actual quotes against the empty-lawn chooser, without pricing in Python.
                if any(p["state"] == "squished" and p["type"] == "winter_melon" for p in obs["plants"]):
                    check(quoted["winter_melon"] > base_prices["winter_melon"], "Squished upgrade not counted")
                    checks.add("residue_price")
                if any(p["bungee_state"] == "rising" and p["type"] == "twin_sunflower" for p in obs["plants"]):
                    check(quoted["twin_sunflower"] == prices[0], "Lift changed quote before death")
                    checks.add("lift_price")
                if "lift_price" in checks and not any(p["type"] == "twin_sunflower" for p in obs["plants"]):
                    check(quoted["twin_sunflower"] == base_prices["twin_sunflower"], "Stale upgrade quote")
                    checks.add("death_price")
            for event in r["events"]:
                if event["type"] == "planted" and event["seed"] == "twin_sunflower":
                    check(before["sun"]["balance"] - obs["sun"]["balance"] == event["cost_sun"], "Debit")
                    checks.add("debit")
                if event["type"] == "shoveled" and event["occupied_layer"] is None:
                    check(event["layer"] == "armor" and event["seed"] == "pumpkin", "Wrong detached target")
                    checks.add("rising_shovel")
            if r["index"] <= 4:
                prices.append(obs["seed_packets"][1]["cost_sun"])
            for z in obs["zombies"]:
                if z["type"] == "redeye_gargantuar" and z["health"]["body"] == 6000:
                    checks.add("red_hp")
                if z["type"] == "redeye_gargantuar" and z["state"] == "gargantuar_throwing":
                    checks.add("throw")
                if z["type"] == "imp" and z["state"] == "imp_getting_thrown":
                    checks.add("imp")
                if z["type"] != "bungee":
                    continue
                if z["state"] in ("bungee_diving", "bungee_diving_screaming", "bungee_at_bottom"):
                    check(z["target_plant_id"] is None, "Premature grab")
                    checks.add(z["state"])
                if z["target_plant_id"]:
                    p = next(p for p in obs["plants"] if p["id"] == z["target_plant_id"])
                    check(not p["working"], "Held plant reported as working")
                    cell = obs["board"]["occupancy"][p["row"]][p["col"]]
                    if p["bungee_state"] == "grabbed" and p["id"] in cell.values():
                        checks.add("grabbed")
                    elif p["bungee_state"] == "rising" and p["id"] not in cell.values():
                        checks.add("lifted")
                        if p["type"] == "twin_sunflower" and cell["main"]:
                            checks.add("reused_cell")
                        if p["type"] == "cattail" and cell["base"] and cell["armor"]:
                            checks.add("native_pad")
    print(result["outcome"], result["reason"], stages, prices, sorted(checks))
    check(result["outcome"] == "interrupted" and result["reason"] == "flag_limit"
          and stages == list(range(10)) and result["model_calls"] == 0, "Missing cap or stage")
    check(prices[0] == prices[1] == prices[3] and prices[2] > prices[1], "Wrong upgrade prices")
    check(checks >= {"debit", "rising_shovel", "red_hp", "throw", "imp", "bungee_diving",
                     "bungee_diving_screaming", "bungee_at_bottom", "grabbed", "lifted", "reused_cell",
                     "native_pad", "past_hard", "residue_price", "lift_price", "death_price"}, "Missing native evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        env = Environment("build-mac/endless-test/pvz-portable", "assets", mode=ENDLESS, loadout="agent")
        env.engineering_fixture = EndlessProbe.config["engineering"]
        check(env.resources not in args.trajectory.resolve().parents, "Keep logs outside assets")
        with args.trajectory.open("x") as out:
            result, = Runner(env, EndlessProbe(), Budgets(2000, 50000, 180, 20), out).run()
            print(asdict(result))
    verify(args.trajectory)
