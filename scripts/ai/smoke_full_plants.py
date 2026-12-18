#!/usr/bin/env python3
"""Native engineering checks only. The --check path reads an existing trace offline."""

import argparse
import json
from pathlib import Path

from pvz_ai import Budgets, Decision, Environment, Runner
from pvz_ai.environment import CommandError
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import (COPY_TARGETS, ENDLESS, FULL_SEEDS, HARD, SURVIVAL, CANDIDATES,
                             card_name, select_action, selectable_names)
from read_trajectory import check, check_spatial_state, compact_choices, read_episodes


def lab(mode=ENDLESS, catalog="full49"):
    env = Environment("build-mac/full-test/pvz-portable", "assets", mode=mode, loadout="agent", catalog=catalog)
    env.engineering_fixture = "full_plants"
    return env


def plant(slot, row, col):
    return dict(type="plant", slot=slot, row=row, col=col)


def refused(env, action, ticks=1):
    old, legal = env.observe(), env.get_legal_actions()
    try:
        env.step(action, ticks)
    except CommandError as exc:
        check(not exc.fatal and exc.code in ("ILLEGAL_ACTION", "WRONG_STATE"), str(exc))
    else:
        raise ValueError("Accepted illegal request")
    check(old == env.observe() and legal == env.get_legal_actions(), "Rejection changed state")


def checked(obs, actions):
    check_spatial_state(obs)
    data = build_input(obs, actions, 300)
    check(compact_choices(json.loads(data["prompt"]), obs) == actions, "Lost choices")


def enter(env, names):
    obs = env.step(select_action(names), 1)["observation"]
    while obs["phase"] == "starting":
        checked(obs, env.get_legal_actions())
        obs = env.step(dict(type="wait"), 1000)["observation"]
    check(obs["phase"] == "playing" and [card_name(p) for p in obs["seed_packets"]] == names, "Entry failed")
    return env.step(dict(type="wait"), 1)["observation"]


def sweep():
    # Exercise every packet through the native chooser. Use the test binary's
    # existing bases for upgrades, a sleeping Fume for coffee and open water.
    planted = set()
    with lab() as env:
        for i in range(0, 49, 10):
            initial = env.reset()
            spec = initial["seed_selection"]
            check(len(selectable_names(spec)) == 48 + len(COPY_TARGETS), "Pool choices")
            checked(initial, [])
            names = list(FULL_SEEDS[i:i+10])
            if i == 40:
                names = ["kernel_pult", *names[:-1], "imitater:sunflower"]
                for target in ("imitater", "imitater:gloom_shroom", "imitater:imitater", "imitater:bogus"):
                    refused(env, select_action(names[:-1] + [target]))
                refused(env, select_action(names[:-2] + ["imitater:sunflower", "imitater:garlic"]))
                refused(env, select_action(names[:-1] + ["kernel_pult"]))
                refused(env, dict(type="fire_cob", target_id="none", row=0, col=0), 100)
            obs = enter(env, names)
            for slot, name in enumerate(names):
                actions = env.get_legal_actions()
                checked(obs, actions)
                options = [a for a in actions if a["type"] == "plant" and a["slot"] == slot]
                if name == "grave_buster":
                    check(not options, "Grave required")
                    refused(env, plant(slot, 0, 0))
                    continue
                check(options, f"No target for {name}")
                action = options[0]
                step = env.step(action, 1)
                obs = step["observation"]
                event, = step["events"]
                check(card_name(event) == name and any(p["id"] == event["plant_id"] for p in obs["plants"]),
                      f"Wrong planted identity {name}")
                planted.add(event["seed"])
                if name == "coffee_bean":
                    r, c = action["row"], action["col"]
                    cell = obs["board"]["occupancy"][r][c]
                    dig = dict(type="shovel", target_id=event["plant_id"])
                    check(cell["main"] and cell["overlay"] == dig["target_id"]
                          and dig in env.get_legal_actions(), "Missing Coffee Bean hit")
                    obs = env.step(dig, 1)["observation"]
                    check(obs["board"]["occupancy"][r][c] == dict(cell, overlay=None), "Overlay shovel")
                    checked(obs, env.get_legal_actions())
                    print("shovel coffee overlay", r, c)
            print("native packets", i, names)
        check(planted == set(FULL_SEEDS) - {"grave_buster"}, "Coverage gap")
        # The same board must reject early firing, invalid IDs and insufficient aim time.
        uid = next(p["id"] for p in obs["plants"] if p["type"] == "cob_cannon")
        shot = dict(type="fire_cob", target_id=uid, row=5, col=8)
        refused(env, shot, 100)
        obs = env.step(dict(type="wait"), 700)["observation"]
        refused(env, shot, 30)
        refused(env, dict(shot, target_id="missing"), 100)
        check(env.step(shot, 100)["events"][0]["tick"] == obs["tick"], "Unexpected distant shot delay")
        refused(env, shot, 100)
        obs = env.step(dict(type="shovel", target_id=uid), 1)["observation"]
        check(all(c["main"] is None for c in obs["board"]["occupancy"][0][:2]), "Cannon still occupies a cell")
        refused(env, shot, 100)
    for mode, catalog in ((HARD, "full49"), (SURVIVAL, "full49"), (ENDLESS, "legacy16")):
        with lab(mode, catalog) as env:
            obs = env.reset()
            checked(obs, [])
            names = list(CANDIDATES[:10]) if catalog == "legacy16" else ["imitater:pumpkin", *FULL_SEEDS[:9]]
            check(obs["seed_selection"]["imitater"] == (catalog == "full49"), "Wrong catalog")
            obs = enter(env, names)
            checked(obs, env.get_legal_actions())
            print("entry", mode, catalog)


