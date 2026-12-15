"""macOS Codex CLI backend. New ChatGPT-only, project-blind process per request."""

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
from tempfile import TemporaryDirectory
import time

from .llm_backend import BackendError, strict_json
from .transport import ProtocolError


PROJECT = Path(__file__).resolve().parents[3]
MODEL = "gpt-6.2-sol"
EFFORT = "low"
VERSION = "0.177.4"
DISABLE = ("shell_tool", "unified_exec", "view_image", "apps", "plugins", "hooks", "memories",
           "browser_use", "computer_use", "image_generation", "multi_agent", "multi_agent_v2",
           "unbounded_connection_retries")
SETTINGS = (
    'forced_login_method="chatgpt"', 'model_provider="openai"', f'model_reasoning_effort="{EFFORT}"',
    'web_search="disabled"', 'history.persistence="none"', 'project_doc_max_bytes=0',
    'skills.include_instructions=false', 'skills.bundled.enabled=false', 'hide_agent_reasoning=true',
    'developer_instructions="Use only the supplied snapshot. Do not use tools, files, or external data. Return only the requested JSON."',
)


def environment():
    # No API keys, provider endpoints, parent thread IDs, shell startup variables or remote server.
    return {k: os.environ[k] for k in ("HOME", "CODEX_HOME", "LANG", "TMPDIR", "PATH") if k in os.environ}


def isolated(argv):
    # A CLI read-only workspace still permits reads. Deny the checkout at the OS level as well.
    if not Path("/usr/bin/sandbox-exec").is_file():
        raise BackendError("isolation_unavailable")
    home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
    profile = """(version 1)
    (allow default)
    (deny process-exec (require-not (literal (param "BINARY"))))
    (deny file-read* file-write* (subpath (param "PROJECT"))
          (subpath (param "SESSIONS")) (subpath (param "ARCHIVE"))
          (subpath (param "MEMORIES")) (literal (param "HISTORY")))"""
    return ["/usr/bin/sandbox-exec", "-D", f"PROJECT={PROJECT}",
            "-D", f"BINARY={Path(argv[0]).resolve()}", "-D", f"SESSIONS={home / 'sessions'}",
            "-D", f"ARCHIVE={home / 'archived_sessions'}", "-D", f"MEMORIES={home / 'memories'}",
            "-D", f"HISTORY={home / 'history.jsonl'}", "-p", profile, *argv]


def schema(inputs):
    if inputs.get("planning"):
        raise BackendError("unsupported_planning")
    integer = {"type": "integer"}
    if inputs.get("single_fact"):
        fields = {"answer": integer}
    else:
        fields = {"choice": dict(integer, minimum=0, maximum=inputs["choice_count"] - 1),
                  "n_ticks": dict(integer, minimum=inputs["min_ticks"], maximum=inputs["max_ticks"])}
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def command(executable, output_schema):
    args = [executable, "--no-daemon", "-a", "never", "exec", "--ignore-user-config", "--ephemeral",
            "--skip-git-repo-check", "--sandbox", "read-only", "--model", MODEL,
            "--json", "--color", "never", "--output-schema", str(output_schema)]
    for option in SETTINGS:
        args.extend(("-c", option))
    for feature in DISABLE:
        args.extend(("--disable", feature))
    return isolated([*args, "-"])


