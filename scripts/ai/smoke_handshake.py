#!/usr/bin/env python3
"""Exercise the real PvZ Portable AI subprocess using only the standard library."""

import argparse
import json
import math
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import tempfile
import threading
import time


class SmokeFailure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise SmokeFailure(message)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON response key")
    return result


def finite_number(token):
    value = float(token)
    require(math.isfinite(value), "Non-finite JSON response number")
    return value


def same_json(actual, expected):
    # Python's ordinary equality treats true, 1 and 1.0 as interchangeable.
    return json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
        expected, sort_keys=True, allow_nan=False)


class Game:
    def __init__(self, executable, resources, saves, exit_timeout):
        self.exit_timeout = exit_timeout
        self.process = subprocess.Popen(
            [str(executable), "-ai-env", f"-resdir={resources}", f"-savedir={saves}"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        self.pending = bytearray()
        self.diagnostics = bytearray()
        self.stderr_reader = threading.Thread(target=self.drain_stderr, daemon=True)
        self.stderr_reader.start()

    def drain_stderr(self):
        for chunk in iter(lambda: self.process.stderr.read(4096), b""):
            self.diagnostics.extend(chunk)
            del self.diagnostics[:-16384]

    def __enter__(self):
        return self

    def __exit__(self, error_type, _error, _traceback):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=self.exit_timeout)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.stderr_reader.join(timeout=self.exit_timeout)
        if error_type and self.diagnostics:
            print(self.diagnostics.decode(errors="replace"), file=sys.stderr)
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            pipe.close()

    def send(self, command, request_id, *, version=1, args=None):
        request = {"version": version, "id": request_id, "command": command,
                   "args": {} if args is None else args}
        self.send_raw(json.dumps(request, allow_nan=False).encode() + b"\n")

    def send_raw(self, frame):
        pending = memoryview(frame)
        while pending:
            written = self.process.stdin.write(pending)
            require(written, "Unable to write the request")
            pending = pending[written:]

    def receive(self, request_id, timeout):
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            while b"\n" not in self.pending:
                if not selector.select(max(0, deadline - time.monotonic())):
                    raise TimeoutError(f"Timed out waiting for response {request_id!r}")
                chunk = os.read(self.process.stdout.fileno(), 4096)
                if not chunk:
                    raise ConnectionError(f"Unexpected stdout EOF waiting for {request_id!r}")
                self.pending.extend(chunk)
                require(len(self.pending) <= 4 * 1024 * 1024 + 1, "Response exceeds 4 MiB")
        line, _, self.pending = self.pending.partition(b"\n")
        require(len(line) <= 4 * 1024 * 1024, "Response exceeds 4 MiB")
        try:
            response = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object,
                                  parse_constant=finite_number, parse_float=finite_number)
        except (UnicodeError, ValueError) as error:
            raise SmokeFailure(f"Non-protocol stdout: {line[:200]!r}") from error
        require(isinstance(response, dict), f"Invalid response: {response!r}")
        require(type(response.get("version")) is int and response["version"] == 1
                and "id" in response and response["id"] == request_id
                and type(response.get("ok")) is bool, f"Invalid envelope: {response!r}")
        payload_key = "result" if response["ok"] else "error"
        require(isinstance(response.get(payload_key), dict)
                and ("error" if response["ok"] else "result") not in response,
                f"Invalid payload: {response!r}")
        if not response["ok"]:
            error = response["error"]
            require(isinstance(error.get("code"), str) and isinstance(error.get("message"), str)
                    and type(error.get("fatal")) is bool and isinstance(error.get("details"), dict),
                    f"Invalid error: {error!r}")
        return response

    def expect_exit(self, code):
        actual = self.process.wait(timeout=self.exit_timeout)
        require(actual == code, f"Expected exit code {code}, got {actual}")
        require(not self.pending and not self.process.stdout.read(1),
                "Unexpected stdout after the last protocol response")


def ready(game, timeout):
    game.send("hello", "hello")
    response = game.receive("hello", timeout)
    require(response["ok"], f"Handshake failed: {response!r}")
    result = response["result"]
    check_hello(result, "ready")
    return result


def check_hello(result, state):
    for key in ("engine_version", "engine_build"):
        require(isinstance(result.get(key), str) and result[key], f"Missing {key}")
    require(result.get("state") == state and result.get("modes") == ["adventure"]
            and result.get("capabilities") == ["reset", "observe", "get_legal_actions", "step"]
            and result.get("step_actions") == ["plant", "wait", "collect_sun"]
            and type(result.get("max_step_ticks")) is int and result["max_step_ticks"] == 1000,
            f"Unexpected handshake capabilities: {result!r}")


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
