#!/usr/bin/env python3
"""Task 013. Fixed known-regression snapshots only, never starts an engine."""

import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import time

from diagnose_representation import (CONFIG, LOCK, QUESTIONS, design, evaluate_one, request, samples)
from pvz_ai import FoundationModels
from pvz_ai.codex_cli import CodexCLI
from pvz_ai.llm_backend import BackendError, strict_json
from read_trajectory import check


LIMITS = {"probe": 45, "codex": 900, "apple": 180}
TASKS = (*QUESTIONS, "original")
INVALID = {"invalid_shape", "invalid_answer", "invalid_choice", "invalid_n_ticks", "invalid_json"}


def jobs(name):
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


def fingerprint(inputs):
    return sha256(json.dumps(inputs, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def trial(case, key, backend, inputs):
    started = time.monotonic()
    try:
        reply = backend.generate(inputs)
    except BackendError as exc:
        reply = dict(error=str(exc), output=None, budget=exc.budget)
    elapsed = time.monotonic() - started
    # Retain only scored integer fields, game actions, diagnostics and counts. No CLI output streams.
    result = evaluate_one(case, dict(task=key, input=inputs, output=reply["output"], error=reply.get("error")))
    return dict(id=case["id"], task=key, request_sha256=fingerprint(inputs), seconds=round(elapsed, 6),
                result=result, usage=reply.get("usage"), budget=reply.get("budget"),
                session_hash=reply.get("session_hash"))


def valid(result):
    return "answer" in result or "action" in result


def execute(name, backend, file):
    deadline = time.monotonic() + LIMITS[name]
    print(json.dumps(dict(batch=name, config=backend.config, limit_s=LIMITS[name])), file=file, flush=True)
    sessions = set()
    stop = "complete"
    for case, key in jobs(name):
        inputs = inputs_for(case, key)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stop = "batch_timeout"
            break
        bounded = replace(backend, timeout_seconds=min(backend.timeout_seconds, remaining))
        row = trial(case, key, bounded, inputs)
        session = row["session_hash"]
        if session and session in sessions:
            row["result"] = {"technical": "reused_session"}
        if session:
            sessions.add(session)
        print(json.dumps(row, allow_nan=False), file=file, flush=True)
        problem = row["result"].get("technical")
        if problem == "api_timeout" and remaining < backend.timeout_seconds:
            stop = "batch_timeout"
            break
        if problem and problem not in INVALID:
            stop = problem
            break
        if name == "probe" and not valid(row["result"]):
            stop = "invalid_probe"
            break
    print(json.dumps(dict(stop=stop)), file=file, flush=True)


def review(path, name):
    lines = [strict_json(line) for line in path.read_text().splitlines()]
    header, rows = lines[0], lines[1:]
    check(header["batch"] == name and header["limit_s"] == LIMITS[name], "Wrong batch")
    stop = rows.pop()["stop"] if rows and "stop" in rows[-1] else "incomplete"
    expected = list(jobs(name))
    check(len(rows) <= len(expected) and (stop != "complete" or len(rows) == len(expected)), "Request count")
    sessions = set()
    totals = Counter()
    by_task = {key: dict(attempts=0, valid=0, correct=None) for key in TASKS}
    usage = Counter()
    known = Counter()
    for row, (case, key) in zip(rows, expected):
        inputs = inputs_for(case, key)
        check((row["id"], row["task"]) == (case["id"], key)
              and row["request_sha256"] == fingerprint(inputs), "Input or schedule drift")
        result = row["result"]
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
                check(row["session_hash"] and row["session_hash"] not in sessions, "Expected fresh session")
                sessions.add(row["session_hash"])
        for k, v in (row["usage"] or {}).items():
            check(type(v) is int and v >= 0, "Invalid usage")
            known[k] += 1
            usage[k] += v
    return dict(**header, stop=stop, attempts=len(rows), unattempted=len(expected) - len(rows),
                valid=totals["valid"], tasks=by_task, valid_actions=by_task["original"]["valid"],
                verified_thread_count=len(sessions) if name != "apple" else None,
                seconds=round(sum(r["seconds"] for r in rows), 3),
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
        if args.batch != "probe":
            probe = review(args.directory / "probe.jsonl", "probe")
            check(probe["stop"] == "complete" and probe["valid_actions"] == 1
                  and probe["config"] == CodexCLI().config, "Successful Codex probe required")
        backend = FoundationModels.load(CONFIG) if args.batch == "apple" else CodexCLI()
        args.directory.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as file:
            execute(args.batch, backend, file)
    summary = review(path, args.batch)
    print(json.dumps(summary, allow_nan=False))
    return 0 if summary["stop"] == "complete" and summary["valid"] == summary["attempts"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
