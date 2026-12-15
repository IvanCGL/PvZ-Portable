#!/usr/bin/env python3
"""Real first-time 1-4 economics, combat, settlement and cross-fixture resets."""

import argparse
from pathlib import Path

from pvz_ai import CommandError, Environment, RuleAgent, Runner
from pvz_ai.protocol import fixture_for_level, step_args
from pvz_ai.transport import require, same_json
from smoke_reset_observe import check_initial


WAIT = {"type": "wait"}


def plant(slot, row, col):
    return {"type": "plant", "slot": slot, "row": row, "col": col}


def funds(obs):
    return obs["sun"]["balance"] + obs["sun"]["pending"]


def check_cells(obs):
    cells = obs["board"]["occupancy"]
    actual = {(r, c): cell["main"] for r, row in enumerate(cells)
              for c, cell in enumerate(row) if cell["main"] is not None}
    expected = {(p["row"], p["col"]): p["id"] for p in obs["plants"]}
    require(len(expected) == len(obs["plants"]) and actual == expected, "Stale or mismatched occupancy")


def advance(env, action=WAIT, ticks=1):
    require(action in env.get_legal_actions(), f"Missing legal action {action}")
    obs = env.step(action, ticks)["observation"]
    check_cells(obs)
    return obs


def reject(env, command, args, code):
    old, legal = env.observe(), env.get_legal_actions()
    try:
        env._request(command, args)  # Probe worker validation even for locally unsupported fixtures.
    except CommandError as error:
        require(not error.fatal and error.code == code, f"Wrong refusal: {error}")
    else:
        raise AssertionError("Invalid command accepted")
    require(same_json(env.observe(), old) and same_json(env.get_legal_actions(), legal), "Error changed state")


def check_start(env):
    obs = env.reset(level=4)
    check_cells(obs)
    require(obs["phase"] == "playing" and obs["tutorial"] == "off" and obs["revision"] == 0
            and not obs["plants"] and not obs["zombies"] and not obs["collectible_sun"]
            and obs["wave"]["total"] == 10 and obs["wave"]["spawned"] == 0
            and obs["sun"] == {"balance": 50, "pending": 0}, "Wrong 1-4 start")
    require(obs["board"]["terrain"] == [["grass"] * 9 for _ in range(5)]
            and sorted(m["row"] for m in obs["mowers"] if m["state"] == "available") == list(range(5)),
            "Missing grass or mowers")
    cards = [(p["slot"], p["seed"], p["cost_sun"], p["active"], p["cooldown_ticks"])
             for p in obs["seed_packets"]]
    require(cards == [(0, "peashooter", 100, True, 0), (1, "sunflower", 50, True, 0),
                      (2, "cherry_bomb", 150, False, 3500), (3, "wall_nut", 50, False, 2000)],
            f"Unexpected cards {cards}")
    require(env.get_legal_actions() == [WAIT] + [plant(1, r, c) for r in range(5) for c in range(9)],
            "Expected all 45 sunflower cells")
    return obs


def full_bank(env):
    obs = check_start(env)
    for _ in range(80):
        if funds(obs) >= 150 and all(p["active"] for p in obs["seed_packets"]):
            break
        if obs["collectible_sun"]:
            obs = advance(env, {"type": "collect_sun", "id": obs["collectible_sun"][0]["id"]})
        else:
            obs = advance(env, ticks=100)
    expected = [WAIT] + [plant(s, r, c) for s in range(4) for r in range(5) for c in range(9)]
    expected += [{"type": "collect_sun", "id": s["id"]} for s in obs["collectible_sun"]]
    require(env.get_legal_actions() == expected == env.get_legal_actions()
            and same_json(obs, env.observe()), "Missing or unstable multi-slot choices")
    print("PASS 180 ordered legal plant choices, frozen query")


