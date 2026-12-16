#!/usr/bin/env python3
"""Read a completed single-episode Pool Normal trajectory. Never starts a game or model."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from read_trajectory import SURVIVAL, check, equal, read_episodes
from pvz_ai.llm_prompt import build_input


def snapshot(obs):
    layers = {uid: layer for row in obs["board"]["occupancy"] for cell in row
              for layer, uid in cell.items() if uid is not None}
    return dict(tick=obs["tick"], revision=obs["revision"], stage=obs["survival_stage"],
                phase=obs["phase"], wave=obs["wave"], sun=obs["sun"],
                plants=sorted([p["row"], p["col"], layers[p["id"]], p["type"], p["hp"], p["id"]]
                              for p in obs["plants"]),
                packets=[[p["seed"], p["active"], p["cooldown_ticks"]] for p in obs["seed_packets"]],
                mowers=sorted([m["row"], m["state"], m["id"]] for m in obs["mowers"]))


def stage_start(obs):
    return dict(stage=obs["survival_stage"], calls=0, valid=0, decisions=0, steps=0, ticks=0,
                transition_ticks=0, finishing_ticks=0, call_s=0, actions=Counter(), planted=Counter(),
                start_sun=obs["sun"], start_tick=obs["tick"])


def stage_end(stage, obs, duration):
    stage.update(wall_s=round(duration, 4), call_s=round(stage["call_s"], 4),
                 end_sun=obs["sun"], end_tick=obs["tick"], wave=obs["wave"], phase=obs["phase"],
                 remaining=Counter(p["type"] for p in obs["plants"]),
                 mowers=sorted(m["row"] for m in obs["mowers"]))


def summarize(path, details=False):
    with path.open(encoding="utf-8") as stream:
        result, = read_episodes(stream)
    sessions, calls, boundaries, stages = set(), [], [], []
    first_lineup, replaced = {}, set()
    usage = {"cached_input_tokens": 0, "reasoning_output_tokens": 0}
    digest = sha256()
    with path.open("rb") as stream:
        for line in stream:
            digest.update(line)
    report = dict(sha256=digest.hexdigest(), result=result, stages=stages, repicks=boundaries)
    with path.open(encoding="utf-8") as stream:
        start = json.loads(next(stream))
        check(start["fixture"]["mode"] == SURVIVAL, "Expected Pool Normal")
        obs = start["initial"]
        if not obs:
            return report
        config = start["config"]
        report.update(agent=start["agent"], config=config, budgets=start["budgets"],
                      engine_build=start["engine"]["engine_build"], setup=start["fixture_setup"])
        report["intro_ticks"] = obs["tick"]
        segment_start = 0
        stage = stage_start(obs)
        stages.append(stage)
        before = None
        for row in map(json.loads, stream):
            if row["kind"] == "model_call":
                expected = build_input(obs, row["legal_actions"], config["max_calls"] - row["call"] + 1)
                check(equal(expected, row["input"]), "Prompt or choice order changed")
                calls.append(row["elapsed_ns"] / 1e9)
                stage["calls"] += 1
                stage["call_s"] += calls[-1]
                for key, subtotal in usage.items():
                    amount = (row.get("usage") or {}).get(key)
                    usage[key] = None if None in (amount, subtotal) else amount + subtotal
                if not row["error"]:
                    stage["valid"] += 1
                    if config["backend"] == "codex_cli":
                        key = row["session_hash"]
                        check(key and key not in sessions and row["timing"], "Missing or reused CLI session")
                        sessions.add(key)
            elif row["kind"] == "decision":
                stage["decisions"] += 1
                action = row["action"]
            elif row["kind"] == "transition":
                stage["steps"] += 1
                stage["actions"][action["type"]] += 1
                if action["type"] == "plant":
                    seed = obs["seed_packets"][action["slot"]]["seed"]
                    stage["planted"][seed] += 1
                    if seed in ("cattail", "gatling_pea"):
                        cell = obs["board"]["occupancy"][action["row"]][action["col"]]
                        layer, parent = ("base", "lily_pad") if seed == "cattail" else ("main", "repeater")
                        check(any(p["id"] == cell[layer] and p["type"] == parent for p in obs["plants"])
                              and all(p["id"] != cell[layer] for p in row["observation"]["plants"]),
                              "Missing upgrade prerequisite or old entity survived")
                        replaced.add(cell[layer])
                stage["ticks"] += row["executed_ticks"]
                if obs["phase"] == "stage_transition":
                    stage["transition_ticks"] += row["executed_ticks"]
                elif obs["phase"] == "finishing":
                    stage["finishing_ticks"] += row["executed_ticks"]
                obs = row["observation"]
                if row["stop_reason"] == "stage_transition":
                    before = snapshot(obs)
                elif row["stop_reason"] == "stage_started":
                    after = snapshot(obs)
                    check(before and before["stage"] + 1 == after["stage"]
                          and after["tick"] - before["tick"] == stage["transition_ticks"],
                          "Missing transition or unaccounted ticks")
                    boundary = dict(stage=before["stage"], ticks=stage["transition_ticks"],
                                    before_tick=before["tick"], after_tick=after["tick"],
                                    same_plants=before["plants"] == after["plants"],
                                    same_mowers=before["mowers"] == after["mowers"])
                    if details:
                        boundary.update(before=before, after=after)
                    boundaries.append(boundary)
                    if len(boundaries) == 1:
                        first_lineup = {p["id"]: p["type"] for p in obs["plants"]}
                    before = None
                    # Attribute all repick work to the stage that just finished.
                    end = row["episode_elapsed_s"]
                    stage_end(stage, obs, end - segment_start)
                    segment_start = end
                    stage = stage_start(obs)
                    stages.append(stage)
        stage_end(stage, obs, result["elapsed_s"] - segment_start)
    for key in ("decisions", "steps", "ticks"):
        check(sum(s[key] for s in stages) == result[key], "Wrong stage " + key)
    check(obs["tick"] - report["intro_ticks"] == result["ticks"]
          and len(calls) == result["model_calls"], "Wrong total updates or calls")
    report.update(last_stage=obs["survival_stage"], flags=obs["wave"]["flags_completed"],
                  valid=sum(s["valid"] for s in stages), sessions=len(sessions))
    if boundaries:
        missing = first_lineup.keys() - {p["id"] for p in obs["plants"]}
        report["first_handoff"] = dict(initial=len(first_lineup), retained=len(first_lineup)-len(missing),
                                       upgraded=Counter(first_lineup[i] for i in missing & replaced),
                                       other_absent=Counter(first_lineup[i] for i in missing - replaced))
    if calls:
        report["usage_subcounts"] = usage
        report["latency_s"] = dict(mean=sum(calls)/len(calls), median=median(calls), maximum=max(calls))
    if details:
        report["last_snapshot"] = snapshot(obs)
        report["unfinished_repick"] = before
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--details", action="store_true", help="Include paired plant/packet/mower snapshots")
    args = parser.parse_args()
    print(json.dumps(summarize(args.trajectory, args.details), allow_nan=False, indent=2))
