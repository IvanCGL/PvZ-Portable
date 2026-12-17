#!/usr/bin/env python3
"""Fixed pool snapshot batches. Never starts an engine."""

import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import time

from diagnose_representation import (CONFIG, LOCK, QUESTIONS, design, evaluate_one, request, samples)
from pool_snapshots import FROZEN, fingerprint, labels
from pvz_ai import FoundationModels
from pvz_ai.codex_cli import CodexCLI, supported_version
from pvz_ai.llm_backend import BackendError, strict_json
from read_trajectory import check


LIMITS = {"probe": 45, "codex": 900, "apple": 180, "followup": 3300, "pool": 1200}
FOLLOWUP = CodexCLI(timeout_seconds=90)
POOL_SHA = "7d14f910d4e90e4d12c7cf3886ead03e5565ffeb835a8dd985a7c591cf0ad5a2"
TASKS = (*QUESTIONS, "original")
INVALID = {"invalid_shape", "invalid_answer", "invalid_choice", "invalid_n_ticks", "invalid_json"}


def jobs(name):
    if name == "pool":
        data = FROZEN.read_bytes()
        check(sha256(data).hexdigest() == POOL_SHA, "Changed Task 014 snapshots")
        for line in data.splitlines():
            case = strict_json(line)
            check(case["labels"] == labels(case["observation"], case["lane"]), "Wrong fact label")
            for key in TASKS:
                check(fingerprint(inputs_for(case, key)) == case["requests"][key], "Changed Task 014 input")
                yield case, key
        return
    if name == "followup":
        dev = samples("dev")
        yield dev[2], "original"
        yield dev[1], "payable"
    if name == "probe":
        yield samples("dev")[2], "original"
    else:
        for case in samples("holdout"):
            for key in TASKS:
                yield case, key


def inputs_for(case, task):
    # Only the existing public encoder feeds either backend. No IDs, source policy or answer key.
    visible = {key: case[key] for key in ("observation", "legal_actions", "lane", "id")}
    inputs = request(visible, "baseline", task)
    check(not inputs["planning"] and "facts" not in strict_json(inputs["prompt"]), "Unexpected candidate")
    return inputs


def passes_gate(footer, stats):
    tasks = stats["tasks"]
    return (footer["stop"] == "complete" and stats["attempts"] == 32
            and stats["valid_actions"] == 8 and all((tasks[k]["correct"] or 0) >= 7 for k in QUESTIONS))


def trial(case, key, backend, inputs):
    started = time.monotonic()
    try:
        reply = backend.generate(inputs)
    except BackendError as exc:
        reply = dict(error=str(exc), output=None, budget=exc.budget, timing=getattr(exc, "timing", None),
                     usage=getattr(exc, "usage", None), session_hash=getattr(exc, "session_hash", None),
                     error_details=exc.error_details)
    except KeyboardInterrupt:
        reply = dict(error="interrupted", output=None)
    elapsed = time.monotonic() - started
    # Retain only scored integer fields, game actions, diagnostics and counts. No CLI output streams.
    result = evaluate_one(case, dict(task=key, input=inputs, output=reply["output"], error=reply.get("error")))
    if result.get("technical") in INVALID:
        result = {"invalid_output": result["technical"]}
    return dict(id=case["id"], task=key, request_sha256=fingerprint(inputs), seconds=round(elapsed, 6),
                result=result, usage=reply.get("usage"), budget=reply.get("budget"),
                session_hash=reply.get("session_hash"), timing=reply.get("timing"),
                **({"error_details": reply["error_details"]} if reply.get("error_details") else {}))


def valid(result):
    return "answer" in result or "action" in result


def compatible_config(recorded, backend):
    """Understand original version-only logs without consulting the installed CLI."""
    config = dict(recorded)
    expected = backend.config
    if "version" in config:
        config["cli_version"] = config.pop("version")
        config["cli_min_version"] = expected["cli_min_version"]
    version = config.pop("cli_version", None)
    expected.pop("cli_version")
    return supported_version(version) and config == expected