def economy_and_cherry(env):
    obs = check_start(env)
    for args in ({**fixture_for_level(1), "level": 4}, {**fixture_for_level(4), "level": 1},
                 {**fixture_for_level(4), "level": 4.0}, {**fixture_for_level(4), "seed": 0}):
        reject(env, "reset", args, "INVALID_ARGUMENT")
    reject(env, "step", step_args(obs, plant(3, 1, 0), 1), "ILLEGAL_ACTION")
    obs = advance(env, plant(1, 2, 0))
    require(funds(obs) == 0 and obs["seed_packets"][1]["cooldown_ticks"] == 750, "Sunflower debit")
    # Spend one produced token and one sky token on the second sunflower.
    for source in ("plant", "sky"):
        for _ in range(60):
            token = next((s for s in obs["collectible_sun"] if s["source"] == source), None)
            if token:
                break
            obs = advance(env, ticks=40)
        require(token and token["value_sun"] == 25, f"No {source} sun")
        collect = {"type": "collect_sun", "id": token["id"]}
        old = funds(obs)
        obs = advance(env, collect)
        require(obs["sun"]["pending"] == 25 and funds(obs) == old + 25, "Bad pickup")
        reject(env, "step", step_args(obs, collect, 1), "ILLEGAL_ACTION")
        obs = advance(env, ticks=120)
        require(obs["sun"] == {"balance": old + 25, "pending": 0}, "Bad credit")
    if obs["seed_packets"][1]["cooldown_ticks"]:
        obs = advance(env, ticks=obs["seed_packets"][1]["cooldown_ticks"])
    reject(env, "step", step_args(obs, plant(1, 2, 0), 1), "ILLEGAL_ACTION")
    obs = advance(env, plant(1, 0, 0))
    require(funds(obs) == 0 and len(obs["plants"]) == 2, "Produced sun not spent")
    print("PASS 1-4 lawn, cards, invalid resets, planted and sky sun credit, duplicate rejection and spending")

    wall = None
    for _ in range(250):
        legal = env.get_legal_actions()
        pickup = next((a for a in legal if a["type"] == "collect_sun"), None)
        if pickup:
            obs = advance(env, pickup)
        elif not wall and obs["zombies"] and plant(3, obs["zombies"][0]["row"], 6) in legal:
            row = obs["zombies"][0]["row"]
            obs = advance(env, plant(3, row, 6))
            wall = obs["board"]["occupancy"][row][6]["main"]
            require(wall and obs["seed_packets"][3]["cooldown_ticks"] == 3000, "Wall-nut refresh")
        else:
            if wall and plant(2, row, 7) in legal:
                victim = next((z for z in obs["zombies"] if z["row"] == row and z["state"] == "eating"), None)
                if victim and any(p["id"] == wall and p["hp"] < 4000 for p in obs["plants"]):
                    break
            obs = advance(env, ticks=50)
    else:
        raise AssertionError("Could not intercept a zombie with a Wall-nut")
    old = funds(obs)
    obs = advance(env, plant(2, row, 7))
    bomb = obs["board"]["occupancy"][row][7]["main"]
    require(funds(obs) == old - 150 and obs["seed_packets"][2]["cooldown_ticks"] == 5000
            and any(p["id"] == bomb and p["state"] == "arming" for p in obs["plants"]), "Cherry purchase")
    obs = advance(env, ticks=98)
    require(obs["board"]["occupancy"][row][7]["main"] == bomb and victim["id"] in
            {z["id"] for z in obs["zombies"]}, "Premature explosion")
    obs = advance(env)
    require(obs["board"]["occupancy"][row][7]["main"] is None and victim["id"] not in
            {z["id"] for z in obs["zombies"]} and obs["board"]["occupancy"][row][6]["main"] == wall,
            "Explosion did not remove the cherry and adjacent zombie")
    print("PASS Wall-nut damage, Cherry Bomb debit, cooldown, explosion at tick 100 and cell release")


def terminal(env, obs):
    require(obs["terminal"]["done"] and not env.get_legal_actions()
            and same_json(env.observe(), obs), "Terminal latch failed")
    reject(env, "step", step_args(obs, WAIT, 1), "WRONG_STATE")
    fresh = env.reset(level=1)
    check_initial(fresh)
    require(fresh["episode_id"] != obs["episode_id"], "Episode ID reused")
    reject(env, "step", step_args(obs, WAIT, 1), "STALE_STATE")


def more_sun(env):
    # This native reminder has a per-player latch. A second fresh fixture must see it too.
    for _ in range(2):
        obs = check_start(env)
        for _ in range(30):
            obs = advance(env, ticks=500)
            if obs["tutorial"] != "off" or obs["terminal"]["done"]:
                break
        require(obs["tutorial"] == "more_sun_pick_up_sunflower" and obs["wave"]["spawned"] >= 5,
                "Missing later sunflower reminder")
        obs = advance(env, plant(1, 2, 0))
        require(obs["tutorial"] == "more_sun_refresh_sunflower", "Missing reminder refresh")
    print("PASS native more-sun reminder and per-player latch reset")


def exposed(env):
    obs = check_start(env)
    target = None
    evidence = set()
    for _ in range(800):
        if obs["zombies"] and not target:
            row = obs["zombies"][0]["row"]
            obs = advance(env, plant(1, row, 8))
            target = obs["board"]["occupancy"][row][8]["main"]
        else:
            obs = advance(env, ticks=50)
        if target:
            hp = next((p["hp"] for p in obs["plants"] if p["id"] == target), None)
            if hp is None:
                evidence.add("removed")
            elif hp < 300:
                evidence.add("damaged")
        if any(m["state"] == "running" for m in obs["mowers"]):
            evidence.add("running")
        if len(obs["mowers"]) < 5:
            evidence.add("spent")
        if obs["terminal"]["done"]:
            break
    require(evidence == {"damaged", "removed", "running", "spent"}, f"Missing exposure evidence {evidence}")
    terminal(env, obs)
    print(f'PASS plant damage/removal, running and removed mowers, {obs["phase"]}, reset to 1-1')


def defend(env):
    check_start(env)
    rows, types, shots = set(), set(), set()

    def inspect(before, action, step):
        obs = step["observation"]
        check_cells(obs)
        rows.update(z["row"] for z in obs["zombies"])
        types.update(z["type"] for z in obs["zombies"])
        shots.update(p["row"] for p in obs["plants"] if p["state"] == "shooting")

    result = Runner(env, RuleAgent(), on_step=inspect).run_episode(1)
    require(result.outcome == "won", f"Rule failed: {result}")
    require(len(rows) == 5 and len(shots) >= 2 and {"flag", "normal"} <= types, "Missing multi-lane combat")
    terminal(env, env.observe())
    print(f"PASS Rule won in {result.ticks} ticks, lanes={sorted(rows)}, zombies={sorted(types)}, reset to 1-1")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    args = parser.parse_args()
    with Environment(args.executable, args.resources, level=4) as worker:
        require(worker.hello()["adventure_levels"] == [1, 4, 21], "Wrong supported levels")
        full_bank(worker)
        economy_and_cherry(worker)
        more_sun(worker)
        exposed(worker)
        defend(worker)
