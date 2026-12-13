#!/usr/bin/env python3
"""Exercise the real PvZ Portable AI subprocess using only the standard library."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from pvz_ai.transport import Game, ProtocolError as SmokeFailure, require, same_json
from pvz_ai.protocol import check_hello


def ready(game, timeout):
    game.send("hello", "hello")
    response = game.receive("hello", timeout)
    require(response["ok"], f"Handshake failed: {response!r}")
    result = response["result"]
    check_hello(result, "ready")
    return result


def expect_error(game, request_id, code, timeout, *, fatal=False):
    response = game.receive(request_id, timeout)
    require(not response["ok"] and response["error"].get("code") == code
            and response["error"].get("fatal") is fatal,
            f"Expected {code}, received {response!r}")
    return response["error"]["details"]


def checks(args, executable, resources):
    with tempfile.TemporaryDirectory(prefix="pvz-ai-") as directory:
        saves = Path(directory)
        with Game(executable, resources, saves, args.exit_timeout) as game:
            game.send_raw(b'{"broken":\n')
            expect_error(game, None, "BAD_JSON", args.response_timeout)
            game.send_raw(b'{"version":1,"id":"a","id":"b","command":"hello","args":{}}\n')
            expect_error(game, None, "BAD_JSON", args.response_timeout)
            game.send("hello", "unsupported-version", version=2)
            expect_error(game, "unsupported-version", "UNSUPPORTED_VERSION", args.response_timeout)
            game.send("close", "before-hello")
            expect_error(game, "before-hello", "WRONG_STATE", args.response_timeout)
            ready(game, args.startup_timeout)
            for command in ("save_checkpoint", "load_checkpoint"):
                game.send(command, command)
                expect_error(game, command, "UNSUPPORTED_COMMAND", args.response_timeout)
            game.process.stdin.close()
            game.expect_exit(0)
        print("PASS malformed JSON, duplicate keys, version, command gating, and stdin EOF")

    with tempfile.TemporaryDirectory(prefix="pvz-ai-") as directory, \
            tempfile.TemporaryDirectory(prefix="pvz-ai-overlap-") as copied:
        saves = Path(directory)
        temporary_assets = Path(copied) / "assets"
        shutil.copytree(resources, temporary_assets)
        nested = temporary_assets / "session"
        nested.mkdir(mode=0o700)
        invalid_paths = [
            (saves / "no-resources", saves),
            (temporary_assets, saves / "no-saves"),
            (temporary_assets, temporary_assets),
            (temporary_assets, nested),
        ]
        for resource_path, save_path in invalid_paths:
            with Game(executable, resource_path, save_path, args.exit_timeout) as game:
                game.send("hello", "bad-path")
                expect_error(game, "bad-path", "STARTUP_FAILED", args.startup_timeout, fatal=True)
                game.expect_exit(1)
        require(not any(saves.iterdir()), "Invalid startup wrote into the session directory")
        require(not any(nested.iterdir()), "Invalid startup wrote into the resource copy")
        alias = saves / "alias"
        with tempfile.TemporaryDirectory(prefix="pvz-ai-") as target:
            alias.symlink_to(target, target_is_directory=True)
            with Game(executable, temporary_assets, alias, args.exit_timeout) as game:
                game.send("hello", "symlink-save")
                expect_error(game, "symlink-save", "STARTUP_FAILED", args.startup_timeout, fatal=True)
                game.expect_exit(1)
            require(not any(Path(target).iterdir()), "Invalid startup wrote through the save symlink")
        print("PASS missing resource/save paths, overlapping roots, and symlink save path")

    with tempfile.TemporaryDirectory(prefix="pvz-ai-bad-assets-") as assets_directory:
        bad_assets = Path(assets_directory)
        (bad_assets / "properties").mkdir()
        (bad_assets / "main.pak").write_bytes(b"INVALID!")
        with tempfile.TemporaryDirectory(prefix="pvz-ai-") as directory:
            with Game(executable, bad_assets, Path(directory), args.exit_timeout) as game:
                game.send("hello", "bad-pak")
                expect_error(game, "bad-pak", "STARTUP_FAILED", args.startup_timeout, fatal=True)
                game.expect_exit(1)
        print("PASS engine rejects an invalid resource archive")

    with tempfile.TemporaryDirectory(prefix="pvz-ai-") as directory:
        with Game(executable, resources, Path(directory), args.exit_timeout) as game:
            game.send_raw(b" " * (64 * 1024 + 1))
            expect_error(game, None, "FRAME_TOO_LARGE", args.response_timeout, fatal=True)
            game.expect_exit(1)
        print("PASS oversized frame fails and exits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--startup-timeout", type=float, default=90)
    parser.add_argument("--response-timeout", type=float, default=5)
    parser.add_argument("--exit-timeout", type=float, default=10)
    parser.add_argument("--checks", action="store_true", help="Also test protocol and startup failures")
    args = parser.parse_args()
    executable = args.executable.resolve()
    resources = args.resources.resolve()
    try:
        with tempfile.TemporaryDirectory(prefix="pvz-ai-") as directory:
            with Game(executable, resources, Path(directory), args.exit_timeout) as game:
                result = ready(game, args.startup_timeout)
                game.send("close", "close")
                response = game.receive("close", args.response_timeout)
                require(response["ok"] and response["result"].get("closing") is True,
                        f"Close failed: {response!r}")
                game.expect_exit(0)
        require(not Path(directory).exists(), "The temporary session was not removed")
        print(f"PASS hello → close ({result['engine_version']}, {result['engine_build']})")
        if args.checks:
            checks(args, executable, resources)
        return 0
    except (SmokeFailure, OSError, subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
