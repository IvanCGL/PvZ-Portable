#!/usr/bin/env python3
"""Check sun accounting, real combat, settlement and reset in a single SDL worker."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from play_adventure import Adventure, choose
from smoke_handshake import Game, SmokeFailure, check_hello, expect_error, require, same_json
from smoke_plant_step import WAIT, step_args


def stable(client, obs, actions):
    require(same_json(client.call("observe")["observation"], obs)
            and same_json(client.legal(obs), actions), "Observation or legal actions changed")


def reject(client, obs, action, code, reason=None, *, previous=None):
    actions = client.legal(obs)
    name = f"bad{next(client.ids)}"
    client.game.send("step", name, args=step_args(previous or obs, action, 1))
    details = expect_error(client.game, name, code, 5)
    if reason:
        require(details.get("reason") == reason, f"Unexpected rejection {details}")
    stable(client, obs, actions)


def sun_actions(obs):
    return [{"type": "collect_sun", "id": item["id"]} for item in obs["collectible_sun"]]


def funds(obs):
    return obs["sun"]["balance"] + obs["sun"]["pending"]


def check_expiry(client):
    obs = client.reset()
    obs = client.step(obs, client.legal(obs)[1], 400)
    old = sun_actions(obs)[0]
    for _ in range(3):
        obs = client.step(obs, WAIT, 1000)
    require(old not in client.legal(obs) and obs["collectible_sun"] and funds(obs) == 50,
            "Expected expiry, new sun and no automatic collection")
    reject(client, obs, old, "ILLEGAL_ACTION", "sun_unavailable")
    return old


def open_game(client, old):
    initial = client.reset()
    first = client.legal(initial)[1]
    obs = client.step(initial, first, 400)
    actions = client.legal(obs)
    require(actions == [WAIT] + sun_actions(obs) and len(actions) == 2, "Missing first sky sun")
    collect = actions[1]
    for bad in (None, False, 1, [], {}, ""):
        reject(client, obs, {**collect, "id": bad}, "INVALID_ARGUMENT")
    reject(client, obs, {**collect, "extra": True}, "INVALID_ARGUMENT")
    reject(client, obs, collect, "STALE_STATE", previous=initial)
    for bad in (old, {**collect, "id": "nonexistent"}, {**collect, "id": obs["plants"][0]["id"]}):
        reject(client, obs, bad, "ILLEGAL_ACTION", "sun_unavailable")

    flying = client.step(obs, collect, 1)
    require(flying["sun"] == {"balance": 50, "pending": 25} and not flying["collectible_sun"],
            "Pickup must leave the sun in flight")
    reject(client, flying, collect, "ILLEGAL_ACTION", "sun_unavailable")
    time.sleep(0.3)
    stable(client, flying, [WAIT])
    paid = client.step(flying, WAIT, 400)
    require(paid["sun"] == {"balance": 75, "pending": 0}, "First sun credited incorrectly")
    reject(client, paid, collect, "ILLEGAL_ACTION", "sun_unavailable")
    obs = client.step(paid, WAIT, 360)
    second = sun_actions(obs)[0]
    require(second in client.legal(obs) and second != collect, "Missing new sun identity")
    obs = client.step(obs, second, 1)
    require(obs["sun"] == {"balance": 75, "pending": 25}, "Missing pending purchasing power")
    reject(client, obs, first, "ILLEGAL_ACTION", "occupied")
    target = client.legal(obs)[1]
    require(target["type"] == "plant" and target["col"] == 1, "Wrong affordable target")
    obs = client.step(obs, target, 1)
    require(obs["sun"] == {"balance": -25, "pending": 25} and len(obs["plants"]) == 2
            and obs["tutorial"] == "level_1_completed", "Pending-sun purchase or tutorial failed")
    obs = client.step(obs, WAIT, 120)
    require(obs["sun"] == {"balance": 0, "pending": 0} and obs["zombies"],
            "Missing credit or combat after second plant")
    print("PASS expired/reused/duplicate/foreign IDs, pending funds, occupied target and second plant")
    return obs


def check_end(client, obs):
    require(obs["terminal"]["done"] and obs["phase"] in ("won", "lost"), "No native result")
    check_hello(client.call("hello"), obs["phase"])
    stable(client, obs, [])
    for action in (WAIT, {"type": "plant", "slot": 0, "row": 2, "col": 0},
                   {"type": "collect_sun", "id": "old"}):
        reject(client, obs, action, "WRONG_STATE")
    time.sleep(0.3)
    stable(client, obs, [])
    fresh = client.reset()
    require(fresh["episode_id"] != obs["episode_id"], "Reset reused episode")
    reject(client, fresh, WAIT, "STALE_STATE", previous=obs)
    check_hello(client.call("hello"), "playing")
    stable(client, fresh, client.legal(fresh))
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
        actions = client.legal(obs)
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
        new = client.step(obs, action, min(ticks, 20))
        delta = {"wait": 0, "collect_sun": 25, "plant": -100}[action["type"]]
        require(funds(new) == funds(obs) + delta, "Unexpected sun change during combat")
        obs = new

    require(removed and {"walking", "movement", "damage", "shooting", "collection"} <= evidence,
            f"Missing combat evidence {evidence}")
    require(obs["phase"] == "finishing" and obs["wave"]["spawned"] == obs["wave"]["total"]
            and not obs["terminal"]["done"], "Missing finishing boundary")
    check_hello(client.call("hello"), "finishing")
    stable(client, obs, [WAIT] + sun_actions(obs))
    reject(client, obs, {"type": "plant", "slot": 0, "row": 2, "col": 8},
           "ILLEGAL_ACTION", "finishing")
    print(f'PASS combat, IDs, health, removal and finishing at tick {obs["tick"]}, states={sorted(evidence)}')
    obs = client.step(obs, WAIT, 1)
    require(obs["phase"] == "finishing", "Award skipped the native fade")
    for _ in range(6):
        before = obs
        obs = client.step(obs, WAIT, 1000)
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
            actions = client.legal(obs)
            plants = [a for a in actions if a["type"] == "plant"]
            action, ticks = (plants[-1], 1) if plants else choose(obs, actions)
        else:
            action, ticks = WAIT, 50
        new = client.step(obs, action, ticks)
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
        with tempfile.TemporaryDirectory(prefix="pvz-ai-episode-") as saves:
            with Game(args.executable.resolve(), args.resources.resolve(), Path(saves), 10) as game:
                client = Adventure(game)
                old = check_expiry(client)
                obs = open_game(client, old)
                fresh = check_combat(client, obs)
                check_exposed_lane(client, fresh)
                client.close()
        require(not Path(saves).exists(), "Session cleanup failed")
        print("PASS real episodes, protocol-only stdout, close and cleanup")
        return 0
    except (SmokeFailure, OSError, subprocess.TimeoutExpired, KeyError, TypeError, IndexError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
