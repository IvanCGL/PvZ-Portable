#!/usr/bin/env python3
"""Verify Adventure 1-1 reset/observe against the real, isolated SDL process."""

import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time

from smoke_handshake import Game, SmokeFailure, check_hello, expect_error, ready, require, same_json


FIXTURE = {"mode": "adventure", "fixture": "adventure_smoke", "level": 1}


def success(game, command, request_id, timeout, args=None):
    game.send(command, request_id, args=args)
    response = game.receive(request_id, timeout)
    require(response["ok"], f"{command} failed: {response!r}")
    result = response["result"]
    if command in ("reset", "step", "observe"):
        check_types(result["observation"])
    return result


def check_types(obs):
    def integers(obj, *fields):
        require(all(type(obj[key]) is int for key in fields), f"Expected integer fields {fields}")

    integers(obs, "tick", "revision", "adventure_level")
    integers(obs["board"], "rows", "cols")
    integers(obs["sun"], "balance", "pending")
    integers(obs["wave"], "spawned", "total")
    require(isinstance(obs["episode_id"], str) and obs["episode_id"]
            and isinstance(obs["tutorial"], str) and type(obs["terminal"]["done"]) is bool,
            "Invalid episode, tutorial or terminal field")
    for key in ("plants", "seed_packets", "collectible_sun", "mowers", "zombies"):
        require(isinstance(obs[key], list), f"Expected array for {key}")
    for packet in obs["seed_packets"]:
        integers(packet, "slot", "cost_sun", "cooldown_ticks")
        require(type(packet["active"]) is bool, "Expected boolean active")
    for key in ("plants", "collectible_sun", "mowers", "zombies"):
        ids = [entity["id"] for entity in obs[key]]
        require(all(isinstance(item, str) and item for item in ids) and ids == sorted(set(ids)),
                f"Invalid or unordered {key} IDs")
        for entity in obs[key]:
            if key == "plants":
                integers(entity, "row", "col", "hp")
                require(type(entity["asleep"]) is bool, "Expected boolean asleep")
            else:
                integers(entity, "value_sun" if key == "collectible_sun" else "row")
                if key == "zombies":
                    integers(entity["health"], "body", "helmet", "shield", "flying")
                    require(isinstance(entity["state"], str) and isinstance(entity["type"], str),
                            "Expected zombie state and type strings")
                require(all(type(entity[k]) in (int, float) for k in ("x_px", "y_px")),
                        "Expected numeric pixel coordinates")


def check_initial(observation):
    required = {"episode_id", "revision", "mode", "phase", "tick", "adventure_level",
                "survival_stage", "board", "sun", "plants", "zombies", "seed_packets",
                "collectible_sun", "mowers", "wave", "terminal", "seed_selection", "tutorial"}
    require(required <= observation.keys(), "Missing observation fields")
    require(isinstance(observation["episode_id"], str) and observation["episode_id"], "Missing episode")
    require(type(observation["tick"]) is int and 0 < observation["tick"] <= 3000, "Invalid intro ticks")
    require(observation["revision"] == 0 and observation["mode"] == "adventure"
            and observation["phase"] == "playing" and observation["adventure_level"] == 1
            and observation["survival_stage"] is None, "Wrong initial lifecycle")
    require(observation["tutorial"] == "level_1_pick_up_peashooter", "Tutorial is not initialized")
    require(observation["sun"] == {"balance": 150, "pending": 0}, "Wrong native initial sun")
    require(observation["seed_packets"] == [{"slot": 0, "seed": "peashooter", "imitates": None,
             "cost_sun": 100, "cooldown_ticks": 0, "active": True}], "Wrong native Peashooter card")
    board = observation["board"]
    require((board["rows"], board["cols"]) == (5, 9), "Wrong display grid")
    expected_terrain = [["grass" if row == 2 else "blocked"] * 9 for row in range(5)]
    require(board["terrain"] == expected_terrain, "Only the middle tutorial row may be grass")
    empty_cell = {"base": None, "main": None, "armor": None, "overlay": None}
    require(board["occupancy"] == [[empty_cell] * 9 for _ in range(5)], "Unexpected occupancy")
    require(board["features"] == [] and observation["plants"] == []
            and observation["zombies"] == [] and observation["collectible_sun"] == [],
            "Unexpected initial entities or leaked street preview zombies")
    require(observation["terminal"] == {"done": False, "outcome": None}
            and observation["seed_selection"] is None, "Unexpected terminal/selection state")
    wave = observation["wave"]
    require(wave["spawned"] == 0 and type(wave["total"]) is int and wave["total"] > 0
            and wave["flags_completed"] is None, "Wrong Adventure wave progress")
    mowers = observation["mowers"]
    require(len(mowers) == 1 and mowers[0]["row"] == 2 and mowers[0]["type"] == "lawn"
            and mowers[0]["state"] == "available", "Wrong initial mower")