def copy_targets():
    # Reuse one isolated process. Each reset only runs through the first
    # transformation, so no chooser history or later attacks can supply a copy.
    with lab() as env:
        for name in COPY_TARGETS:
            env.reset()
            deck = ["imitater:" + name, name] + [n for n in COPY_TARGETS if n != name][:8]
            obs = enter(env, deck)
            copy, original = obs["seed_packets"][:2]
            check(copy["cost_sun"] == original["cost_sun"], f"Wrong copy price {name}")
            options = [a for a in env.get_legal_actions() if a["type"] == "plant" and a["slot"] == 0]
            if name == "grave_buster":
                check(not options, "Copy cannot create a grave")
                continue
            check(options, f"No copy target for {name}")
            action = options[0]
            result = env.step(action, 1)
            uid = result["events"][0]["plant_id"]
            obs = result["observation"]
            check(obs["seed_packets"][0]["cooldown_ticks"] > 0 and obs["seed_packets"][1]["active"],
                  f"Copy affected original {name}")
            checked(obs, env.get_legal_actions())
            for _ in range(10):
                obs = env.step({"type": "wait"}, 40)["observation"]
                if not any(p["id"] == uid for p in obs["plants"]):
                    break
            check(any(p["imitated"] and p["type"] == name and p["id"] != uid
                      and (p["row"], p["col"]) == (action["row"], action["col"]) for p in obs["plants"]),
                  f"Missing transformed copy {name}")
            checked(obs, env.get_legal_actions())
            print("morph", name, obs["tick"])


