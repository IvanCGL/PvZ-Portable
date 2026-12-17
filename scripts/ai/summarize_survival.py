#!/usr/bin/env python3
"""Read a completed single-episode Pool Survival trajectory. Never starts a game or model."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from read_trajectory import ENDLESS, TWO_FLAGS, SURVIVAL_MODES, check, equal, read_episodes
from pvz_ai.llm_prompt import build_input


def living(obs):
    """Lineup counts exclude disabled plants even if the entity is still on screen."""
    return (p for p in obs["plants"] if p.get("working", p["state"] != "squished"))


def present(obs):
    """A grab may be interrupted. Do not count the grab itself as a disappearance."""
    return (p for p in obs["plants"] if p["state"] != "squished")


def snapshot(obs):
    layers = {uid: layer for row in obs["board"]["occupancy"] for cell in row
              for layer, uid in cell.items() if uid is not None}
    extra = {}
    if obs["mode"] == ENDLESS:
        extra.update(held=[p for p in obs["plants"] if p["bungee_state"] != "none"],
                     prices=prices(obs), terminal=obs["terminal"])
    return dict(**extra, tick=obs["tick"], revision=obs["revision"], stage=obs["survival_stage"],
                phase=obs["phase"], wave=obs["wave"], sun=obs["sun"],
                plants=sorted([p["row"], p["col"], layers[p["id"]], p["type"], p["hp"], p["id"]]
                              for p in living(obs)),
                packets=[[p["seed"], p["active"], p["cooldown_ticks"]] for p in obs["seed_packets"]],
                mowers=sorted([m["row"], m["state"], m["id"]] for m in obs["mowers"]))


def stage_start(obs):
    return dict(stage=obs["survival_stage"], calls=0, valid=0, decisions=0, steps=0, ticks=0,
                transition_ticks=0, finishing_ticks=0, call_s=0, actions=Counter(), planted=Counter(),
                start_sun=obs["sun"], start_tick=obs["tick"])


def stage_end(stage, obs, duration):
    stage.update(wall_s=round(duration, 4), call_s=round(stage["call_s"], 4),
                 end_sun=obs["sun"], end_tick=obs["tick"], wave=obs["wave"], phase=obs["phase"],
                 remaining=Counter(p["type"] for p in living(obs)),
                 mowers=sorted(m["row"] for m in obs["mowers"]))


UPGRADES = {"cattail": ("base", "lily_pad"), "gatling_pea": ("main", "repeater"),
            "twin_sunflower": ("main", "sunflower"), "winter_melon": ("main", "melon_pult")}


def prices(obs):
    cards = obs["seed_selection"]["candidates"] if obs["phase"] == "seed_selection" else obs["seed_packets"]
    return {c["seed"]: c["cost_sun"] for c in cards}


def selection_at(obs):
    spec = obs["seed_selection"]
    return dict(stage=obs["survival_stage"], tick=obs["tick"], revision=obs["revision"], sun=obs["sun"],
                enemy_preview=spec["enemy_preview"],
                plants=Counter(p["type"] for p in living(obs)), previous=spec["previous"],
                carry={c["seed"]: c["carried_ticks"] for c in spec["candidates"] if c["carried_ticks"]},
                chosen=None, warnings=[], **({"prices": prices(obs)} if obs["mode"] == ENDLESS else {}))


def confirm_deck(entry, action):
    previous = entry["previous"]
    deck = [c["seed"] for c in action["seeds"]]
    entry.update(chosen=deck, added=[n for n in deck if n not in previous],
                 removed=[n for n in previous if n not in deck],
                 moved={n: [previous.index(n), i] for i, n in enumerate(deck)
                        if n in previous and previous.index(n) != i})


def combat_changes(obs, after, action):
    """Only confirmed endpoints. An absence does not identify the attacker or its timing."""
    replaced = action.get("target_id")
    if action["type"] == "plant":
        seed = obs["seed_packets"][action["slot"]]["seed"]
        if seed in UPGRADES:
            layer, _ = UPGRADES[seed]
            replaced = obs["board"]["occupancy"][action["row"]][action["col"]][layer]
    current = {p["id"]: p for p in present(after)}
    old = {p["id"]: p for p in present(obs)
           if p["id"] != replaced and p["type"] not in ("jalapeno", "cherry_bomb")}
    lost = [p for uid, p in old.items() if uid not in current]
    hurt = [p for uid, p in old.items() if uid in current and current[uid]["hp"] < p["hp"]]
    mowers = {m["id"]: m["state"] for m in after["mowers"]}
    changes = [(m["row"], m["state"], mowers.get(m["id"])) for m in obs["mowers"]
               if m["state"] != mowers.get(m["id"])]
    return lost, hurt, changes


def record_combat(stage, obs, after, action):
    types = stage.setdefault("observed", {})
    miners = stage.setdefault("digger_states", {})
    for z in after["zombies"]:
        types.setdefault(z["type"], after["tick"])
        if z["type"] == "digger":
            miners.setdefault(z["state"], [after["tick"], z["row"], z["body_col"], z["facing"]])
    if obs["mode"] == ENDLESS:
        for p in after["plants"]:
            if p["bungee_state"] != "none":
                record = stage.setdefault("held", {}).setdefault(p["id"], dict(
                    seed=p["type"], row=p["row"], col=p["col"]))
                record.setdefault(p["bungee_state"], after["tick"])
    lost, hurt, changes = combat_changes(obs, after, action)
    stage.setdefault("absent", Counter()).update(p["type"] for p in lost)
    if lost or hurt:
        rear = [p for p in lost + hurt if p["col"] <= 1]
        if rear:
            p = rear[0]
            stage.setdefault("first_rear_change", dict(ticks=[obs["tick"], after["tick"]], plant=p,
                after=next((q for q in after["plants"] if q["id"] == p["id"]), None)))
    if changes:
        stage.setdefault("mower_changes", []).append([obs["tick"], after["tick"], after["phase"], changes])


def summarize(path, details=False):
    with path.open(encoding="utf-8") as stream:
        result, = read_episodes(stream)
    sessions, calls, boundaries, stages = set(), [], [], []
    first_lineup, replaced = {}, set()
    usage = {"cached_input_tokens": 0, "reasoning_output_tokens": 0}
    measured = {}
    digest = sha256()
    with path.open("rb") as stream:
        for line in stream:
            digest.update(line)
    report = dict(sha256=digest.hexdigest(), result=result, stages=stages, repicks=boundaries)
    with path.open(encoding="utf-8") as stream:
        start = json.loads(next(stream))
        check(start["fixture"]["mode"] in SURVIVAL_MODES, "Expected Pool Survival")
        obs = start["initial"]
        if not obs:
            return report
        config = start["config"]
        report.update(mode=obs["mode"], engineering=start["engine"].get("engineering_fixture"),
                      agent=start["agent"], config=config, budgets=start["budgets"],
                      engine_build=start["engine"]["engine_build"], setup=start["fixture_setup"])
        report["intro_ticks"] = obs["tick"]
        autonomous = obs.get("loadout_control") == "agent"
        if autonomous:
            report["loadouts"] = [selection_at(obs)]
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
                for key, amount in (row.get("usage") or {}).items():
                    if type(amount) is int:
                        field = measured.setdefault(key, dict(calls=0, subtotal=0))
                        field["calls"] += 1
                        field["subtotal"] += amount
                if row.get("cli_diagnostics"):
                    report.setdefault("notice_calls", []).append(row["call"])
                if row["error"]:
                    report.setdefault("failures", []).append(dict(call=row["call"], tick=obs["tick"],
                        reason=row["error"], timing=row.get("timing"), elapsed_s=calls[-1]))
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
                if "shovel_available" in obs:
                    offered = {a["target_id"] for a in row["legal_actions"] if a["type"] == "shovel"}
                    stage.setdefault("decisions_with_shovel", 0)
                    off_deck = stage.setdefault("off_deck_offers", Counter())
                    if offered:
                        stage["decisions_with_shovel"] += 1
                        bank = {p["seed"] for p in obs["seed_packets"]}
                        # Count decision boundaries, once per off-deck seed type.
                        off_deck.update({p["type"] for p in obs["plants"]
                                         if p["id"] in offered and p["type"] not in bank})
            elif row["kind"] == "transition":
                if obs["mode"] in TWO_FLAGS:
                    record_combat(stage, obs, row["observation"], action)
                stage["steps"] += 1
                stage["actions"][action["type"]] += 1
                if autonomous:
                    entry = report["loadouts"][-1]
                    entry["warnings"].extend(e for e in row["events"] if e["type"] == "warning_accepted")
                    if action["type"] == "select_seeds":
                        confirm_deck(entry, action)
                if action["type"] == "plant":
                    seed = obs["seed_packets"][action["slot"]]["seed"]
                    stage["planted"][seed] += 1
                    if obs["mode"] == ENDLESS:
                        event, = (e for e in row["events"] if e["type"] == "planted")
                        stage.setdefault("paid", {}).setdefault(seed, []).append(event["cost_sun"])
                    if seed in UPGRADES:
                        cell = obs["board"]["occupancy"][action["row"]][action["col"]]
                        layer, parent = UPGRADES[seed]
                        check(any(p["id"] == cell[layer] and p["type"] == parent for p in obs["plants"])
                              and all(p["id"] != cell[layer] for p in row["observation"]["plants"]),
                              "Missing upgrade prerequisite or old entity survived")
                        replaced.add(cell[layer])
                stage["ticks"] += row["executed_ticks"]
                if obs["phase"] == "stage_transition":
                    stage["transition_ticks"] += row["executed_ticks"]
                elif obs["phase"] in ("seed_selection", "starting"):
                    stage["entry_ticks"] = stage.get("entry_ticks", 0) + row["executed_ticks"]
                elif obs["phase"] == "finishing":
                    stage["finishing_ticks"] += row["executed_ticks"]
                obs = row["observation"]
                if row["stop_reason"] == "stage_transition":
                    before = snapshot(obs)
                elif row["stop_reason"] == "seed_selection":
                    report["loadouts"].append(selection_at(obs))
                elif row["stop_reason"] == "stage_started":
                    after = snapshot(obs)
                    duration = stage["transition_ticks"]
                    if autonomous:
                        check(entry["chosen"] == [p["seed"] for p in obs["seed_packets"]], "Bank order changed")
                        entry.update(playing_tick=obs["tick"], entry_ticks=stage["entry_ticks"],
                                     cooldowns={p["seed"]: p["cooldown_ticks"] for p in obs["seed_packets"]
                                                if p["cooldown_ticks"]})
                        check(obs["tick"] - entry["tick"] == stage["entry_ticks"], "Unaccounted entry ticks")
                        if not before:
                            check(entry["stage"] == 0, "Missing prior flag")
                            continue
                        duration = stages[-2]["transition_ticks"] + stage["entry_ticks"]
                        carried = {p[-1] for p in before["plants"]}
                        kept = [p for p in living(obs) if p["id"] in carried]
                        entry.update(retained=len(kept), off_deck=Counter(p["type"] for p in kept
                                                                       if p["type"] not in entry["chosen"]))
                    check(before and before["stage"] + 1 == after["stage"]
                          and after["tick"] - before["tick"] == duration,
                          "Missing transition or unaccounted ticks")
                    boundary = dict(stage=before["stage"], ticks=duration,
                                    before_tick=before["tick"], after_tick=after["tick"],
                                    same_plants=before["plants"] == after["plants"],
                                    same_mowers=before["mowers"] == after["mowers"])
                    if details:
                        boundary.update(before=before, after=after)
                    boundaries.append(boundary)
                    if len(boundaries) == 1:
                        first_lineup = {p["id"]: p["type"] for p in living(obs)}
                    before = None
                # Charge the agent's selection and entry to the stage it configures.
                if row["stop_reason"] == ("seed_selection" if autonomous else "stage_started"):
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
        missing = first_lineup.keys() - {p["id"] for p in living(obs)}
        report["first_handoff"] = dict(initial=len(first_lineup), retained=len(first_lineup)-len(missing),
                                       upgraded=Counter(first_lineup[i] for i in missing & replaced),
                                       other_absent=Counter(first_lineup[i] for i in missing - replaced))
    if calls:
        report["measured_usage"] = measured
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
