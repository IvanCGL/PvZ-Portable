"""One isolated SDL subprocess. Raw frames are also used by the protocol smokes."""

import json
import math
import os
import selectors
import subprocess
import sys
import threading
import time


class ProtocolError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ProtocolError(message)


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
    def __init__(self, executable, resources, saves, exit_timeout, observer=None):
        child = os.environ.copy()
        for key in ("PVZ_OBSERVER_FILE", "PVZ_OBSERVER_RUN"):
            child.pop(key, None)
        if observer:
            child.update(PVZ_OBSERVER_FILE=str(observer[0]), PVZ_OBSERVER_RUN=observer[1])
        self.exit_timeout = exit_timeout
        self.process = subprocess.Popen(
            [str(executable), "-ai-env", f"-resdir={resources}", f"-savedir={saves}"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0, env=child,
        )
        os.set_blocking(self.process.stdin.fileno(), False)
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
        self.dispose(error_type is not None)

    def dispose(self, log_errors=False):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=self.exit_timeout)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.stderr_reader.join(timeout=self.exit_timeout)
        if log_errors and self.diagnostics:
            print(self.diagnostics.decode(errors="replace"), file=sys.stderr)
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            pipe.close()

    def send(self, command, request_id, *, version=1, args=None, timeout=5):
        request = {"version": version, "id": request_id, "command": command,
                   "args": {} if args is None else args}
        frame = json.dumps(request, allow_nan=False).encode()
        require(len(frame) <= 64 * 1024, "Request exceeds 64 KiB")
        self.send_raw(frame + b"\n", timeout)

    def send_raw(self, frame, timeout=5):
        deadline = time.monotonic() + timeout
        pending = memoryview(frame)
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdin, selectors.EVENT_WRITE)
            while pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise TimeoutError("Timed out writing the request")
                written = self.process.stdin.write(pending)
                if written is None:  # Nonblocking pipe temporarily full
                    continue
                require(written > 0, "Unable to write the request")
                pending = pending[written:]

    def receive(self, request_id, timeout):
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            while b"\n" not in self.pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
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
            raise ProtocolError(f"Non-protocol stdout: {line[:200]!r}") from error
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
