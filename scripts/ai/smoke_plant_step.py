#!/usr/bin/env python3
"""Exercise legal planting and exact application ticks against real Adventure 1-1."""

import argparse
from itertools import count
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from smoke_handshake import Game, SmokeFailure, check_hello, expect_error, ready, require, same_json
from smoke_reset_observe import FIXTURE, check_initial, success


WAIT = {"type": "wait"}


def step_args(obs, action, ticks):
    return {"episode_id": obs["episode_id"], "revision": obs["revision"],
            "action": action, "n_ticks": ticks}


def exercise(game, args, eof):
    ids = count()

    def call(command, payload=None):
        timeout = args.step_timeout if command in ("reset", "step") else args.response_timeout
        return success(game, command, f"q{next(ids)}", timeout, payload)

    def reset():
        result = call("reset", FIXTURE)
        require(result["seed"] is None, "Unexpected seed control")
        obs = result["observation"]
        check_initial(obs)
        require(same_json(call("observe")["observation"], obs), "Reset snapshot changed")
        return obs

    def query(obs):
        result = call("get_legal_actions")
        require(result["episode_id"] == obs["episode_id"] and type(result["revision"]) is int
                and result["revision"] == obs["revision"] and result["selection"] is None,
                "Legal query has the wrong episode, revision or selection")
        actions = result["actions"]
        require(isinstance(actions, list) and actions and actions[0] == WAIT, "Missing wait")
        collections = [{"type": "collect_sun", "id": sun["id"]} for sun in obs["collectible_sun"]]
        if collections:
            require(actions[-len(collections):] == collections, "Wrong sun actions or ordering")
        for action in actions[1:len(actions) - len(collections)]:
            require(set(action) == {"type", "slot", "row", "col"} and action["type"] == "plant"
                    and all(type(action[key]) is int for key in ("slot", "row", "col")),
                    f"Invalid plant action {action!r}")
        return result

    def frozen(obs):
        before = query(obs)
        require(same_json(query(obs), before), "Consecutive legal queries changed")
        time.sleep(1.1)
        require(same_json(call("observe")["observation"], obs) and same_json(query(obs), before),
                "Observation or legal actions changed while idle")
        return before["actions"]

    def reject(obs, payload, code="INVALID_ARGUMENT", reason=None, command="step"):
        before = query(obs)
        request_id = f"bad{next(ids)}"
        if isinstance(payload, bytes):
            game.send_raw(payload)
            request_id = None
        else:
            game.send(command, request_id, args=payload)
        details = expect_error(game, request_id, code, args.response_timeout)
        if reason:
            allowed = (reason,) if isinstance(reason, str) else reason
            require(details.get("reason") in allowed, f"Expected {reason}, received {details!r}")
        if code == "STALE_STATE":
            require(details["episode_id"] == obs["episode_id"] and type(details["revision"]) is int
                    and details["revision"] == obs["revision"], "Incorrect current state in stale error")
        require(same_json(call("observe")["observation"], obs) and same_json(query(obs), before),
                f"Rejected request changed the episode: {payload!r}")

    def step(obs, action, ticks):
        result = call("step", step_args(obs, action, ticks))
        require(type(result["requested_ticks"]) is int and type(result["executed_ticks"]) is int
                and result["executed_ticks"] == result["requested_ticks"] == ticks
                and result["stop_reason"] == "budget" and result["events"] == [], "Wrong step budget")
        new = result["observation"]
        require(new["tick"] == obs["tick"] + ticks and new["revision"] == obs["revision"] + 1
                and new["episode_id"] == obs["episode_id"] and new["phase"] == "playing",
                "Incorrect tick/revision or episode changed")
        require(same_json(call("observe")["observation"], new), "Step result is not the live state")
        require(new["terminal"] == {"done": False, "outcome": None} and not new["zombies"]
                and new["wave"]["spawned"] == 0, "Unexpected combat/terminal transition")
        return new

    def check_plant(obs, action, cooldown, expected_id=None):
        require(len(obs["plants"]) == 1, "Expected exactly one plant")
        plant = obs["plants"][0]
        require((expected_id is None or plant["id"] == expected_id) and plant["type"] == "peashooter"
                and plant["row"] == action["row"] and plant["col"] == action["col"]
                and plant["hp"] == 300 and plant["state"] == "idle" and not plant["asleep"]
                and plant["imitates"] is None, f"Wrong plant or changed ID: {plant!r}")
        empty = {"base": None, "main": None, "armor": None, "overlay": None}
        expected = [[empty for _ in range(9)] for _ in range(5)]
        expected[action["row"]][action["col"]] = {**empty, "main": plant["id"]}
        require(obs["board"]["occupancy"] == expected, "Wrong layered occupancy or plant ID")
        require(obs["sun"] == {"balance": 50, "pending": 0}, "Wrong debit or automatic sun pickup")
        require(obs["tutorial"] == "level_1_refresh_peashooter", "Unexpected tutorial transition")
        packet = obs["seed_packets"][action["slot"]]
        require(packet["cooldown_ticks"] == cooldown and packet["active"] is (cooldown == 0)
                and packet["cost_sun"] == 100 and packet["seed"] == "peashooter",
                f"Wrong card refresh state: {packet!r}, expected {cooldown} remaining")
        require(query(obs)["actions"] == [WAIT] + [
            {"type": "collect_sun", "id": sun["id"]} for sun in obs["collectible_sun"]
        ], "Cannot afford another plant at 50 sun")
        for sun in obs["collectible_sun"]:
            require(sun["value_sun"] == 25, "Wrong sky sun value")
        return plant["id"]

    ready(game, args.startup_timeout)
    for command in ("step", "get_legal_actions"):
        game.send(command, command, args=step_args({"episode_id": "ep1", "revision": 0}, WAIT, 1)
                  if command == "step" else {})
        expect_error(game, command, "WRONG_STATE", args.response_timeout)
    initial = reset()
    actions = query(initial)["actions"]
    targets = [{"type": "plant", "slot": 0, "row": 2, "col": col} for col in range(9)]
    require(actions == [WAIT] + targets, f"Wrong first-time Adventure targets: {actions!r}")
    if eof:
        step(initial, actions[-1], 3)
        game.process.stdin.close()
        game.expect_exit(0)
        return

    require(frozen(initial) == actions, "Initial actions changed")
    plant, other = actions[1], actions[2]
    valid = step_args(initial, plant, 1)
    reject(initial, {"extra": True}, command="get_legal_actions")
    for bad in (b'{"type":"wait","type":"wait"}', b'NaN', b'Infinity', b'1e999'):
        reject(initial, b'{"version":1,"id":"bad","command":"step","args":{"action":'
               + bad + b'}}\n', "BAD_JSON")
    for key in valid:
        reject(initial, {k: v for k, v in valid.items() if k != key})
    for key in plant:
        reject(initial, {**valid, "action": {k: v for k, v in plant.items() if k != key}})
    for value in (False, True, 1.0, 0, -1, 1001, "1", None, 2**64 - 1):
        reject(initial, {**valid, "n_ticks": value})
    for value in (False, 0.0, -1, "0", None, 2**64 - 1):
        reject(initial, {**valid, "revision": value})
    for value in (None, "", 1):
        reject(initial, {**valid, "episode_id": value})
    reject(initial, {**valid, "extra": 1})
    for action in (None, [], {}, {"type": True}, {"type": "collect_sun"}, {"type": "shovel"},
                   {"type": "select_seeds"}, {**WAIT, "slot": 0}, {**plant, "extra": 1}):
        reject(initial, {**valid, "action": action})
    for key in ("slot", "row", "col"):
        for value in (False, 0.0, "0", None, 2**32, 2**64 - 1):
            reject(initial, {**valid, "action": {**plant, key: value}})
    for field, value, reason in (("slot", -1, "invalid_slot"), ("slot", 1, "invalid_slot"),
                                 ("row", -1, "invalid_target"), ("row", 5, "invalid_target"),
                                 ("col", -1, "invalid_target"), ("col", 9, "invalid_target"),
                                 ("row", 1, "terrain")):
        reject(initial, {**valid, "action": {**plant, field: value}}, "ILLEGAL_ACTION", reason)
    print("PASS legal query, idle freeze, strict arguments, native terrain and error atomicity")

    current = step(initial, plant, 1)
    plant_id = check_plant(current, plant, 750)
    check_hello(call("hello"), "playing")
    reject(current, step_args(initial, WAIT, 1), "STALE_STATE")
    # Cooling and insufficient sun coexist here. Do not impose a priority.
    reject(current, step_args(current, other, 1), "ILLEGAL_ACTION", ("cooldown", "insufficient_sun"))

    def wait(ticks):
        nonlocal current
        current = step(current, WAIT, ticks)
        elapsed = current["tick"] - initial["tick"]
        check_plant(current, plant, max(0, 751 - elapsed), plant_id)

    wait(17)
    wait(381)
    require(not current["collectible_sun"], "A sky sun appeared before the native countdown")
    wait(1)
    require(len(current["collectible_sun"]) == 1, "Expected the first natural sky sun")
    sun = current["collectible_sun"][0]
    wait(10)
    falling = current["collectible_sun"][0]
    require(falling["id"] == sun["id"] and falling["x_px"] == sun["x_px"]
            and falling["y_px"] > sun["y_px"], "Sky sun did not move with a stable ID")
    wait(340)  # At refreshTime the card is still inactive for one more tick.
    wait(1)
    reject(current, step_args(current, other, 1), "ILLEGAL_ACTION", "insufficient_sun")
    wait(440)  # First sun has reached even the farthest possible landing point.
    landed = [item for item in current["collectible_sun"] if item["id"] == sun["id"]]
    require(len(landed) == 1 and 300 <= landed[0]["y_px"] <= 549, "Missing grounded sky sun")
    wait(12)
    require(landed[0] in current["collectible_sun"], "Grounded sun moved or disappeared early")
    wait(1000)
    wait(1000)
    require(all(item["id"] != sun["id"] for item in current["collectible_sun"]),
            "Expired sun still visible or its ID was reused")
    frozen(current)
    print("PASS native plant, debit, occupancy, stable IDs, cooldown, falling/grounded/expired sun, 1000 ticks")

    fresh = reset()
    require(fresh["episode_id"] != current["episode_id"], "Reset reused an episode")
    reject(fresh, step_args(initial, WAIT, 1), "STALE_STATE")  # Both revisions are zero.
    last_target = query(fresh)["actions"][-1]
    mixed = step(fresh, last_target, 410)
    check_plant(mixed, last_target, 341)
    require(mixed["collectible_sun"], "Missing sky sun before reset during cooldown")
    clean = reset()
    require(clean["episode_id"] not in (mixed["episode_id"], initial["episode_id"])
            and query(clean)["actions"] == actions, "Reset did not restore the fixture")
    reject(clean, step_args(fresh, WAIT, 1), "STALE_STATE")
    resumed = step(clean, WAIT, 19)
    require(resumed["sun"] == initial["sun"] and not resumed["plants"]
            and query(resumed)["actions"] == actions, "Cannot continue after stale request")
    require(call("close")["closing"] is True, "Close was not acknowledged")
    game.expect_exit(0)
    print("PASS single commit across 410 ticks, reset with live entities, stale episode/revision, close")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--startup-timeout", type=float, default=90)
    parser.add_argument("--step-timeout", type=float, default=90)
    parser.add_argument("--response-timeout", type=float, default=5)
    parser.add_argument("--exit-timeout", type=float, default=10)
    args = parser.parse_args()
    try:
        for eof in (False, True):
            with tempfile.TemporaryDirectory(prefix="pvz-ai-plant-") as directory:
                with Game(args.executable.resolve(), args.resources.resolve(),
                          Path(directory), args.exit_timeout) as game:
                    exercise(game, args, eof)
            require(not Path(directory).exists(), "Session cleanup failed")
        print("PASS EOF after plant, protocol-only stdout, exit 0 and temporary directory cleanup")
        return 0
    except (SmokeFailure, OSError, subprocess.TimeoutExpired, KeyError, TypeError, IndexError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