def run(argv, folder, timeout, payload=b""):
    if timeout <= 0:
        raise BackendError("api_timeout")
    try:
        proc = subprocess.Popen(argv, cwd=folder, env=environment(), start_new_session=True,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(payload, timeout=timeout)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            raise
        return proc.returncode, out, err
    except subprocess.TimeoutExpired:
        raise BackendError("api_timeout") from None
    except OSError:
        raise BackendError("cli_launch") from None


def login(executable, folder, timeout):
    status, out, err = run([executable, "login", "status"], folder, timeout)
    if status or b"Logged in using ChatGPT" not in (out + b"\n" + err).splitlines():
        raise BackendError("chatgpt_login_required")


def classify(message):
    # Diagnostics can contain identifiers, paths or credentials. Return only fixed codes.
    text = message.lower()
    for code, patterns in (
        ("quota", ("quota", "usage limit", "credits", "insufficient balance")),
        ("rate_limited", ("rate limit", "429", "too many requests")),
        ("authentication", ("401", "unauthorized", "log in", "login", "authentication", "refresh token")),
        ("model_unavailable", ("model_not_found", "model is not supported", "model is not available",
                               "not supported when using", "does not have access to model")),
        ("permission", ("403", "forbidden", "permission denied", "operation not permitted", "access denied")),
        ("context_limit", ("context length", "context window", "context_length_exceeded")),
        ("schema_rejected", ("invalid schema", "invalid_json_schema", "response_format")),
        ("cli_config", ("unexpected argument", "unknown feature", "error loading config", "invalid value")),
        ("api_transport", ("connection", "reconnecting", "network", "dns", "stream disconnected")),
    ):
        if any(pattern in text for pattern in patterns):
            return code
    return "cli_error"


def decode(status, stdout, stderr, spec):
    if len(stdout) > 1024 * 1024:
        raise BackendError("api_response_size")
    try:
        events = [strict_json(line.decode()) for line in stdout.splitlines() if line.strip()]
    except (ValueError, ProtocolError, RecursionError):
        events = []
    if not all(isinstance(e, dict) for e in events):
        raise BackendError("cli_events")
    failures = [e for e in events if e.get("type") in ("error", "turn.failed")]
    if status or failures:
        raise BackendError(classify(json.dumps(failures) + " " + stderr.decode(errors="ignore")))
    threads, outputs, turns = [], [], []
    for event in events:
        kind = event.get("type")
        if kind == "thread.started":
            threads.append(event.get("thread_id"))
        elif kind in ("item.started", "item.updated", "item.completed"):
            item = event.get("item")
            if not isinstance(item, dict) or item.get("type") not in ("agent_message", "reasoning"):
                raise BackendError("unexpected_tool")
            if kind == "item.completed" and item["type"] == "agent_message":
                outputs.append(item.get("text"))
        elif kind == "turn.completed":
            turns.append(event)
        elif kind != "turn.started":
            raise BackendError("cli_events")
    if (len(threads) != 1 or not isinstance(threads[0], str) or not threads[0] or len(turns) != 1
            or len(outputs) != 1 or not isinstance(outputs[0], str)):
        raise BackendError("cli_events")
    try:
        answer = strict_json(outputs[0])
    except (ValueError, ProtocolError, RecursionError):
        raise BackendError("invalid_json") from None
    if not isinstance(answer, dict) or set(answer) != set(spec["required"]):
        raise BackendError("invalid_shape")
    for name, value in answer.items():
        bounds = spec["properties"][name]
        if type(value) is not int or not bounds.get("minimum", value) <= value <= bounds.get("maximum", value):
            raise BackendError("invalid_" + name)
    raw = turns[0].get("usage")
    usage = {k: v for k, v in raw.items() if k in ("input_tokens", "cached_input_tokens", "output_tokens",
             "reasoning_output_tokens", "total_tokens") and type(v) is int and v >= 0} if isinstance(raw, dict) else {}
    return dict(output=json.dumps(answer), usage=usage or None, budget=None,
                session_hash=sha256(threads[0].encode()).hexdigest())


@dataclass(frozen=True)
class CodexCLI:
    timeout_seconds: float = 45

    @property
    def config(self):
        return dict(backend="codex_cli", model=MODEL, reasoning_effort=EFFORT, version=VERSION,
                    login="chatgpt", timeout_seconds=self.timeout_seconds, temperature=None,
                    max_output_tokens=None)

    def generate(self, inputs):
        deadline = time.monotonic() + self.timeout_seconds
        executable = shutil.which("codex")
        if not executable:
            raise BackendError("cli_missing")
        spec = schema(inputs)
        with TemporaryDirectory(prefix="snapshot-") as folder:
            if PROJECT in Path(folder).resolve().parents:
                raise BackendError("isolation_unavailable")
            status, out, _ = run([executable, "--version"], folder, deadline - time.monotonic())
            if status or out.strip() != f"codex-cli {VERSION}".encode():
                raise BackendError("cli_version")
            login(executable, folder, deadline - time.monotonic())
            path = Path(folder) / "response.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            payload = (inputs["instructions"] + "\n\n" + inputs["prompt"]).encode()
            result = run(command(executable, path), folder, deadline - time.monotonic(), payload)
            return decode(*result, spec)
