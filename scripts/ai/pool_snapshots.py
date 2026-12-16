#!/usr/bin/env python3
"""Offline provenance check for Task 014. Reads the two original sampling traces."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from diagnose_representation import DATA, QUESTIONS, request
from pvz_ai.llm_backend import strict_json
from read_trajectory import check, read_episodes

FROZEN = DATA.with_name("pool_v3.jsonl")
# Each pair selects a public pre-decision boundary and a zero-based query row.
PICKS = {"rule": [(87, 5), (248, 1), (382, 2), (455, 3)],
         "random": [(28, 2), (113, 4), (144, 0), (200, 3)]}


def fingerprint(inputs):
    return sha256(json.dumps(inputs, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def labels(obs, lane):
    funds = obs["sun"]["balance"] + obs["sun"]["pending"]
    cost = next(p["cost_sun"] for p in obs["seed_packets"] if p["seed"] == "peashooter")
    shooters = {p["id"] for p in obs["plants"] if p["row"] == lane and p["type"] in ("peashooter", "repeater")}
    return dict(payable=funds, gap=max(0, cost - funds), shooters=len(shooters))


def reconstruct(folder):
    past = [strict_json(line) for version in (1, 2)
            for line in DATA.with_name(f"pool_v{version}.jsonl").read_text().splitlines()]
    runs = {x["run_id"] for x in past}
    boards = {fingerprint(x["observation"]) for x in past}
    cases = []
    for policy, picks in PICKS.items():
        path = folder / (policy + ".jsonl")
        with path.open() as stream:
            result, = read_episodes(stream)
        with path.open() as stream:
            start = strict_json(next(stream))
            rows = {r["index"]: r for r in map(strict_json, stream) if r["kind"] == "decision"}
        check(start["agent"] == policy and start["run_id"] not in runs and not result["model_calls"]
              and start["initial"]["sun"] == {"balance": 50, "pending": 0}
              and start["budgets"] == dict(max_decisions=1000, max_ticks=45000, max_seconds=300),
              "Wrong sampling run")
        runs.add(start["run_id"])
        source = sha256(path.read_bytes()).hexdigest()
        last = -1000
        for index, lane in picks:
            row = rows[index]
            obs = row["before"]
            check(obs["phase"] == "playing" and obs["plants"] and obs["tick"] - last >= 1000
                  and fingerprint(obs) not in boards, "Repeated or unsuitable board")
            last = obs["tick"]
            boards.add(fingerprint(obs))
            case = dict(id=f"N{len(cases)+1:02}", agent=policy, config=start["config"],
                        source_sha256=source, run_id=row["run_id"], episode_id=row["episode_id"],
                        decision=index, lane=lane, observation=obs, legal_actions=row["legal_actions"])
            case["requests"] = {k: fingerprint(request(case, "baseline", k)) for k in (*QUESTIONS, "original")}
            case["labels"] = labels(obs, lane)
            cases.append(case)
    return cases


def serialized(folder):
    return "".join(json.dumps(case, separators=(",", ":"), allow_nan=False) + "\n"
                   for case in reconstruct(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    check(serialized(args.folder) == FROZEN.read_text(), "Snapshot or source mismatch")
    print("Verified eight source boundaries, labels and 32 request fingerprints")
