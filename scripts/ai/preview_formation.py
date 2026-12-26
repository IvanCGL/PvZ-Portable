#!/usr/bin/env python3
"""Preview the first restored chooser from an archived baseline. No engine or plan commits."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from formation_review import FormationReview, make_profile
from pvz_ai import codex_cli as cli
from pvz_ai.agents import AgentError
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_prompt import build_input
from pvz_ai.protocol import allowed
from read_trajectory import check, imported_memory, preview_at
from retrospective import ReviewTrace, save


def prepare(path, experience):
    # No later record (including the decision or any outcome) participates.
    with path.open(encoding="utf8") as f:
        start = json.loads(next(f))
        first = json.loads(next(f))
    obs, config = start["initial"], start["config"]
    check(start["kind"] == "episode_start" and start.get("resumed_from")
          and obs["phase"] == "seed_selection" and first["run_id"] == start["run_id"]
          and first["kind"] == "model_call" and first["call"] == 1 and first["legal_actions"] == [],
          "Expected the first restored selection")
    record = cli.load_experience(experience)
    check(record == config["action_experience"] and config["model"] == cli.MODEL
          and config["reasoning_effort"] == cli.EFFORT, "Experience or backend mismatch")
    memory = imported_memory(start)
    check(memory["seen_preview"] == preview_at(obs, None), "Wrong chooser preview")
    args = dict(remaining_calls=config["max_calls"], memory=memory, experience=record["text"])
    original = build_input(obs, [], **args)
    check(original == first["input"], "Could not exactly reconstruct historical request")
    profile = make_profile()
    inputs = build_input(obs, [], formation=FormationReview(profile), **args)
    check(cli.schema(inputs) == cli.schema(original), "Changed response schema")
    meta = dict(kind="formation_preview", run_id=start["run_id"], checkpoint=start["resumed_from"]["id"],
                source_call=first["call"], stage=obs["survival_stage"], remaining_calls=config["max_calls"],
                tick=obs["tick"], revision=obs["revision"], flags=obs["wave"]["flags_completed"],
                model=cli.MODEL, reasoning_effort=cli.EFFORT, experience=record, formation_review=profile,
                source_input_sha256=cli.digest(original), timeout_seconds=120, application_retries=0)
    return obs, inputs, meta


def archive(folder, obs, inputs, meta, send=False):
    folder = folder.resolve()
    check(cli.PROJECT / "logs" in folder.parents, "Archive under logs/")
    folder.mkdir(parents=True, exist_ok=False)
    payload = (inputs["instructions"] + "\n\n" + inputs["prompt"]).encode()
    spec = cli.schema(inputs)
    save(folder / "input.txt", payload)
    save(folder / "schema.json", spec)
    save(folder / "request.json", dict(meta, input_sha256=sha256(payload).hexdigest(),
                                       schema_sha256=sha256((folder / "schema.json").read_bytes()).hexdigest(),
                                       input_versions={k: v for k, v in inputs.items() if k.endswith("version")},
                                       max_requests=int(send)))
    print(folder, len(payload), "bytes", flush=True)
    if not send:
        return
    started = time.monotonic()
    timeout = meta["timeout_seconds"]
    deadline = started + timeout
    result = dict(attempts=0, valid=False, usage=None, executed=False)
    trace = None
    try:
        runtime = cli.check_runtime(timeout, deadline)
        result["cli_version"] = runtime.version
        with tempfile.TemporaryDirectory(prefix="formation-") as tmp:
            check(cli.PROJECT not in Path(tmp).resolve().parents, "Expected isolated working directory")
            path = Path(tmp) / "schema.json"
            save(path, spec)
            argv = cli.command(runtime.executable, path)
            trace = ReviewTrace(folder, timeout, deadline)
            trace.remaining()
            save(folder / "attempt.json", {"attempt": 1})
            result["attempts"] = 1
            response = cli.decode(*cli.run(argv, tmp, trace, payload), spec, trace=trace)
            trace.remaining()
            decision, _ = parse_output(response["output"], [], seed_ids=inputs["seed_ids"], stage_planning=True)
            check(allowed(obs, [], decision.action), "Selection rejected by action validator")
            result.update(valid=True, response_sha256=sha256((folder / "first_response.json").read_bytes()).hexdigest())
    except (AgentError, cli.BackendError, ValueError, OSError) as exc:
        result["error"] = str(exc) if isinstance(exc, (AgentError, cli.BackendError)) else type(exc).__name__
    finally:
        if trace:
            result.update(session_hash=trace.session_hash, usage=trace.usage,
                          diagnostics=trace.details(result.get("error")), timing=trace.times)
        result["elapsed_s"] = time.monotonic() - started
        save(folder / "result.json", result)
    if not result["valid"]:
        raise SystemExit(result.get("error", "invalid preview"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("--experience", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--send", action="store_true", help="One isolated Codex request, no retries")
    args = parser.parse_args()
    archive(args.out, *prepare(args.source, args.experience), send=args.send)
