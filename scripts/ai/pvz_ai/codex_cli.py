"""macOS Codex CLI backend. New ChatGPT-only, project-blind process per request."""

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
from tempfile import TemporaryDirectory
import time
from typing import Callable, Optional

from .codex_diagnostics import classify, digest, evidence
from .llm_agent import LLMAgent
from .llm_backend import BackendError, strict_json
from .agents import AgentError
from .stage_plan import SCHEMA_VERSION, update_schema, validate_update
from .llm_prompt import MIN_TICKS
from .transport import ProtocolError


PROJECT = Path(__file__).resolve().parents[3]
MODEL = "gpt-6.2-sol"
EFFORT = "low"
MIN_CORE = (0, 177, 0)
MIN_VERSION = ".".join(map(str, MIN_CORE))
VERSION_PATTERN = re.compile(
    r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:-[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?"
    r"(?:\+[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?"
)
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
    elif "seed_ids" in inputs:
        fields = {"seeds": {"type": "array", "items": {"type": "string", "enum": inputs["seed_ids"]},
                            "minItems": 10, "maxItems": 10},
                  "n_ticks": dict(integer, minimum=inputs["min_ticks"], maximum=inputs["max_ticks"])}
    else:
        fields = {"choice": dict(integer, minimum=0, maximum=inputs["choice_count"] - 1),
                  "n_ticks": dict(integer, minimum=inputs["min_ticks"], maximum=inputs["max_ticks"])}
    if "stage_schema_version" in inputs:
        if inputs["stage_schema_version"] != SCHEMA_VERSION or inputs.get("single_fact"):
            raise BackendError("unsupported_planning")
        fields["stage_plan"] = update_schema("seed_ids" in inputs)
        if "journal" in inputs:
            from journal_contract import schema as journal_schema
            fields["journal"] = journal_schema()
            if inputs.get("strategic_review"):
                from strategy_memory import contract
                fields["strategy"] = contract("seed_ids" in inputs)
                if inputs.get("milestone"):
                    fields["milestone"] = {"type":"string"}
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


def usage_of(turn):
    raw = turn.get("usage")
    keys = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")
    if isinstance(raw, dict):
        return {k: v for k, v in raw.items() if k in keys and type(v) is int and v >= 0} or None


class CallTrace:
    """Monotonic offsets in seconds. Only retain observable milestones and sanitized metadata."""

    def __init__(self, timeout, batch_deadline):
        self.start = time.monotonic()
        self.deadline = min(self.start + timeout, batch_deadline)
        self.times = dict(start_monotonic_s=self.start, limit_s=self.deadline - self.start)
        self.usage = self.session_hash = None
        self.location = "prepare"
        self.recent, self.notices = [], []
        self.failure = self.stderr = self.os_error = None
        self.request = {}
        self.process = self.new_process()

    @staticmethod
    def new_process():
        return dict(started=False, natural_exit_observed=False, exit_code=None, signal=None,
                    termination_requested=False, kill_sent=False, termination_reason=None,
                    cleanup_returncode=None)

    def exited(self, code):
        self.process.update(natural_exit_observed=True, exit_code=code if code >= 0 else None,
                            signal=-code if code < 0 else None)
        self.mark("exit")

    def details(self, error=None):
        # A failed turn can carry a generic message following a more useful error.
        # Keep stderr separate. A warning there need not explain a failing turn.
        return dict(version=1, location=self.location, error=error, request=self.request,
                    events=self.recent, notices=self.notices, failure=self.failure,
                    stderr=self.stderr, os_error=self.os_error, process=self.process,
                    response_seen="response" in self.times, turn_failed="turn_failed" in self.times,
                    turn_completed="turn_completed" in self.times)

    def mark(self, name):
        self.times.setdefault(name, round(time.monotonic() - self.start, 6))

    def remaining(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise BackendError("api_timeout")
        return left

    def event(self, line):
        self.location = "cli_event"
        if not line.strip():
            return
        try:
            event = strict_json(line.decode())
        except (ValueError, ProtocolError, RecursionError):
            raise BackendError("cli_events") from None
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise BackendError("cli_events")
        self.mark("first_event")
        kind = event["type"]
        known = ("thread.started", "turn.started", "turn.completed", "turn.failed", "error",
                 "item.started", "item.updated", "item.completed")
        self.recent.append(dict(type=kind if kind in known else "unknown",
                                at_s=round(time.monotonic() - self.start, 6)))
        del self.recent[:-12]
        if kind == "thread.started" and isinstance(event.get("thread_id"), str):
            self.session_hash = sha256(event["thread_id"].encode()).hexdigest()
        elif kind in ("item.started", "item.updated", "item.completed"):
            item = event.get("item")
            if not isinstance(item, dict) or item.get("type") not in ("agent_message", "reasoning"):
                raise BackendError("unexpected_tool")
            if kind == "item.completed" and item["type"] == "agent_message":
                self.mark("response")
                if getattr(self,"capture_message",None):
                    self.capture_message(item.get("text"))
        elif kind == "turn.completed":
            self.mark("turn_completed")
            self.usage = usage_of(event)
        elif kind in ("error", "turn.failed"):
            item = evidence(event)
            from .transport_retry import retry_delay
            delay = retry_delay(event)
            if delay is not None:
                item["retry_after"] = delay
            item.update(event=kind, at_s=self.recent[-1]["at_s"])
            self.notices.append(item)
            del self.notices[:-4]
            # The 0.178.0-alpha.5 JSONL processor also emits error for will_retry
            # notifications and omits that flag. Never launch another request.
            # Only a reconnect notice BEFORE the response can precede success.
            retrying = (kind == "error" and "response" not in self.times
                        and "turn_completed" not in self.times and event.get("will_retry") is not False
                        and item["category"] == "api_transport"
                        and (event.get("will_retry") is True or item["summary"] == "reconnecting"))
            if kind == "turn.failed":
                self.mark("turn_failed")
            if not retrying and (self.failure is None or item["basis"] != "unknown"
                                 and self.failure["basis"] not in ("error_code", "error_type")):
                self.failure = item
        elif kind != "turn.started":
            raise BackendError("cli_events")
        return event


def stream(proc, payload, trace):
    """Drain both pipes while sending stdin. Timestamp complete CLI lines as they arrive."""
    out, err = bytearray(), bytearray()
    offset = 0
    generation = bool(payload)
    trace.location = "stream"
    with selectors.DefaultSelector() as poll:
        poll.register(proc.stdout, selectors.EVENT_READ)
        poll.register(proc.stderr, selectors.EVENT_READ)
        if generation:
            poll.register(proc.stdin, selectors.EVENT_WRITE)
            os.set_blocking(proc.stdin.fileno(), False)
        else:
            proc.stdin.close()
        while poll.get_map():
            trace.location = "stream"
            for key, _ in poll.select(trace.remaining()):
                trace.remaining()
                trace.location = ("stdin" if key.fileobj is proc.stdin else
                                  "stderr" if key.fileobj is proc.stderr else "stdout")
                if key.fileobj is proc.stdin:
                    try:
                        payload = payload[os.write(key.fd, payload):]
                    except BlockingIOError:
                        continue
                    except BrokenPipeError:
                        payload = b""
                    if not payload:
                        poll.unregister(key.fd)
                        proc.stdin.close()
                    continue
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    poll.unregister(key.fd)
                    if generation and key.fileobj is proc.stdout:
                        trace.event(out[offset:])
                    continue
                if key.fileobj is proc.stderr:
                    err.extend(chunk)
                    del err[:-16384]
                    if generation:
                        trace.stderr = stderr_evidence(err)
                    continue
                out.extend(chunk)
                if len(out) > 1024 * 1024:
                    raise BackendError("api_response_size")
                while generation and (end := out.find(b"\n", offset)) >= 0:
                    trace.event(out[offset:end])
                    offset = end + 1
    trace.location = "wait_exit"
    proc.wait(timeout=trace.remaining())
    return bytes(out), bytes(err)


def stderr_evidence(raw):
    text = raw[-16384:].decode(errors="replace")
    # This benign CLI startup warning can occur even on successful invocations.
    lines = [line for line in text.splitlines() if "could not create PATH aliases" not in line]
    if lines:
        detail = evidence({"message": "\n".join(lines)[-8192:]}, "stderr")
        # stderr can contain routine diagnostics even when the CLI succeeds.
        if detail["basis"] == "unknown":
            detail["category"] = "unknown"
        return detail


def run(argv, folder, trace, payload=b""):
    trace.remaining()
    trace.process = trace.new_process()
    trace.location = "launch"
    if payload:
        trace.mark("launch_start")
    try:
        with subprocess.Popen(argv, cwd=folder, env=environment(), start_new_session=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            trace.process["started"] = True
            try:
                if payload:
                    trace.mark("launch_end")
                out, err = stream(proc, payload, trace)
                if payload:
                    trace.exited(proc.returncode)
                return proc.returncode, out, err
            except BaseException as exc:
                timed_out = isinstance(exc, subprocess.TimeoutExpired) or str(exc) in ("api_timeout", "wall_limit")
                if timed_out:
                    trace.mark("timeout")
                status = proc.poll()
                if status is not None:
                    trace.exited(status)
                trace.mark("cleanup_start")
                if status is None or timed_out:
                    reason = str(exc) if isinstance(exc, BackendError) else "interrupted"
                    if isinstance(exc, OSError):
                        reason = "cli_io"
                    if timed_out:
                        reason = "timeout"
                    trace.process.update(termination_requested=True, termination_reason=reason)
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                        trace.process["kill_sent"] = True
                    except ProcessLookupError:
                        pass
                trace.process["cleanup_returncode"] = proc.wait()
                if payload:
                    trace.mark("exit")
                raise
    except subprocess.TimeoutExpired:
        raise BackendError("api_timeout") from None
    except OSError as exc:
        trace.os_error = dict(source=trace.location, errno=exc.errno)
        if isinstance(exc, PermissionError):
            raise BackendError("local_permission") from None
        raise BackendError("cli_launch" if trace.location == "launch" else "cli_io") from None


def login(executable, folder, trace):
    status, out, err = run([executable, "login", "status"], folder, trace)
    trace.mark("login_end")
    if status or b"Logged in using ChatGPT" not in (out + b"\n" + err).splitlines():
        raise BackendError("chatgpt_login_required")


def decode(status, stdout, stderr, spec, *, first_shovel_choice=None, trace=None, journal_sink=None):
    if len(stdout) > 1024 * 1024:
        raise BackendError("api_response_size")
    if trace is None:
        trace = CallTrace(90, float("inf"))
        trace.exited(status)
        trace.stderr = stderr_evidence(stderr)
    # Direct decodes (including offline tests) use exactly the stream validation.
    streamed = "first_event" in trace.times
    outputs, threads, turns = [], [], []
    ordered = True
    for line in stdout.splitlines():
        if not line.strip():
            continue
        event = strict_json(line.decode()) if streamed else trace.event(line)
        kind = event["type"]
        if kind == "thread.started":
            threads.append(event["thread_id"])
        elif kind == "item.completed" and event["item"]["type"] == "agent_message":
            ordered = bool(threads) and not turns
            outputs.append(event["item"].get("text"))
        elif kind == "turn.completed":
            turns.append(event)
    trace.location = "decode"
    if trace.failure or status or (trace.notices and not turns):
        if not trace.failure:
            trace.failure = (trace.notices[-1] if trace.notices else stderr_evidence(stderr))
        trace.location = trace.failure["source"] if trace.failure else "exit"
        code = trace.failure["category"] if trace.failure else "cli_error"
        raise BackendError("cli_error" if code == "unknown" else code, error_details=trace.details())
    if (not ordered or len(threads) != 1 or not threads[0] or len(turns) != 1
            or len(outputs) != 1 or not isinstance(outputs[0], str)):
        raise BackendError("cli_events")
    try:
        answer = strict_json(outputs[0])
    except (ValueError, ProtocolError, RecursionError):
        raise BackendError("invalid_json") from None
    if journal_sink is not None and "journal" in spec["required"] and isinstance(answer,dict):
        from journal_contract import normalize
        answer, issues = normalize(answer)
        journal_sink(issues)
    if "milestone" in spec["required"] and isinstance(answer,dict):
        answer.setdefault("milestone",None)
    if not isinstance(answer, dict) or set(answer) != set(spec["required"]):
        raise BackendError("invalid_shape")
    for name, value in answer.items():
        bounds = spec["properties"][name]
        if name == "milestone":
            continue  # auxiliary text parsed only on confirmed transitions
        if name in ("journal", "strategy"):
            from journal_contract import valid
            if not valid(value, bounds):
                raise BackendError("invalid_" + name)
            continue
        if name == "stage_plan":
            try:
                validate_update(value, "seeds" in answer)
            except AgentError as error:
                raise BackendError(str(error)) from None
            continue
        if bounds["type"] == "array":
            if (not isinstance(value, list) or len(value) != 10 or
                    any(seed not in bounds["items"]["enum"] for seed in value) or
                    len({seed.partition(":")[0] for seed in value}) != 10):
                raise BackendError("invalid_seeds")
            continue
        if type(value) is not int or not bounds.get("minimum", value) <= value <= bounds.get("maximum", value):
            raise BackendError("invalid_" + name)
    # Structured generation supports a single numeric range for n_ticks.
    # Only the appended shovel suffix may use the short end of that range.
    if (first_shovel_choice is not None and answer["choice"] < first_shovel_choice
            and answer["n_ticks"] < MIN_TICKS):
        raise BackendError("invalid_n_ticks")
    return dict(output=json.dumps(answer), usage=usage_of(turns[0]), budget=None,
                session_hash=sha256(threads[0].encode()).hexdigest())


def supported_version(version):
    match = VERSION_PATTERN.fullmatch(version) if isinstance(version, str) and len(version) <= 256 else None
    return bool(match and tuple(map(int, match.groups())) >= MIN_CORE)


@dataclass(frozen=True)
class Runtime:
    executable: str
    version: str


def check_runtime(timeout, deadline):
    """Local operations only. No prompt, session or inference request."""
    trace = CallTrace(min(timeout, 30), deadline)
    executable = shutil.which("codex")
    if not executable:
        raise BackendError("cli_missing")
    executable = os.path.abspath(executable)
    with TemporaryDirectory(prefix="codex-check-") as folder:
        if PROJECT in Path(folder).resolve().parents:
            raise BackendError("isolation_unavailable")
        status, out, _ = run([executable, "--version"], folder, trace)
        raw = out.strip().decode("ascii", errors="replace")
        prefix = "codex-cli "
        version = raw[len(prefix):] if raw.startswith(prefix) else ""
        try:
            if status or not supported_version(version):
                raise BackendError("cli_version")
            login(executable, folder, trace)
            # Parse the actual exec options under the same OS restrictions.
            # Replace the stdin prompt marker with --help. Never send payload.
            path = Path(folder) / "response.json"
            path.write_text(json.dumps(schema({"choice_count": 1, "min_ticks": 100, "max_ticks": 1000})))
            argv = command(executable, path)
            status, out, err = run([*argv[:-1], "--help"], folder, trace)
            help_text = out + err
            if status or not all(k in help_text for k in (b"--output-schema", b"--ephemeral", b"--json",
                                                           b"--sandbox", b"--model", b"--skip-git-repo-check")):
                raise BackendError("cli_options_or_isolation")
        except BackendError as exc:
            # Only expose the parsed version, never raw diagnostic text.
            exc.cli_version = version if len(version) <= 256 and VERSION_PATTERN.fullmatch(version) else None
            raise
    return Runtime(executable, version)


@dataclass
class CodexCLI:
    timeout_seconds: float = 45
    batch_deadline: float = float("inf")
    on_trace: Optional[Callable[[CallTrace], None]] = None

    _runtime: Optional[Runtime] = field(default=None, compare=False, repr=False)

    recover_complete: bool = False
    journal_sink: Optional[Callable] = None
    capture_message: Optional[Callable] = None

    def preflight(self):
        if self._runtime is None:
            self._runtime = check_runtime(self.timeout_seconds, self.batch_deadline)
        return self

    @property
    def config(self):
        return dict(backend="codex_cli", model=MODEL, reasoning_effort=EFFORT,
                    cli_min_version=MIN_VERSION, cli_version=self._runtime.version if self._runtime else None,
                    login="chatgpt", timeout_seconds=self.timeout_seconds, temperature=None,
                    max_output_tokens=None)

    def generate(self, inputs):
        if self._runtime is None:
            self.preflight()
        trace = CallTrace(self.timeout_seconds, self.batch_deadline)
        trace.capture_message = self.capture_message
        trace.request = dict(cli_version=self._runtime.version, model=MODEL, reasoning_effort=EFFORT,
                             input_sha256=digest(inputs))
        try:
            response = self._generate(inputs, trace)
            trace.remaining()
            return dict(response, timing=trace.times, cli_diagnostics=trace.details())
        except (BackendError, OSError) as exc:
            if isinstance(exc, OSError):
                trace.os_error = dict(source=trace.location, errno=exc.errno)
                exc = BackendError("local_permission" if isinstance(exc, PermissionError) else "cli_io")
            if str(exc) == "api_timeout":
                trace.mark("timeout")
            exc.timing = trace.times
            exc.usage = trace.usage
            exc.session_hash = trace.session_hash
            exc.error_details = trace.details(str(exc))
            raise exc from None
        finally:
            trace.mark("cleanup_start")
            trace.mark("cleanup_end")
            trace.times["cleanup_s"] = round(trace.times["cleanup_end"] - trace.times["cleanup_start"], 6)
            if self.on_trace:
                self.on_trace(trace)

    def _generate(self, inputs, trace):
        executable = self._runtime.executable
        spec = schema(inputs)
        trace.request["schema_sha256"] = digest(spec)
        with TemporaryDirectory(prefix="snapshot-") as folder:
            try:
                if PROJECT in Path(folder).resolve().parents:
                    raise BackendError("isolation_unavailable")
                path = Path(folder) / "response.json"
                path.write_text(json.dumps(spec), encoding="utf-8")
                payload = (inputs["instructions"] + "\n\n" + inputs["prompt"]).encode()
                result = run(command(executable, path), folder, trace, payload)
                status, out, err = result
                if (self.recover_complete and status and "turn_completed" in trace.times
                        and "response" in trace.times and not trace.failure and "turn_failed" not in trace.times):
                    # Keep the actual exit status in the trace. Still require strict decode.
                    status = 0
                return decode(status, out, err, spec, trace=trace, journal_sink=self.journal_sink,
                              first_shovel_choice=inputs.get("first_shovel_choice"))
            finally:
                trace.mark("cleanup_start")


def load_experience(path):
    """Freeze one local artifact. No source report or checkpoint access is needed."""
    try:
        record = strict_json(Path(path).read_text(encoding="utf8"))
    except (ValueError, ProtocolError, RecursionError) as exc:
        raise ValueError("Invalid action experience JSON") from exc
    fields = {"version", "source_review", "source_sha256", "method_version", "model",
              "reasoning_effort", "input_sha256", "text_sha256", "text"}
    if not (isinstance(record, dict) and record.keys() == fields
            and all(isinstance(v, str) and v.strip() for v in record.values())
            and all(re.fullmatch("[0-9a-f]{64}", record[k]) for k in fields if k.endswith("_sha256"))
            and record["text_sha256"] == sha256(record["text"].encode()).hexdigest()):
        raise ValueError("Invalid action experience metadata or text digest")
    return record


class CodexAgent(LLMAgent):
    """Use the existing no-retry policy and attach one sanitized CLI trace per decision."""

    def __init__(self, max_calls, *, stage_planning=False, experience_path=None, formation=None, mechanics=None,
                 mechanics_version="legacy", decision_journal=False, spatial_knowledge=False,
                 spatial_history=False, melon_range=False):
        if spatial_knowledge and (not mechanics or mechanics_version != "decision"):
            raise ValueError("spatial knowledge requires decision mechanics")
        if decision_journal and not stage_planning:
            raise ValueError("journal requires stage planning")
        if mechanics is not None:
            from knowledge.integration import freeze
            if not stage_planning:
                raise ValueError("mechanics require stage planning")
            profile = freeze(mechanics, mechanics_version, spatial=spatial_knowledge)
        experience = load_experience(experience_path) if experience_path is not None else None
        # A failed preflight must precede Environment.start and all episode accounting.
        backend = CodexCLI(timeout_seconds=90, on_trace=self._capture).preflight()
        super().__init__(backend, max_calls, max_retries=0, stage_planning=stage_planning, formation=formation,
                         decision_journal=decision_journal, spatial_history=spatial_history, melon_range=melon_range)
        if mechanics is not None:
            self.config["mechanics"] = profile
        if experience is not None:
            self.config["action_experience"] = experience

    def reset(self, episode_index):
        super().reset(episode_index)
        self.backend = replace(self.backend, batch_deadline=float("inf"))
        self._sessions = set()
        self._trace = None

    def set_deadline(self, deadline):
        self.backend = replace(self.backend, batch_deadline=deadline)

    def _capture(self, trace):
        self._trace = trace
        if trace.session_hash:
            if trace.session_hash in self._sessions:
                raise BackendError("reused_session")
            self._sessions.add(trace.session_hash)

    def drain_calls(self):
        calls = super().drain_calls()
        trace, self._trace = self._trace, None
        if calls and trace:
            row = calls[-1]
            row.update(timing=trace.times, session_hash=trace.session_hash, usage=trace.usage)
            trace.request["call"] = row["call"]
            if row["error"]:
                row["error_details"] = trace.details(row["error"])
            elif trace.notices:
                row["cli_diagnostics"] = trace.details()
        return calls
