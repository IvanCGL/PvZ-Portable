#!/usr/bin/env python3
"""Frozen Task 011 questions and independent action samples. Never starts a game."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import time

from pvz_ai import FoundationModels, LLMAgent, ProtocolError
from pvz_ai.agents import AgentError
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError, strict_json
from pvz_ai.llm_prompt import VERSIONS, build_input
from read_trajectory import check, check_spatial_state, compact_choices, equal

HERE = Path(__file__).resolve().parent
DATA = HERE / "diagnostics" / "pool_v1.jsonl"
DATA_SHA = "9cb38e8e82bc59ea2dfd1bb3194f3a4a571037901e1b5ae4ea163a14abe34e43"
SELECTED = "roles"
ROLES = dict(peashooter="shooter", repeater="shooter", sunflower="income",
             wall_nut="block", cherry_bomb="blast", lily_pad="base")
GROUPS = {"space": ("row", "passed"), "plants": ("shooters", "role", "layers"),
          "resources": ("balance", "pending", "cooldown", "legal")}


def labels(obs, actions, probe):
    z = obs["zombies"][probe["zombie"]]
    r, c = probe["water_cell"]
    cell = obs["board"]["occupancy"][r][c]
    check(obs["board"]["terrain"][r][c] == "water", "Expected a water cell")
    cards = {p["slot"]: p for p in obs["seed_packets"]}
    slot, row, col = probe["plant"]
    return dict(row=z["row"], passed=z["body_col"] < probe["column"],
                shooters=sum(p["row"] == probe["lane"] and ROLES[p["type"]] == "shooter"
                             for p in obs["plants"]),
                role=ROLES[cards[probe["role_slot"]]["seed"]],
                layers="stack" if cell["main"] else "pad" if cell["base"] else "bare",
                balance=obs["sun"]["balance"], pending=obs["sun"]["pending"],
                cooldown=cards[probe["timer_slot"]]["cooldown_ticks"],
                legal=dict(type="plant", slot=slot, row=row, col=col) in actions)


def samples():
    check(sha256(DATA.read_bytes()).hexdigest() == DATA_SHA, "Changed snapshot set")
    rows = [strict_json(line) for line in DATA.read_text().splitlines()]
    check([x["id"] for x in rows] == [f"{k}{i:02}" for k in "DH" for i in range(1, 9)], "Wrong split")
    check({x["run_id"] for x in rows[:8]}.isdisjoint(x["run_id"] for x in rows[8:]), "Source leakage")
    for x in rows:
        obs, actions = x["observation"], x["legal_actions"]
        check_spatial_state(obs)
        check(obs["adventure_level"] == 21 and obs["phase"] == "playing"
              and obs["revision"] + 1 == x["decision"] and obs["episode_id"] == x["episode_id"]
              and equal(x["labels"], labels(obs, actions, x["probe"])), "Bad snapshot or labels")
        prompt = json.loads(build_input(obs, actions, 450)["prompt"])
        check(equal(actions, compact_choices(prompt, obs)), "Changed choice list")
    return rows


def fact_input(inputs, q):
    # Keep the exact same public board and complete legal list. Only change the output task.
    question = f"""Answer facts only. Index arrays from zero. For zombies[{q['zombie']}] give row and
