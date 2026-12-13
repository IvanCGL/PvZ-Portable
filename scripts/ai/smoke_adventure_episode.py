#!/usr/bin/env python3
"""Check sun accounting, real combat, settlement and reset in a single SDL worker."""

import argparse
from itertools import count
from pathlib import Path
import subprocess
import sys
import time

from pvz_ai import CommandError, Environment, RuleAgent
from pvz_ai.protocol import step_args
from smoke_handshake import SmokeFailure, check_hello, expect_error, require, same_json
from smoke_plant_step import WAIT
from smoke_reset_observe import check_initial


bad_ids = count()
policy = RuleAgent()


def choose(obs, actions):
    decision = policy.decide(obs, actions)
    return decision.action, decision.n_ticks


def reset(client):
    obs = client.reset()
    check_initial(obs)
    return obs


def stable(client, obs, actions):
    require(same_json(client.observe(), obs)
            and same_json(client.get_legal_actions(), actions), "Observation or legal actions changed")


def reject(client, obs, action, code, reason=None, *, previous=None):
    actions = client.get_legal_actions()
    # Bypass local argument validation to probe the C++ rejection path.
    name = f"bad{next(bad_ids)}"
    client._game.send("step", name, args=step_args(previous or obs, action, 1))
    details = expect_error(client._game, name, code, 5)
    if reason:
        require(details.get("reason") == reason, f"Unexpected rejection {details}")
    stable(client, obs, actions)


def sun_actions(obs):
    return [{"type": "collect_sun", "id": item["id"]} for item in obs["collectible_sun"]]


def funds(obs):
    return obs["sun"]["balance"] + obs["sun"]["pending"]


def check_expiry(client):
    obs = reset(client)
    obs = client.step(client.get_legal_actions()[1], 400)["observation"]
    old = sun_actions(obs)[0]
    for _ in range(3):
        obs = client.step(WAIT, 1000)["observation"]
    require(old not in client.get_legal_actions() and obs["collectible_sun"] and funds(obs) == 50,
            "Expected expiry, new sun and no automatic collection")
    reject(client, obs, old, "ILLEGAL_ACTION", "sun_unavailable")
    return old


def open_game(client, old):
    initial = reset(client)
    first = client.get_legal_actions()[1]
    obs = client.step(first, 400)["observation"]
    actions = client.get_legal_actions()
    require(actions == [WAIT] + sun_actions(obs) and len(actions) == 2, "Missing first sky sun")
    collect = actions[1]
    for bad in (None, False, 1, [], {}, ""):
        reject(client, obs, {**collect, "id": bad}, "INVALID_ARGUMENT")
    reject(client, obs, {**collect, "extra": True}, "INVALID_ARGUMENT")
    reject(client, obs, collect, "STALE_STATE", previous=initial)
    for bad in (old, {**collect, "id": "nonexistent"}, {**collect, "id": obs["plants"][0]["id"]}):
        reject(client, obs, bad, "ILLEGAL_ACTION", "sun_unavailable")

    flying = client.step(collect, 1)["observation"]
    require(flying["sun"] == {"balance": 50, "pending": 25} and not flying["collectible_sun"],
            "Pickup must leave the sun in flight")
    reject(client, flying, collect, "ILLEGAL_ACTION", "sun_unavailable")
    time.sleep(0.3)
    stable(client, flying, [WAIT])
    paid = client.step(WAIT, 400)["observation"]
    require(paid["sun"] == {"balance": 75, "pending": 0}, "First sun credited incorrectly")
    reject(client, paid, collect, "ILLEGAL_ACTION", "sun_unavailable")
    obs = client.step(WAIT, 360)["observation"]
    second = sun_actions(obs)[0]
    require(second in client.get_legal_actions() and second != collect, "Missing new sun identity")
    obs = client.step(second, 1)["observation"]
    require(obs["sun"] == {"balance": 75, "pending": 25}, "Missing pending purchasing power")
    reject(client, obs, first, "ILLEGAL_ACTION", "occupied")
    target = client.get_legal_actions()[1]
    require(target["type"] == "plant" and target["col"] == 1, "Wrong affordable target")
    obs = client.step(target, 1)["observation"]
    require(obs["sun"] == {"balance": -25, "pending": 25} and len(obs["plants"]) == 2
            and obs["tutorial"] == "level_1_completed", "Pending-sun purchase or tutorial failed")
    obs = client.step(WAIT, 120)["observation"]
    require(obs["sun"] == {"balance": 0, "pending": 0} and obs["zombies"],
            "Missing credit or combat after second plant")
    print("PASS expired/reused/duplicate/foreign IDs, pending funds, occupied target and second plant")
    return obs


