#!/usr/bin/env python3
"""Task 018B. Offline verification by default. --live sends at most two independent snapshots."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

from pvz_ai.codex_cli import CodexCLI, EFFORT, MODEL, schema
from pvz_ai.codex_diagnostics import digest
from pvz_ai.llm_agent import AgentError, parse_output
from pvz_ai.llm_backend import BackendError, strict_json
from read_trajectory import check, read_episodes

LOGS = Path(__file__).resolve().parents[2] / "logs"
SOURCE = LOGS / "task018/game.jsonl"
SOURCE_SHA = "a7597b6f3dae699340056b8d44da277d52f28fcf7f6e16eea18a20fd3c31b429"
DEST = LOGS / "task018b/diagnostics.jsonl"
ORDER = (196, 195)


def snapshots():
    data = SOURCE.read_bytes()
    check(sha256(data).hexdigest() == SOURCE_SHA, "Original Task 018 trace required")
    lines = data.decode().splitlines()
    result, = read_episodes(lines)
    header = strict_json(lines[0])
    cfg = header["config"]
    check(cfg["backend"] == "codex_cli" and cfg["login"] == "chatgpt" and not cfg["planning"]
          and (cfg["model"], cfg["reasoning_effort"]) == (MODEL, EFFORT) == ("gpt-6.2-sol", "low")
          and result["steps"] == 195 and result["reason"] == "permission", "Incompatible source")
    calls = {row["call"]: row for row in map(strict_json, lines) if row["kind"] == "model_call"}
    check(calls[196]["error"] == "permission" and calls[195]["error"] is None, "Wrong call sequence")
    return [calls[k] for k in ORDER]


def identify(row):
    req = row["input"]
    return dict(source_call=row["call"], source_run=row["run_id"], source_sha256=SOURCE_SHA,
                input_sha256=digest(req), schema_sha256=digest(schema(req)),
                stdin_sha256=sha256((req["instructions"] + "\n\n" + req["prompt"]).encode()).hexdigest(),
                actions=len(row["legal_actions"]), legal_sha256=digest(row["legal_actions"]))


def attempt(backend, row):
    # Use the stored input verbatim. Never pass the previous output, score, history or file path.
    try:
        reply = backend.generate(row["input"])
    except BackendError as exc:
        return dict(error=str(exc), error_details=exc.error_details, usage=getattr(exc, "usage", None),
                    timing=getattr(exc, "timing", None), session_hash=getattr(exc, "session_hash", None))
    try:
        decision, _ = parse_output(reply["output"], row["legal_actions"])
    except AgentError as exc:
        return dict(reply, error=str(exc))
    return dict(reply, error=None, action=decision.action, n_ticks=decision.n_ticks)


def diagnose(rows, stream):
    def write(**values):
        print(json.dumps(dict(kind="backend_diagnostic", **values), allow_nan=False), file=stream, flush=True)

    start = time.monotonic()
    backend = CodexCLI(timeout_seconds=90, batch_deadline=start + 300)
    try:
        backend.preflight()
    except BackendError as exc:
        write(event="preflight_error", error=str(exc), cli_version=getattr(exc, "cli_version", None),
              attempts=0, seconds=time.monotonic() - start)
        return
    write(event="preflight_ok", config=backend.config, seconds=time.monotonic() - start)
    sessions = {r["session_hash"] for r in rows}
    for index, (number, row) in enumerate(zip(ORDER, rows), 1):
        check(row["call"] == number, "Unexpected diagnostic order")
        if time.monotonic() >= backend.batch_deadline:
            write(event="stage_timeout", attempts=index - 1)
            break
        write(event="begin", attempt=index, **identify(row))
        sent = time.monotonic()
        result = attempt(backend, row)
        session = result["session_hash"]
        if session and session in sessions:
            result["error"] = "reused_session"
        sessions.add(session)
        write(event="result", attempt=index, source_call=row["call"], seconds=time.monotonic() - sent,
              stage_seconds=time.monotonic() - start, **result)
        # A clear failure needs no comparison. Never repeat a source request.
        details = result.get("error_details") or {}
        signals = [*details.get("notices", []), details.get("failure"), details.get("stderr")]
        blocked = {"permission", "authentication", "local_permission", "model_unavailable", "quota", "rate_limited"}
        if (result["error"] not in (None, "cli_error", "api_transport", "api_timeout")
                or any(s and s["category"] in blocked for s in signals)):
            break


def review(rows):
    """Check the original request identity, fresh sessions and action mapping offline."""
    records = [strict_json(line) for line in DEST.read_text(encoding="utf-8").splitlines()]
    check(records and all(r["kind"] == "backend_diagnostic" for r in records), "Wrong log")
    print(json.dumps(records[0]))
    if records[0]["event"] == "preflight_error":
        check(len(records) == 1, "Calls after preflight failure")
        return
    check(records[0]["event"] == "preflight_ok" and len(records) in (3, 5), "Incomplete diagnostic log")
    sessions = {row["session_hash"] for row in rows}
    for row, begin, result in zip(rows, records[1::2], records[2::2]):
        check(begin["event"] == "begin" and result["event"] == "result"
              and all(begin[k] == v for k, v in identify(row).items())
              and row["call"] == result["source_call"], "Diagnostic input mismatch")
        if not result["error"]:
            decision, _ = parse_output(result["output"], row["legal_actions"])
            detail = result["cli_diagnostics"]
            check(decision.action == result["action"] and decision.n_ticks == result["n_ticks"]
                  and result["session_hash"] and result["session_hash"] not in sessions
                  and detail["process"]["exit_code"] == 0 and detail["turn_completed"]
                  and not detail["turn_failed"] and detail["response_seen"]
                  and all(detail["request"][k] == begin[k] for k in ("input_sha256", "schema_sha256")),
                  "Unconfirmed diagnostic response")
            sessions.add(result["session_hash"])
        print(json.dumps({k: v for k, v in result.items() if k not in ("session_hash", "output")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the existing ChatGPT login. No game or retries.")
    args = parser.parse_args()
    rows = snapshots()
    for row in rows:
        print(json.dumps(identify(row)))
    if args.live:
        DEST.parent.mkdir(exist_ok=True)
        with DEST.open("x", encoding="utf-8") as stream:
            diagnose(rows, stream)
    if DEST.exists():
        review(rows)


if __name__ == "__main__":
    main()