passed (true iff its body_col is strictly less than {q['column']}). Count shooters in row {q['lane']}
(Peashooters plus Repeaters, including idle). Give the primary role of slot {q['role_slot']}
(shooter/income/blast/block/base). For water [row,col]={q['water_cell']} give layers
(bare, pad alone = pad, pad with main = stack). Copy sun balance and pending separately.
Give cooldown ticks for slot {q['timer_slot']}. Is plant [slot,row,col]={q['plant']} in legal_actions now?
Return the nine fields only."""
    return dict(inputs, pool_facts=True, instructions=inputs["instructions"].split(
        "Return one integer choice")[0] + question)


def score(text, expected):
    try:
        answer = strict_json(text) if text is not None else {}
    except (ValueError, ProtocolError, RecursionError):
        answer = None
    if not isinstance(answer, dict):
        answer = {}
    missing = [key for key in expected if key not in answer]
    bad_type = [k for k, v in expected.items() if k in answer and type(answer[k]) is not type(v)]
    correct = {k: equal(answer.get(k), v) for k, v in expected.items()}
    return dict(correct=correct, missing=missing,
                malformed=text is not None and bool(set(answer) != set(expected) or bad_type))


def probe_once(backend, agent, sample):
    obs, actions = sample["observation"], sample["legal_actions"]
    inputs = fact_input(build_input(obs, actions, 450, variant=agent.variant), sample["probe"])
    start = time.perf_counter_ns()
    try:
        response = dict(backend.generate(inputs), error=None)
    except BackendError as exc:
        response = dict(error=str(exc), budget=exc.budget, output=None)
    yield dict(kind="facts", input=inputs, elapsed_ns=time.perf_counter_ns() - start, **response)

    agent.reset(1)
    action = None
    try:
        action = agent.decide(obs, actions).action
    except AgentError:
        pass  # The agent records the failed attempt with its original error.
    record, = agent.drain_calls()
    yield dict(kind="action", action=action, **record)


def development_marker(sample, action):
    """Six predeclared behavior probes. Never score a held-out action as right or wrong."""
    key = sample["id"]
    if key in ("D02", "D06", "D07"):
        return action["type"] == "collect_sun"
    if key not in ("D03", "D04", "D05") or action["type"] != "plant":
        return False
    obs = sample["observation"]
    role = ROLES[obs["seed_packets"][action["slot"]]["seed"]]
    return role == ("shooter" if key == "D04" else "block") and any(
        z["row"] == action["row"] and z["state"] in ("walking", "eating")
        and z["body_col"] > action["col"] for z in obs["zombies"])


def summarize(rows, dataset, variant):
    expected = {x["id"]: x for x in dataset}
    check([(r["id"], r["kind"]) for r in rows] ==
          [(i, k) for i in expected for k in ("facts", "action")], "Missing or duplicated request")
    counts, failures, markers = Counter(), Counter(), []
    for r in rows:
        x = expected[r["id"]]
        config = r["config"]
        check(config["prompt_version"] == VERSIONS[variant] and config["planning"] is False
              and config["max_retries"] == 0, "Unexpected diagnostic condition")
        original = build_input(x["observation"], x["legal_actions"], 450, variant=variant)
        check(equal(r["input"], fact_input(original, x["probe"]) if r["kind"] == "facts" else original),
              "Question or normal game input changed")
        if r["error"]:
            failures[r["error"]] += 1
        if r["kind"] == "facts":
            result = score(r["output"], x["labels"])
            counts.update(result["correct"])
            counts["missing"] += len(result["missing"])
            counts["malformed"] += result["malformed"]
            wrong = [k for k, ok in result["correct"].items() if not ok]
        else:
            if not r["error"]:
                decision, _ = parse_output(r["output"], x["legal_actions"])
                check(equal(decision.action, r["action"]), "Incorrect decoded action")
                counts["actions"] += 1
                if development_marker(x, r["action"]):
                    markers.append(x["id"])
            print(x["id"], "miss", ",".join(wrong) or "-", "choice", r["action"], r["output"])
    print(dict(counts), "errors", dict(failures))
    groups = {k: sum(counts[f] for f in fields) for k, fields in GROUPS.items()}
    print(groups, "facts", sum(groups.values()), "/", len(dataset) * sum(map(len, GROUPS.values())))
    if dataset[0]["id"].startswith("D"):
        print("Development markers", markers)
    for kind in ("facts", "action"):
        part = [r for r in rows if r["kind"] == kind]
        usage = [(r.get("usage") or {}) for r in part]
        print(kind, "tokens", {k: sum(u[k] for u in usage) if all(k in u for u in usage) else None
                               for k in ("input_tokens", "output_tokens", "total_tokens")},
              "peak", max((u["total_tokens"] for u in usage if "total_tokens" in u), default=None),
              "seconds", round(sum(r["elapsed_ns"] for r in part) / 1e9, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["dev", "holdout"])
    parser.add_argument("variant", choices=VERSIONS)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--generate", action="store_true", help="One fresh pair per snapshot, no retries")
    args = parser.parse_args()
    if args.split == "holdout" and args.variant not in ("baseline", SELECTED):
        parser.error("Holdout is frozen to baseline and " + SELECTED)
    data = samples()
    data = data[:8] if args.split == "dev" else data[8:]
    path = args.directory / f"{args.split}-{args.variant}.jsonl"
    if args.generate:
        backend = FoundationModels.load(HERE / "llm.example.json")
        agent = LLMAgent(backend, max_calls=450, max_retries=0, variant=args.variant)
        args.directory.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            for x in data:
                for result in probe_once(backend, agent, x):
                    print(json.dumps(dict(id=x["id"], config=agent.config, **result),
                                     allow_nan=False), file=out, flush=True)
    summarize([strict_json(line) for line in path.read_text().splitlines()], data, args.variant)


if __name__ == "__main__":
    main()