class FullProbe:
    name = "full_test"
    deck = ("kernel_pult cob_cannon imitater:wall_nut hypno_shroom coffee_bean doom_shroom "
            "pumpkin wall_nut gloom_shroom potato_mine").split()
    config = dict(engineering="full_plants", deck=deck, accelerated=True)

    def reset(self, episode_index):
        self.entry = None

    def decide(self, obs, actions):
        checked(obs, actions)
        if obs["phase"] == "seed_selection":
            if obs["survival_stage"]:
                return Decision(select_action(["imitater:tall_nut", *self.deck[3:7], *self.deck[8:],
                                               "sunflower", "wall_nut", "kernel_pult"]), 1000)
            return Decision(select_action(self.deck), 1000)
        if obs["phase"] != "playing" or obs["survival_stage"]:
            return Decision({"type": "wait"}, 500)
        if self.entry is None:
            self.entry = obs["tick"] + 1
            return Decision({"type": "wait"}, 1)
        age = obs["tick"] - self.entry
        operations = {
            0: plant(0, 0, 0), 1: plant(1, 0, 0), 2: plant(2, 0, 2),
            3: plant(3, 5, 5), 4: plant(4, 5, 5), 5: plant(5, 4, 4),
            6: plant(6, 1, 2), 7: plant(7, 0, 4), 8: plant(8, 1, 2),
            9: plant(9, 0, 3), 850: plant(4, 4, 4), 1700: plant(4, 1, 2),
            5300: plant(7, 4, 0), 5380: plant(2, 4, 1)}
        if age in operations:
            return Decision(operations[age], 1)
        if age == 700:
            return Decision(next(a for a in actions if a["type"] == "fire_cob"), 100)
        if age == 4400:
            uid = obs["board"]["occupancy"][0][1]["main"]
            return Decision(dict(type="shovel", target_id=uid), 1)
        points = [*operations, 100, 200, 300, 400, 500, 700, 930, 1040, *range(1100, 1600, 15),
                  1800, 1950, 3000, 4300, 4400, 5530, 5590, 5650]
        return Decision({"type": "wait"}, min([500] + [t-age for t in points if t > age]))


def verify(path):
    with path.open() as stream:
        result, = read_episodes(stream)
    print(result)
    evidence = set()
    with path.open() as stream:
        start = json.loads(next(stream))
        check(start["engine"]["engineering_fixture"] == "full_plants" and start["agent"] == "full_test",
              "Wrong test source")
        for row in map(json.loads, stream):
            if row["kind"] == "decision":
                before = row["before"]
                checked(before, row["legal_actions"])
                continue
            if row["kind"] != "transition":
                continue
            obs = row["observation"]
            for event in row["events"]:
                if event["type"] == "cob_fired":
                    check(event["tick"] - before["tick"] == 30, "Near-click guard")
                    evidence.add("guard")
                if event["type"] == "shoveled":
                    check(all(c["main"] is None for c in obs["board"]["occupancy"][0][:2]), "Cannon footprint")
                    evidence.add("dig")
            if any(z["side"] == "friendly" for z in obs["zombies"]):
                evidence.add("friendly")
            if any(f["type"] == "crater" for f in obs["board"]["features"]):
                evidence.add("crater")
            for p in obs["plants"]:
                evidence.add(p["state"])
                if p["type"] == "gloom_shroom":
                    evidence.add("sleep" if p["asleep"] else "awake")
                if p["wake_ticks"] > 0:
                    evidence.add("waking")
                if p["imitated"] and p["type"] == "wall_nut":
                    evidence.add("copy")
                if p["bungee_state"] == "rising":
                    evidence.add("lifting")
                if p["state"] == "cobcannon_ready" and "guard" in evidence:
                    evidence.add("reloaded")
            if obs["survival_stage"] == 1 and row["stop_reason"] == "stage_started":
                copy, original = (obs["seed_packets"][i] for i in (0, 8))
                check(copy["imitates"] == "tall_nut" and original["seed"] == "wall_nut"
                      and copy["cooldown_ticks"] > original["cooldown_ticks"] > 0, "Separate carried cooldowns")
                evidence.add("carry")
    print("native evidence", sorted(evidence))
    check(result["reason"] == "tick_limit" and result["model_calls"] == 0 and
          evidence >= {"guard", "reloaded", "dig", "copy", "carry", "friendly", "crater", "sleep", "awake",
                       "waking", "potato_armed", "cobcannon_firing", "lifting"}, "Missing evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        check(Path("assets").resolve() not in args.trajectory.resolve().parents, "No traces in assets")
        with args.trajectory.open("x") as out:
            sweep()
            copy_targets()
            result, = Runner(lab(), FullProbe(), Budgets(200, 8500, 120), out).run()
            print(result)
    verify(args.trajectory)