def execute(name, backend, file):
    timed = name in ("followup", "pool")
    schedule = list(jobs(name))
    if timed:
        check(backend == FOLLOWUP and len(schedule) == (34 if name == "followup" else 32),
              "Unexpected Codex batch configuration")
    if isinstance(backend, CodexCLI):
        backend = replace(backend).preflight()
    start = time.monotonic()
    deadline = start + LIMITS[name]
    print(json.dumps(dict(batch=name, config=backend.config, limit_s=LIMITS[name], start_monotonic_s=start)),
          file=file, flush=True)
    sessions = set()
    stop = "complete"
    for index, (case, key) in enumerate(schedule):
        inputs = inputs_for(case, key)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stop = "batch_timeout"
            break
        bounded = replace(backend, timeout_seconds=min(backend.timeout_seconds, remaining))
        if timed:
            bounded = replace(bounded, batch_deadline=deadline)
            # Reserve the attempt before launch. A killed controller cannot silently lose or replay it.
            print(json.dumps(dict(begin=index + 1, id=case["id"], task=key, request_sha256=fingerprint(inputs))),
                  file=file, flush=True)
        row = trial(case, key, bounded, inputs)
        session = row["session_hash"]
        if session and session in sessions:
            row["result"] = {"technical": "reused_session"}
        if session:
            sessions.add(session)
        print(json.dumps(row, allow_nan=False), file=file, flush=True)
        problem = row["result"].get("technical")
        if timed and time.monotonic() >= deadline:
            stop = "batch_timeout"
            break
        if problem == "api_timeout" and remaining < backend.timeout_seconds:
            stop = "batch_timeout"
            break
        if problem:
            stop = problem
            break
        if (name == "probe" or (name == "followup" and index < 2)) and not valid(row["result"]):
            stop = "invalid_probe"
            break
    footer = dict(stop=stop)
    if timed:
        footer["batch_seconds"] = round(time.monotonic() - start, 6)
    print(json.dumps(footer), file=file, flush=True)


def review(path, name):
    lines = [strict_json(line) for line in path.read_text().splitlines()]
    header, rows = lines[0], lines[1:]
    check(header["batch"] == name and header["limit_s"] == LIMITS[name], "Wrong batch")
    footer = rows.pop() if rows and "stop" in rows[-1] else dict(stop="incomplete")
    expected = list(jobs(name))
    sessions = set()
    if name in ("followup", "pool"):
        check(compatible_config(header["config"], FOLLOWUP), "Unexpected Codex batch configuration")
        begins, rows = rows[::2], rows[1::2]
        if len(rows) < len(begins):
            check(footer["stop"] == "incomplete", "Missing attempt result")
            rows.append(dict(begins[-1], result={"technical": "incomplete"}, seconds=None,
                             usage=None, session_hash=None))
        for i, (begin, row) in enumerate(zip(begins, rows)):
            check(begin == dict(begin=i+1, id=row["id"], task=row["task"], request_sha256=row["request_sha256"]),
                  "Mismatched attempt")
            if i < len(rows) - 1 or footer["stop"] == "complete":
                check("technical" not in row["result"] and (name == "pool" or i >= 2 or valid(row["result"])),
                      "Continued past a stop condition")
    check(len(rows) <= len(expected) and (footer["stop"] != "complete" or len(rows) == len(expected)),
          "Request count")
    if name == "followup":
        probes = summarize(name, rows[:2], expected[:2], sessions)
        formal = summarize(name, rows[2:], expected[2:], sessions)
        return dict(**header, **footer, probes=probes, formal=formal, attempts=len(rows),
                    valid=probes["valid"] + formal["valid"], unattempted=len(expected) - len(rows))
    stats = summarize(name, rows, expected, sessions)
    if name == "pool":
        stats["gate_passed"] = passes_gate(footer, stats)
        # Partial usage cannot be treated as the cost of the entire batch.
        measured = [row["usage"] for row in rows if row["usage"]]
        stats["usage_reports"] = len(measured)
        stats["reported_subtotals"] = {k: sum(u[k] for u in measured) for k in measured[0]
                                       if all(k in u for u in measured)} if measured else None
        stats["cases_sha256"] = POOL_SHA
        stats["responses"] = [{k: row[k] for k in ("id", "task", "seconds", "result")} for row in rows]
    return dict(**header, **footer, **stats)


