#!/usr/bin/env python3
"""Task 012 paired snapshot probes. No game, no replay and no generation retries."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import time

from diagnose_pool import HERE, score
from pvz_ai import FoundationModels
from pvz_ai.agents import AgentError
from pvz_ai.llm_agent import parse_output
from pvz_ai.llm_backend import BackendError, strict_json
from pvz_ai.llm_prompt import VERSIONS, build_input, serialize_prompt
from read_trajectory import check, check_spatial_state, compact_choices, equal

DATA = HERE / "diagnostics/pool_v2.jsonl"
LOCK = DATA.with_name("pool_v2_design.json")
CONFIG = HERE / "llm.example.json"
SEED = "pool-012-order-v1"
QUESTIONS = {
    "payable": "How much sun is payable now (balance plus pending, excluding uncollected sun)?",
    "gap": "How much more sun is needed for a Peashooter? Use its cost minus payable sun "
           "(balance plus pending), floored at zero. Ignore cooldown and placement.",
    "shooters": "How many sustained shooters are in row {lane}? Count each live Peashooter "
                "or Repeater once, including idle ones."
}
ORDERS = ("original", "reverse", "repeat", "shuffle")


def samples(split):
    cases = [strict_json(line) for line in DATA.read_text().splitlines()]
    dev, hold = cases[:4], cases[4:]
    check([x["id"] for x in cases] == [f"D{i:02}" for i in range(1, 5)] +
          [f"H{i:02}" for i in range(1, 9)], "Unexpected sample IDs")
    check({x["run_id"] for x in dev}.isdisjoint(x["run_id"] for x in hold), "Source leakage")
    selected = dev if split == "dev" else hold
    for x in selected:
        obs = x["observation"]
        check_spatial_state(obs)
        check(obs["adventure_level"] == 21 and obs["phase"] == "playing"
              and obs["episode_id"] == x["episode_id"] and obs["revision"] + 1 == x["decision"],
              "Invalid snapshot")
        view = strict_json(build_input(obs, x["legal_actions"], 450, variant="facts")["prompt"])
        check(equal(compact_choices(view, obs), x["legal_actions"]), "Corrupt choice table")
        facts = view["facts"]
        check(equal(x["labels"], dict(payable=facts["payable_sun"],
                                     gap=facts["sun_shortfall_by_card"]["peashooter"],
                                     shooters=facts["sustained_shooters_by_row"][str(x["lane"])])),
              "Label mismatch")
    return selected


def reorder(legal, order, case_id):
    """Permute presentation at every grouping level without ever reindexing actions."""
    def arrange(items, group):
        seq = list(items)
        if order == "reverse":
            seq.reverse()
        elif order == "shuffle":
            # Stable across Python versions. Each group has its own permutation.
            def rank(i):
                return sha256(f"{SEED}/{case_id}/{group}/{i}".encode()).digest()
            seq = [seq[i] for i in sorted(range(len(seq)), key=rank)]
        return seq

    shown = {}
    for kind in arrange(legal, "types"):
        value = legal[kind]
        if kind == "plant":
            value = {s: arrange(value[s], "slot-" + s) for s in arrange(value, "slots")}
        elif kind == "collect_sun":
            value = arrange(value, kind)
        shown[kind] = value
    return shown


def groups(inputs):
    """Read the exact JSON text passed to the SDK, in textual order, including slot keys."""
    legal = strict_json(inputs["prompt"])["legal_actions"]
    result = {}
    for kind, group in legal.items():
        if kind == "plant":
            for slot, cells in group.items():
                result["slot-" + slot] = [cell[0] for cell in cells]
        else:
            result[kind] = [group] if kind == "wait" else [v[0] for v in group]
    return result


def presentation(inputs):
    return [i for group in groups(inputs).values() for i in group]


def request(x, variant, task):
    obs, actions = x["observation"], x["legal_actions"]
    req = build_input(obs, actions, 450, variant=variant)
    fields = strict_json(req["prompt"])
    if task in QUESTIONS:
        fields["question"] = QUESTIONS[task].format(lane=x["lane"])
        req["single_fact"] = True
        req["instructions"] = (req["instructions"].split("Return one integer choice")[0]
                               + "Answer only the single question in the prompt with an integer.")
    else:
        check(task in ORDERS and (variant == "baseline" or task == "original"), "Mixed intervention")
        fields["legal_actions"] = reorder(fields["legal_actions"], task, x["id"])
    req["prompt"] = serialize_prompt(fields)
    # Recover the indexed actions from the final serialized request, never from a permuted list.
    check(equal(compact_choices(strict_json(req["prompt"]), obs), actions), "Wrong original action map")
    return req


def schedule(x):
    i = int(x["id"][1:]) - 1
    pair = ["baseline", "facts"]
    for j, key in enumerate(QUESTIONS):
        for variant in pair if (i + j) % 2 == 0 else reversed(pair):
            yield variant, key
    order = ORDERS if x["id"].startswith("H") else ("original",)
    shift = i % len(order)
    actions = [("baseline", k) for k in order[shift:] + order[:shift]]
    actions.insert(0 if i % 2 else len(actions), ("facts", "original"))
    yield from actions


def design():
    paths = [DATA, CONFIG, Path(__file__).resolve(), HERE / "diagnose_pool.py", HERE / "read_trajectory.py",
             HERE / "foundation_models.swift", HERE / "pvz_ai/llm_prompt.py", HERE / "pvz_ai/llm_agent.py",
             HERE / "pvz_ai/llm_backend.py"]
    orders = {}
    for x in samples("holdout"):
        views = {k: request(x, "baseline", k) for k in ORDERS}
        ids = list(range(len(x["legal_actions"])))
        check(views["original"] == views["repeat"] and presentation(views["original"]) == ids
              and presentation(views["reverse"]) == ids[::-1]
              and presentation(views["shuffle"]) not in (ids, ids[::-1]), "Ineffective order")
        orders[x["id"]] = {k: groups(v) for k, v in views.items() if k != "repeat"}
    return dict(sha256={str(p.relative_to(HERE)): sha256(p.read_bytes()).hexdigest() for p in paths},
                model=strict_json(CONFIG.read_text()), prompts=[VERSIONS[v] for v in ("baseline", "facts")],
                seed=SEED, calls_left=450, retries=0, planning=False, cap=120, minimum_each=7,
                questions=QUESTIONS, baseline_order_cycle=ORDERS, display=orders)


def generate(backend, inputs):
    start = time.perf_counter_ns()
    try:
        reply = dict(backend.generate(inputs), error=None)
    except BackendError as exc:
        reply = dict(error=str(exc), budget=exc.budget, output=None)
    return dict(reply, elapsed_ns=time.perf_counter_ns() - start)


def evaluate_one(x, row):
    key, text = row["task"], row["output"]
    if row["error"]:
        return {"technical": row["error"]}
    if key in QUESTIONS:
        result = score(text, {"answer": x["labels"][key]})
        if result["malformed"] or result["missing"]:
            return dict(missing=bool(result["missing"]), malformed=result["malformed"])
        return dict(answer=strict_json(text)["answer"], correct=result["correct"]["answer"])
    try:
        decision, _ = parse_output(text, x["legal_actions"])
    except AgentError as exc:
        return {"invalid_action": str(exc)}
    choice = strict_json(text)["choice"]
    return dict(choice=choice, position=presentation(row["input"]).index(choice) + 1,
                action=decision.action, ticks=decision.n_ticks)


def summarize(split, rows):
    trials = [(x, variant, key) for x in samples(split) for variant, key in schedule(x)]
    check(len(rows) == len(trials) == (32 if split == "dev" else 88), "Wrong attempt count")
    stats, answers, costs = defaultdict(Counter), defaultdict(dict), defaultdict(list)
    errors = Counter()
    for (x, variant, key), row in zip(trials, rows):
        check((row["id"], row["variant"], row["task"]) == (x["id"], variant, key)
              and equal(row["input"], request(x, variant, key)), "Input or schedule mismatch")
        result = evaluate_one(x, row)
        budget = row.get("budget") or {}
        if not row["error"]:
            check(budget["estimated_input"] + budget["margin"] + budget["output_reserve"]
                  <= budget["capacity"] and budget["output_reserve"] == 80, "Bad preflight")
        for field in ("technical", "invalid_action"):
            if field in result:
                errors[result[field]] += 1
        label = variant if key in QUESTIONS or key == "original" else key
        if key in QUESTIONS:
            bucket = stats[variant + "/" + key]
            bucket.update(dict(total=1, correct=int(result.get("correct", False)),
                               missing=int(result.get("missing", False)), malformed=int(result.get("malformed", False)),
                               technical=int("technical" in result)))
            costs[variant + "/questions"].append(row)
        else:
            costs[label + "/action"].append(row)
        answers[x["id"]][variant + "/" + key] = result
    usage = {}
    for name, part in costs.items():
        tokens = [(r.get("usage") or {}) for r in part]
        usage[name] = dict(attempts=len(part), seconds=round(sum(r["elapsed_ns"] for r in part) / 1e9, 3),
                           peak=max((u["total_tokens"] for u in tokens if "total_tokens" in u), default=None),
                           **{k: sum(u[k] for u in tokens) if all(k in u for u in tokens) else None
                              for k in ("input_tokens", "output_tokens")})
    eligible = (split == "holdout" and not errors
                and all(stats["facts/" + key]["correct"] >= 7 for key in QUESTIONS))
    return dict(attempts=len(rows), scores=stats, errors=errors, usage=usage, eligible=eligible, results=answers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "freeze", "holdout"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--generate", action="store_true", help="Make one real attempt per job, never retry")
    args = parser.parse_args()
    if args.split == "freeze":
        check(not args.generate, "Freeze does not call the model")
        dev = summarize("dev", [strict_json(line) for line in (args.directory / "dev.jsonl").read_text().splitlines()])
        check(not dev["errors"] and all(not s["malformed"] for s in dev["scores"].values()),
              "Inspect development failures before freezing")
        lock = design()
        with LOCK.open("x") as f:
            # Keep each display on a single line. Group insertion order is significant.
            print("{\n" + ",\n".join(json.dumps({k: v})[1:-1] for k, v in lock.items()) + "\n}", file=f)
        return
    if args.split == "holdout":
        # Preserve group order in the lock comparison too.
        check(json.dumps(strict_json(LOCK.read_text())) == json.dumps(design()), "Study configuration changed")
    path = args.directory / (args.split + ".jsonl")
    if args.generate:
        backend = FoundationModels.load(CONFIG)
        args.directory.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as f:
            for x in samples(args.split):
                for variant, key in schedule(x):
                    inputs = request(x, variant, key)
                    row = dict(id=x["id"], variant=variant, task=key, input=inputs, **generate(backend, inputs))
                    print(json.dumps(row, allow_nan=False), file=f, flush=True)
    report = summarize(args.split, [strict_json(line) for line in path.read_text().splitlines()])
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