def check_end(client, obs):
    require(obs["terminal"]["done"] and obs["phase"] in ("won", "lost"), "No native result")
    check_hello(client.hello(), obs["phase"])
    stable(client, obs, [])
    for action in (WAIT, {"type": "plant", "slot": 0, "row": 2, "col": 0},
                   {"type": "collect_sun", "id": "old"}):
        reject(client, obs, action, "WRONG_STATE")
    time.sleep(0.3)
    stable(client, obs, [])
    fresh = reset(client)
    require(fresh["episode_id"] != obs["episode_id"], "Reset reused episode")
    reject(client, fresh, WAIT, "STALE_STATE", previous=obs)
    check_hello(client.hello(), "playing")
    stable(client, fresh, client.get_legal_actions())
    print(f'PASS {obs["phase"]} tick={obs["tick"]} rev={obs["revision"]}, terminal freeze, rejection and reset')
    return fresh


def check_combat(client, obs):
    previous, removed, evidence = {}, set(), set()
    for _ in range(800):
        living = {z["id"]: z for z in obs["zombies"]}
        require(not removed.intersection(living), "Zombie ID reused after removal")
        removed.update(previous.keys() - living.keys())
        for key, z in living.items():
            hp = z["health"]
            require(z["type"] == "normal" and z["row"] == 2 and 0 <= hp["body"] <= 270
                    and hp["helmet"] == hp["shield"] == hp["flying"] == 0, "Wrong 1-1 zombie")
            evidence.add(z["state"])
            if key in previous:
                if z["x_px"] < previous[key]["x_px"]:
                    evidence.add("movement")
                if hp["body"] < previous[key]["health"]["body"]:
                    evidence.add("damage")
        previous = living
        for plant in obs["plants"]:
            require(obs["board"]["occupancy"][plant["row"]][plant["col"]]["main"] == plant["id"],
                    "Live plant missing from its cell")
            evidence.add(plant["state"])
        if obs["phase"] != "playing":
            break
        actions = client.get_legal_actions()
        require([a for a in actions if a["type"] == "collect_sun"] == sun_actions(obs),
                "Observation and query disagree on sun")
        if "frozen" not in evidence:
            time.sleep(0.4)
            stable(client, obs, actions)
            evidence.add("frozen")
        action, ticks = choose(obs, actions)
        if action["type"] == "collect_sun":
            evidence.add("collection")
        # Sample often enough to see a firing animation and combat damage.
        new = client.step(action, min(ticks, 20))["observation"]
        delta = {"wait": 0, "collect_sun": 25, "plant": -100}[action["type"]]
        require(funds(new) == funds(obs) + delta, "Unexpected sun change during combat")
        obs = new

    require(removed and {"walking", "movement", "damage", "shooting", "collection"} <= evidence,
            f"Missing combat evidence {evidence}")
    require(obs["phase"] == "finishing" and obs["wave"]["spawned"] == obs["wave"]["total"]
            and not obs["terminal"]["done"], "Missing finishing boundary")
    check_hello(client.hello(), "finishing")
    stable(client, obs, [WAIT] + sun_actions(obs))
    reject(client, obs, {"type": "plant", "slot": 0, "row": 2, "col": 8},
           "ILLEGAL_ACTION", "finishing")
    print(f'PASS combat, IDs, health, removal and finishing at tick {obs["tick"]}, states={sorted(evidence)}')
    obs = client.step(WAIT, 1)["observation"]
    require(obs["phase"] == "finishing", "Award skipped the native fade")
    for _ in range(6):
        before = obs
        obs = client.step(WAIT, 1000)["observation"]
        require(funds(obs) == funds(before), "Award collected ordinary sun")
        if obs["terminal"]["done"]:
            break
    require(obs["phase"] == "won" and not obs["zombies"], "Missing win after native settlement")
    return check_end(client, obs)


def check_exposed_lane(client, obs):
    # A mower can still win this game. Do not force a particular outcome.
    damage = removed = False
    seen = set()
    for _ in range(500):
        if obs["tutorial"] != "level_1_completed":
            actions = client.get_legal_actions()
            plants = [a for a in actions if a["type"] == "plant"]
            action, ticks = (plants[-1], 1) if plants else choose(obs, actions)
        else:
            action, ticks = WAIT, 50
        new = client.step(action, ticks)["observation"]
        if action == WAIT:
            require(funds(new) == funds(obs), "Unrequested pickup in exposed lane or fade")
        live = {p["id"] for p in new["plants"]}
        cells = {cell["main"] for row in new["board"]["occupancy"] for cell in row if cell["main"]}
        require(cells == live, "Plant removal left stale occupancy")
        removed |= bool(seen - live)
        seen = live
        damage |= any(p["hp"] < 300 for p in new["plants"])
        obs = new
        if obs["terminal"]["done"]:
            break
    require(damage and removed, "Exposed lane did not exercise plant damage and removal")
    print("PASS exposed plants damaged and removed, uncollected sun never credited")
    check_end(client, obs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    args = parser.parse_args()
    try:
        with Environment(args.executable, args.resources) as client:
            saves = Path(client._session.name)
            old = check_expiry(client)
            obs = open_game(client, old)
            fresh = check_combat(client, obs)
            check_exposed_lane(client, fresh)
        require(not saves.exists(), "Session cleanup failed")
        print("PASS real episodes, protocol-only stdout, close and cleanup")
        return 0
    except (CommandError, SmokeFailure, OSError, subprocess.TimeoutExpired, KeyError, TypeError, IndexError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