def summarize(name, rows, expected, sessions):
    initial = len(sessions)
    totals = Counter()
    by_task = {key: dict(attempts=0, valid=0, correct=None) for key in TASKS}
    usage = Counter()
    known = Counter()
    for row, (case, key) in zip(rows, expected):
        inputs = inputs_for(case, key)
        check((row["id"], row["task"]) == (case["id"], key)
              and row["request_sha256"] == fingerprint(inputs), "Input or schedule drift")
        result = row["result"]
        if name != "apple" and row.get("session_hash"):
            check(row["session_hash"] not in sessions or result.get("technical") == "reused_session",
                  "Expected fresh session")
            sessions.add(row["session_hash"])
        task = by_task[key]
        task["attempts"] += 1
        if valid(result):
            output = (dict(answer=result["answer"]) if key in QUESTIONS else
                      dict(choice=result["choice"], n_ticks=result["ticks"]))
            check(result == evaluate_one(case, dict(task=key, input=inputs, error=None, output=json.dumps(output))),
                  "Scoring or action map mismatch")
            totals["valid"] += 1
            task["valid"] += 1
            if key in QUESTIONS:
                task["correct"] = (task["correct"] or 0) + int(result["correct"])
            if name != "apple":
                check(row["session_hash"], "Missing thread digest")
        for k, v in (row["usage"] or {}).items():
            check(type(v) is int and v >= 0, "Invalid usage")
            known[k] += 1
            usage[k] += v
    return dict(planned=len(expected), attempts=len(rows), unattempted=len(expected) - len(rows),
                failed=len(rows) - totals["valid"],
                valid=totals["valid"], tasks=by_task, valid_actions=by_task["original"]["valid"],
                verified_thread_count=len(sessions) - initial if name != "apple" else None,
                seconds=round(sum(r["seconds"] for r in rows), 3) if all(r["seconds"] is not None for r in rows) else None,
                usage={k: v if known[k] == len(rows) else None for k, v in usage.items()} or None,
                errors=[r["result"] for r in rows if not valid(r["result"])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", choices=LIMITS)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--generate", action="store_true", help="One real attempt per job, exclusive log")
    args = parser.parse_args()
    check(json.dumps(design()) == json.dumps(strict_json(LOCK.read_text())), "Task 012 input lock changed")
    path = args.directory / (args.batch + ".jsonl")
    if args.generate:
        if args.batch not in ("probe", "followup", "pool"):
            probe = review(args.directory / "probe.jsonl", "probe")
            check(probe["stop"] == "complete" and probe["valid_actions"] == 1
                  and compatible_config(probe["config"], CodexCLI()), "Successful Codex probe required")
        if args.batch in ("followup", "pool"):
            backend = FOLLOWUP
        else:
            backend = FoundationModels.load(CONFIG) if args.batch == "apple" else CodexCLI()
        args.directory.mkdir(parents=True, exist_ok=args.batch not in ("followup", "pool"))
        with path.open("x", encoding="utf-8") as file:
            execute(args.batch, backend, file)
    summary = review(path, args.batch)
    print(json.dumps(summary, allow_nan=False))
    if args.batch == "pool":
        return 0 if summary["gate_passed"] else 1
    return 0 if summary["stop"] == "complete" and summary["valid"] == summary["attempts"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
