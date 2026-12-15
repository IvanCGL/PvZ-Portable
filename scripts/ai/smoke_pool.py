#!/usr/bin/env python3
"""Real SDL worker checks for the pool fixture, cell geometry and layered lifecycle."""

import argparse
import json
from pathlib import Path

from pvz_ai import Budgets, Environment, RuleAgent, Runner
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import fixture_for_level, step_args
from pvz_ai.transport import require, same_json
from read_trajectory import check_spatial_state, compact_choices
from smoke_multi_lane import WAIT, check_start, funds, plant, reject
from smoke_reset_observe import check_initial


def snapshot(obs):
    check_spatial_state(obs)
    return obs


def step(env, action=WAIT, ticks=1):
    return snapshot(env.step(action, ticks)["observation"])


def model_view(env, obs):
    legal = env.get_legal_actions()
    request = build_input(obs, legal, 1)
    prompt = json.loads(request["prompt"])
    require("plan" not in prompt and same_json(compact_choices(prompt, obs), legal), "Wrong compact choices")
    return prompt["state"]


def pool(env):
    obs = snapshot(env.reset(level=21))
    require(obs["phase"] == "playing" and obs["tutorial"] == "off" and obs["revision"] == 0
            and obs["sun"] == {"balance": 50, "pending": 0} and obs["wave"]["total"] == 10
            and obs["wave"]["spawned"] == 0 and not obs["plants"] and not obs["zombies"]
            and not obs["collectible_sun"], "Unexpected initial pool state")
    require(obs["board"]["terrain"] == [["water" if r in (2, 3) else "grass"] * 9 for r in range(6)],
            "Wrong pool terrain")
    require(sorted((m["row"], m["type"], m["state"]) for m in obs["mowers"]) ==
            [(i, "lawn", "available") for i in range(6)], "Wrong mowers")
    cards = [(c["seed"], c["cost_sun"], c["active"], c["cooldown_ticks"]) for c in obs["seed_packets"]]
    require(cards == [("peashooter", 100, True, 0), ("sunflower", 50, True, 0),
                      ("cherry_bomb", 150, False, 3500), ("wall_nut", 50, False, 2000),
                      ("lily_pad", 25, True, 0), ("repeater", 200, True, 0)], f"Wrong deck {cards}")
    expected = [plant(1, r, c) for r in (0, 1, 4, 5) for c in range(9)]
    expected.extend(plant(4, r, c) for r in (2, 3) for c in range(9))
    require(env.get_legal_actions() == [WAIT] + expected and same_json(env.observe(), obs), "Bad initial choices")
    model_view(env, obs)
    return obs


def gather(env, obs, amount):
    for _ in range(180):
        if funds(obs) >= amount:
            return obs
        if obs["collectible_sun"]:
            obs = step(env, {"type": "collect_sun", "id": obs["collectible_sun"][0]["id"]})
        else:
            obs = step(env, ticks=80)
    raise AssertionError("Insufficient natural sun")


def layers(env):
    obs = pool(env)
    reject(env, "reset", {**fixture_for_level(21), "level": 4}, "INVALID_ARGUMENT")
    for target in (plant(4, 5, 8), plant(1, 3, 8)):
        reject(env, "step", step_args(obs, target, 1), "ILLEGAL_ACTION")
    obs = step(env, plant(4, 3, 8))
    base = obs["board"]["occupancy"][3][8]["base"]
    require(base and obs["plants"][0]["state"] == "invulnerable" and funds(obs) == 25, "Wrong base")
    obs = step(env, ticks=99)
    require(obs["plants"][0]["state"] == "idle", "Pad protection did not expire")
    obs = gather(env, obs, 200)
    legal = env.get_legal_actions()
    require(all(plant(s, 3, 8) in legal for s in (0, 1, 2, 3, 5)), "Missing supported plants")
    reject(env, "step", step_args(obs, plant(4, 3, 8), 1), "ILLEGAL_ACTION")
    obs = step(env, plant(2, 3, 8))
    cell = obs["board"]["occupancy"][3][8]
    require(cell["base"] == base and cell["main"] and cell["main"] != base, "Layer ID conflict")
    require({tuple(p[:4]) for p in model_view(env, obs)["plants"]} ==
            {(3, 8, "base", "lily_pad"), (3, 8, "main", "cherry_bomb")}, "Lost model layer")
    reject(env, "step", step_args(obs, plant(1, 3, 8), 1), "ILLEGAL_ACTION")
    obs = step(env, ticks=99)
    cell = obs["board"]["occupancy"][3][8]
    require(cell["base"] == base and cell["main"] is None and plant(1, 3, 8) in env.get_legal_actions(),
            "Bomb did not clear just the upper layer")
    print("PASS initial deck, terrain rejections, pad protection, stacked bomb and independent removal")