def run(args):
    executable, resources = args.executable.resolve(), args.resources.resolve()
    with tempfile.TemporaryDirectory(prefix="pvz-ai-reset-") as directory:
        with Game(executable, resources, Path(directory), args.exit_timeout) as game:
            game.send("observe", "before-hello")
            expect_error(game, "before-hello", "WRONG_STATE", args.response_timeout)
            ready(game, args.startup_timeout)
            game.send("observe", "before-reset")
            expect_error(game, "before-reset", "WRONG_STATE", args.response_timeout)
            game.send("reset", "invalid-in-ready", args={**FIXTURE, "seed": None})
            expect_error(game, "invalid-in-ready", "INVALID_ARGUMENT", args.response_timeout)
            game.send("observe", "still-ready")
            expect_error(game, "still-ready", "WRONG_STATE", args.response_timeout)

            result = success(game, "reset", "reset-1", args.reset_timeout, FIXTURE)
            require("seed" in result and result["seed"] is None, "Reset must not claim seed control")
            initial = result["observation"]
            check_initial(initial)
            first = success(game, "observe", "observe-1", args.response_timeout)["observation"]
            require(same_json(first, initial), "Observe mutated the reset snapshot")
            time.sleep(1.5)
            second = success(game, "observe", "observe-2", args.response_timeout)["observation"]
            require(same_json(second, first), "Idle simulation, tick, revision, or entity IDs changed")
            hello = success(game, "hello", "hello-playing", args.response_timeout)
            check_hello(hello, "playing")

            invalid_args = [
                {}, {"mode": "adventure", "fixture": "adventure_smoke"},
                {**FIXTURE, "level": 2}, {**FIXTURE, "level": True}, {**FIXTURE, "level": 1.0},
                {**FIXTURE, "level": "1"}, {**FIXTURE, "fixture": "missing"},
                {**FIXTURE, "mode": "pool_survival_normal"}, {**FIXTURE, "mode": None},
                {**FIXTURE, "seed": None}, {**FIXTURE, "seed": 0}, {**FIXTURE, "extra": 1},
            ]
            for index, invalid in enumerate(invalid_args):
                request_id = f"invalid-{index}"
                game.send("reset", request_id, args=invalid)
                expect_error(game, request_id, "INVALID_ARGUMENT", args.response_timeout)
                current = success(game, "observe", f"unchanged-{index}", args.response_timeout)["observation"]
                require(same_json(current, initial), f"Invalid reset changed state: {invalid!r}")
            game.send("observe", "invalid-observe", args={"extra": 1})
            expect_error(game, "invalid-observe", "INVALID_ARGUMENT", args.response_timeout)
            game.send_raw((json.dumps({"version": 1, "id": "extra-envelope", "command": "reset",
                                      "args": FIXTURE, "extra": True}) + "\n").encode())
            expect_error(game, "extra-envelope", "INVALID_ARGUMENT", args.response_timeout)
            for command in ("save_checkpoint", "load_checkpoint"):
                game.send(command, command)
                expect_error(game, command, "UNSUPPORTED_COMMAND", args.response_timeout)
            require(same_json(success(game, "observe", "after-errors", args.response_timeout)["observation"], initial),
                    "Rejected commands changed state")

            result = success(game, "reset", "reset-2", args.reset_timeout, FIXTURE)
            require(result.get("seed", "missing") is None, "Second reset claimed seed control")
            fresh = result["observation"]
            check_initial(fresh)
            require(fresh["episode_id"] != initial["episode_id"], "Reset reused an episode ID")
            require(same_json(success(game, "observe", "observe-fresh", args.response_timeout)["observation"], fresh),
                    "Fresh episode changed without a step")
            closing = success(game, "close", "close", args.response_timeout)
            require(closing.get("closing") is True, "Missing final close acknowledgement")
            game.expect_exit(0)
        require(set(p.name for p in (Path(directory) / "userdata").iterdir()), "Session did not own profile data")
    require(not Path(directory).exists(), "Temporary session survived cleanup")
    print(f"PASS real reset/observe, frozen 1.5s, invalid requests, repeated reset, close; "
          f"intro ticks={initial['tick']}/{fresh['tick']}, sun=150, Peashooter=100")


