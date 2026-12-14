#!/usr/bin/env python3
"""Stream and cross-check a trajectory without importing the game client or policies."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


def check(condition, message):
    if not condition:
        raise ValueError(message)


def equal(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def check_call(row, state, config):
    inputs = row["input"]
    prompt = json.loads(inputs["prompt"])
    visible = prompt["state"]
    check(all(equal(value, state[key]) for key, value in visible.items() if key != "board")
          and all(equal(value, state["board"][key]) for key, value in visible["board"].items()),
          "Model input differs from current state")
    choices = prompt["legal_actions"]
    for label, value in choices.items():
        if isinstance(value, list):
            check(label.startswith("plant_") and len(value) == 3 and all(type(i) is int for i in value),
                  "Invalid compact plant action")
            choices[label] = {"type": "plant", "slot": value[0], "row": value[1], "col": value[2]}
    check(list(choices) == inputs["choices"] and row["elapsed_ns"] >= 0
          and prompt["calls_left_including_this"] == config["max_calls"] - row["call"] + 1 > 0
          and row["attempt"] <= 1 + config["max_retries"]
          and prompt["n_ticks_range"] == [inputs["min_ticks"], inputs["max_ticks"]]
          == [config["min_ticks"], config["max_ticks"]], "Invalid model request")
    if row["error"]:
        return None
    output = json.loads(row["output"])
    check(set(output) == {"choice", "n_ticks"} and output["choice"] in choices
          and type(output["n_ticks"]) is int and inputs["min_ticks"] <= output["n_ticks"] <= inputs["max_ticks"],
          "Invalid accepted response")
    return list(choices.values()), choices[output["choice"]], output["n_ticks"]


def read_episodes(lines):
    active = pending = run_id = None
    seen = set()
    count = 0
    for line_no, line in enumerate(lines, 1):
        row = json.loads(line)
        kind = row["kind"]
        identity = row["run_id"], row["episode_index"], row["episode_id"]
        if kind == "episode_start":
            run_id = run_id or row["run_id"]
            check(active is None and identity[:2] == (run_id, count + 1), "Unexpected episode start")
            active = identity
            state = row["initial"]
            if state is not None:
                check(state["episode_id"] == identity[2] and identity[2] not in seen
                      and state["revision"] == 0 and not state["terminal"]["done"], "Invalid reset")
                seen.add(identity[2])
            steps = ticks = decisions = decision_ns = 0
            llm = row["agent"] == "llm"
            config = row["config"]
            usage = {}
            calls = retries = attempt = 0
            errors = Counter()
            accepted = None
            continue
        check(active == identity, f"Wrong episode at line {line_no}")
        if kind == "model_call":
            calls += 1
            attempt += 1
            retries += int(attempt > 1)
            check(llm and pending is None and accepted is None and row["call"] == calls
                  and row["index"] == decisions + 1 and row["attempt"] == attempt, "Unexpected model call")
            accepted = check_call(row, state, config)
            for key in ("input_tokens", "output_tokens", "total_tokens"):
                tokens = (row["usage"] or {}).get(key)
                check(tokens is None or type(tokens) is int and tokens >= 0, "Invalid token count")
                subtotal = usage.get(key, 0)
                usage[key] = None if None in (tokens, subtotal) else tokens + subtotal
            if row["error"]:
                errors[row["error"]] += 1
        elif kind == "decision":
            check(pending is None and state and not state["terminal"]["done"]
                  and equal(row["before"], state), "Broken observation chain")
            decisions += 1
            check(row["index"] == decisions and any(equal(row["action"], a) for a in row["legal_actions"])
                  and 1 <= row["requested_ticks"] <= row["agent_ticks"] <= 1000
                  and row["decision_ns"] >= 0, "Invalid decision")
            decision_ns += row["decision_ns"]
            if llm:
                check(accepted and equal(accepted, (row["legal_actions"], row["action"], row["agent_ticks"])),
                      "Decision differs from model response")
                accepted, attempt = None, 0
            pending = row
        elif kind == "transition":
            after = row["observation"]
            executed = row["executed_ticks"]
            check(pending and pending["index"] == row["index"]
                  and 0 < executed <= row["requested_ticks"] == pending["requested_ticks"]
                  and after["episode_id"] == identity[2] and after["revision"] == state["revision"] + 1
                  and after["tick"] == state["tick"] + executed, "Broken step accounting")
            check(after["terminal"]["done"] == (row["stop_reason"] == "terminal"),
                  "Unexpected step boundary")
            steps += 1
            ticks += executed
            state, pending = after, None
        elif kind == "episode_end":
            result = row["result"]
            if llm:
                check((calls, retries, dict(errors), usage) ==
                      (result["model_calls"], result["model_retries"], result["model_errors"], result["token_usage"]),
                      "Wrong model call totals")
            check((result["run_id"], result["episode_index"], result["episode_id"]) == active
                  and (result["steps"], result["ticks"], result["decisions"], result["decision_ns"])
                  == (steps, ticks, decisions, decision_ns), "Incorrect episode totals")
            if result["outcome"] in ("won", "lost"):
                check(not pending and state and state["terminal"]["done"] and result["reason"] == "terminal"
                      and state["terminal"]["outcome"] == result["outcome"], "Incorrect outcome")
            else:
                check(result["outcome"] in ("interrupted", "error") and result["reason"] != "terminal",
                      "Unknown outcome")
            count += 1
            active = pending = None
            yield result
        else:
            raise ValueError(f"Unknown record {kind!r} at line {line_no}")
    check(count and active is None, "Empty or incomplete trajectory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    args = parser.parse_args()
    try:
        with args.trajectory.open(encoding="utf-8") as stream:
            for result in read_episodes(stream):
                print(json.dumps(result))
    except (OSError, KeyError, ValueError, TypeError) as error:
        print(f"Invalid trajectory: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