def repeater(env):
    obs = gather(env, pool(env), 200)
    for _ in range(120):
        target = next((z for z in obs["zombies"] if z["state"] == "walking" and z["body_col"] > 3), None)
        if target:
            break
        obs = step(env, ticks=40)
    require(target, "Missing approach")
    r = target["row"]
    obs = step(env, plant(5, r, 0))
    require(funds(obs) == 0 and obs["plants"][0]["type"] == "repeater", "Repeater debit")
    hits = []
    shooting = False
    hp = {}
    for _ in range(200):
        obs = step(env, ticks=5)
        shooting |= any(p["state"] == "shooting" for p in obs["plants"])
        for z in obs["zombies"]:
            if z["row"] != r:
                continue
            value = sum(z["health"].values())
            if hp.get(z["id"], value) > value:
                hits.append((obs["tick"], z["id"]))
            hp[z["id"]] = value
        if shooting and len(hits) >= 2 and hits[-1][1] == hits[-2][1] and hits[-1][0] - hits[-2][0] <= 35:
            print(f"PASS isolated Repeater shooting, paired HP drops in row {r} at ticks {hits[-2][0]}, {hits[-1][0]}")
            return
    raise AssertionError("No paired hits from isolated Repeater")


def terminal(env, obs):
    require(obs["terminal"]["done"] and obs["terminal"]["outcome"] == obs["phase"]
            and same_json(obs, env.observe()) and not env.get_legal_actions(), "Terminal state not frozen")
    reject(env, "step", step_args(obs, WAIT, 1), "WRONG_STATE")
    fresh = pool(env)
    require(fresh["episode_id"] != obs["episode_id"], "Reused episode")
    reject(env, "step", step_args(obs, WAIT, 1), "STALE_STATE")


def exposed_water(env):
    # Build two exposed stacks and protect only land. Observe actual submerged mower removal.
    obs = pool(env)
    tasks = [plant(1, 0, 0)] + [plant(slot, row, 7) for row in (2, 3) for slot in (4, 1)]
    water_ids = {m["id"] for m in obs["mowers"] if m["row"] in (2, 3)}
    layers_seen, damaged, removed, running, sunk = set(), set(), set(), set(), set()
    water = set()
    for _ in range(1800):
        actions = env.get_legal_actions()
        take = next((a for a in actions if a["type"] == "collect_sun"), None)
        if take:
            action = take
        elif tasks and tasks[0] in actions:
            action = tasks.pop(0)
        else:
            attackers = [z for z in obs["zombies"] if z["row"] not in (2, 3) and z["state"] in ("walking", "eating")]
            shooters = [p["row"] for p in obs["plants"] if p["type"] == "peashooter"]
            rows = sorted({z["row"] for z in attackers}, key=shooters.count)
            action = next((a for r in rows for a in actions if a.get("slot") == 0 and a["row"] == r), WAIT)
        near = any(z["row"] in (2, 3) and z["body_col"] < 1 for z in obs["zombies"])
        obs = step(env, action, (4 if near else 40) if action == WAIT else 1)
        water.update(z["water"] for z in obs["zombies"])
        for p in obs["plants"]:
            if p["row"] in (2, 3):
                layers_seen.add(p["id"])
                if p["hp"] < 300:
                    damaged.add(p["id"])
        removed.update(layers_seen - {p["id"] for p in obs["plants"]})
        running.update(m["id"] for m in obs["mowers"] if m["id"] in water_ids and m["state"] == "running")
        if obs["phase"] == "playing":
            sunk.update(running - {m["id"] for m in obs["mowers"]})
        if obs["terminal"]["done"]:
            break
    require(len(layers_seen) == 4 and len(damaged & removed) >= 2 and "in_pool" in water and sunk,
            f"Missing water exposure evidence {layers_seen}, {damaged}, {removed}, {water}, {sunk}")
    terminal(env, obs)
    print(f'PASS stacked damage and removal, water states {sorted(water)}, {len(sunk)} ordinary water-row '
          f'mowers ran and disappeared during play, {obs["phase"]} snapshot and fresh pool reset')


def day_check(env):
    obs = snapshot(env.reset(level=1))
    check_initial(obs)
    obs = step(env, plant(0, 2, 0))
    require(obs["board"]["occupancy"][2][0]["main"] and funds(obs) == 50, "1-1 placement")
    obs = snapshot(check_start(env))
    for _ in range(180):
        z = next((z for z in obs["zombies"] if 4 < z["body_col"] < 6), None)
        if z:
            break
        obs = step(env, ticks=50)
    require(z, "No day approach")
    r = z["row"]
    view = model_view(env, obs)
    require(any(v[0] == r and v[1] == z["body_col"] for v in view["zombies"]), "Wrong body center")
    obs = step(env, plant(3, r, 3))
    require(obs["board"]["occupancy"][r][3]["main"], "1-4 placement")
    print(f'PASS day reset, actions, row {r} body x={z["body_x_px"]}, col={z["body_col"]}, '
          'column 3 ahead and 7 behind')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    args = parser.parse_args()
    with Environment(args.executable, args.resources, level=21) as worker:
        layers(worker)
        repeater(worker)
        exposed_water(worker)
        result = Runner(worker, RuleAgent(), Budgets(max_ticks=45000)).run_episode(1)
        require(result.reason == "terminal", f"Unfinished Rule check {result}")
        terminal(worker, worker.observe())
        print("PASS Rule terminal freeze, step refusal and pool reset", result.outcome)
        day_check(worker)