def failure_checks(args):
    # Exercise a real failure after hello and after Board creation, using a private
    # archive copy. PakInterface.cpp documents this XOR-encoded v0 archive layout.
    executable, resources = args.executable.resolve(), args.resources.resolve()
    with tempfile.TemporaryDirectory(prefix="pvz-ai-bad-intro-") as directory:
        copied = Path(directory) / "assets"
        shutil.copytree(resources, copied)
        archive = copied / "main.pak"
        xor_table = bytes(value ^ 0xF7 for value in range(256))
        data = bytearray(archive.read_bytes().translate(xor_table))
        require(struct.unpack_from("<II", data) == (0xBAC04AC0, 0), "Unexpected test archive format")
        position, changed = 8, False
        while not data[position] & 0x80:
            width = data[position + 1]
            name_start = position + 2
            name = data[name_start:name_start + width].decode().replace("\\", "/").lower()
            if name == "images/background1_gameover_mask.png":
                data[name_start] = ord("_")  # Same-length rename, leaving payload offsets intact.
                changed = True
            position = name_start + width + 12
        require(changed, "No delayed Background1 image found in the copied archive")
        archive.write_bytes(data.translate(xor_table))
        with tempfile.TemporaryDirectory(prefix="pvz-ai-reset-") as saves:
            with Game(executable, copied, Path(saves), args.exit_timeout) as game:
                ready(game, args.startup_timeout)
                game.send("reset", "broken-intro", args=FIXTURE)
                expect_error(game, "broken-intro", "ENGINE_ERROR", args.reset_timeout, fatal=True)
                game.expect_exit(1)
            require(not list((Path(saves) / "userdata").glob("game*")), "Partial Board was autosaved")
    print("PASS fatal delayed-resource failure after Board creation, exit 1, no extra stdout")

    with tempfile.TemporaryDirectory(prefix="pvz-ai-reset-") as directory:
        with Game(executable, resources, Path(directory), args.exit_timeout) as game:
            ready(game, args.startup_timeout)
            check_initial(success(game, "reset", "reset-eof", args.reset_timeout, FIXTURE)["observation"])
            game.process.stdin.close()
            game.expect_exit(0)
    print("PASS stdin EOF after reset exits 0 without extra stdout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--startup-timeout", type=float, default=90)
    parser.add_argument("--reset-timeout", type=float, default=90)
    parser.add_argument("--response-timeout", type=float, default=5)
    parser.add_argument("--exit-timeout", type=float, default=10)
    parser.add_argument("--checks", action="store_true", help="Also test delayed-resource failure and EOF after reset")
    args = parser.parse_args()
    try:
        run(args)
        if args.checks:
            failure_checks(args)
        return 0
    except (SmokeFailure, OSError, subprocess.TimeoutExpired, KeyError, TypeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
