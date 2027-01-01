#!/usr/bin/env python3
"""Stream and cross-check a trajectory without importing the game client or policies."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from formation_review import FormationReview


def check(condition, message):
    if not condition:
        raise ValueError(message)


def equal(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


SURVIVAL = "pool_survival_normal"
HARD = "pool_survival_hard"
ENDLESS = "pool_survival_endless"
TWO_FLAGS = (HARD, ENDLESS)
SURVIVAL_MODES = (SURVIVAL, *TWO_FLAGS)
DECK = ["peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad",
        "repeater", "cattail", "gatling_pea", "tall_nut", "jalapeno"]


CANDIDATES = sorted(DECK + ["twin_sunflower", "torchwood", "snow_pea", "melon_pult", "winter_melon", "pumpkin"])


FULL = """peashooter sunflower cherry_bomb wall_nut potato_mine snow_pea chomper repeater
puff_shroom sun_shroom fume_shroom grave_buster hypno_shroom scaredy_shroom ice_shroom doom_shroom
lily_pad squash threepeater tangle_kelp jalapeno spikeweed torchwood tall_nut
sea_shroom plantern cactus blover split_pea starfruit pumpkin magnet_shroom
cabbage_pult flower_pot kernel_pult coffee_bean garlic umbrella_leaf marigold melon_pult
gatling_pea twin_sunflower gloom_shroom cattail winter_melon gold_magnet spikerock cob_cannon
imitater""".split()


def full(state):
    return state.get("plant_catalog") == "full49-v1"


def label(card):
    return card["seed"] if card.get("imitates") is None else card["seed"] + ":" + card["imitates"]


def choices_by_seed(selection):
    cards = {}
    for c in selection["candidates"]:
        if c["seed"] == "imitater":
            check([t["seed"] for t in c["targets"]] == FULL[:40], "Invalid copy targets")
            for t in c["targets"]:
                cards["imitater:" + t["seed"]] = dict(t, available=c["available"] and t["available"])
        else:
            cards[c["seed"]] = c
    return cards


def valid_names(names, candidates):
    return (isinstance(names, list) and len(names) == 10 and all(n in candidates for n in names)
            and len({n.partition(":")[0] for n in names}) == 10)


def seed_action(state, names, accept_warnings=True):
    available = [n for n, c in choices_by_seed(state["seed_selection"]).items() if c["available"]]
    check(valid_names(names, available), "Invalid selected seeds")
    check(type(accept_warnings) is bool, "Invalid warning confirmation")
    return dict(type="select_seeds", seeds=[dict(seed=s.partition(":")[0], imitates=s.partition(":")[2] or None) for s in names],
                accept_warnings=accept_warnings)


def check_shovel(before, after, action, events):
    check(before.get("shovel_available") is True and before["phase"] == "playing"
          and before["mode"] in SURVIVAL_MODES and len(events) == 1, "Unexpected shovel")
    event = events[0]
    target = action["target_id"]
    plants = {p["id"]: p for p in before["plants"]}
    check(target in plants and all(p["id"] != target for p in after["plants"]), "Shovel target mismatch")
    p = plants[target]
    cell = before["board"]["occupancy"][p["row"]][p["col"]]
    if before["mode"] == ENDLESS or full(before):
        check(event["layer"] == p["type_layer"] and event["occupied_layer"] == p["occupied_layer"],
              "Wrong shovel identity layer")
    else:
        check(cell.get(event["layer"]) == target, "Wrong shovel layer")
    check(event["type"] == "shoveled" and event["target_id"] == target
          and event["seed"] == p["type"] and type(event["ladder_removed"]) is bool
          and equal([event[k] for k in ("tick", "survival_stage", "row", "col", "sun_delta")],
                    [before["tick"], before["survival_stage"], p["row"], p["col"], 0]), "Wrong shovel event")
    pad = event["restored_lily_pad_id"]
    if p["type"] == "cattail" and cell["armor"]:
        check(isinstance(pad, str) and pad.startswith(before["episode_id"] + "-plant-") and pad not in plants,
              "Missing restored Lily Pad")
        # Later combat may have removed this pad before the end of the step.
        for obj in after["plants"]:
            if obj["id"] == pad:
                check((obj["row"], obj["col"], obj["type"]) == (p["row"], p["col"], "lily_pad"),
                      "Wrong restored Lily Pad")
    else:
        check(pad is None, "Unexpected restored Lily Pad")


def check_cannon_actions(state, actions):
    """A whole row-major grid per reachable cannon, with original IDs in order."""
    shots = [a for a in actions if a["type"] == "fire_cob"]
    if not shots:
        return
    ready = {p["id"] for p in state["plants"] if p["type"] == "cob_cannon"
             and p["state"] == "cobcannon_ready" and p["working"]}
    ids = sorted({a["target_id"] for a in shots})
    first = actions.index(shots[0])
    check(full(state) and state["phase"] == "playing" and set(ids) <= ready
          and all(a["type"] == "shovel" for a in actions[first + len(shots):])
          and equal(actions[first:first + len(shots)], [
              dict(type="fire_cob", target_id=uid, row=r, col=c)
              for uid in ids for r in range(6) for c in range(9)]), "Invalid cannon choices")


def check_survival_boundary(before, after, step, action=None):
    """A step can stop at either edge of the countdown + chooser, including mid-repick budgets."""
    a, b = before["phase"], after["phase"]
    stage, next_stage = before["survival_stage"], after["survival_stage"]
    flags, held = before["wave"]["flags_completed"], after["wave"]["flags_completed"]
    per = 2 if before["mode"] in TWO_FLAGS else 1
    check(after["mode"] == before["mode"] and next_stage in (stage, stage + 1)
          and (next_stage == stage or a == "stage_transition")
          and flags <= held <= flags + 1, "Invalid Survival continuation")
    agent = before.get("loadout_control") == "agent"
    check(agent == (after.get("loadout_control") == "agent"), "Changed selection control")
    check(full(before) == full(after), "Changed plant catalog")
    if action and action["type"] == "fire_cob":
        event, = step["events"]
        check(full(before) and a == "playing" and step["requested_ticks"] >= 31 and type(event["tick"]) is int and
              event["type"] in ("cob_fired", "cob_cancelled") and
              before["tick"] <= event["tick"] <= after["tick"] and
              equal(event, dict(action, type=event["type"], tick=event["tick"])), "Wrong cannon receipt")
    elif action and action["type"] == "plant" and (before["mode"] == ENDLESS or full(before)):
        card = before["seed_packets"][action["slot"]]
        event, = step["events"]
        uid = event["plant_id"]
        check(uid.startswith(before["episode_id"] + "-plant-") and all(p["id"] != uid for p in before["plants"])
              and equal(event, dict(type="planted", tick=before["tick"], seed=card["seed"], plant_id=uid,
                                    row=action["row"], col=action["col"], cost_sun=card["cost_sun"],
                                    sun_delta=-card["cost_sun"], **({"imitates": card["imitates"]} if full(before) else {}))), "Wrong native debit")
        for p in after["plants"]:
            if p["id"] == uid:
                check(all(event[k] == p[k] for k in ("row", "col")) and p["type"] == card["seed"], "Wrong new plant")
    elif action and action["type"] == "shovel":
        check_shovel(before, after, action, step["events"])
    else:
        check(all(a in ("seed_selection", "starting") and event["type"] == "warning_accepted"
                  and isinstance(event["key"], str) for event in step.get("events", [])), "Unexpected event")
    if agent and a in ("seed_selection", "starting"):
        check(b in ("starting", "playing"), "Invalid chooser exit")
    if b == "lost" or (a, b) == ("finishing", "won"):
        reason = "terminal"
    elif (a, b) == ("playing", "stage_transition"):
        check(held == (stage + 1) * per, "Missing intermediate flag")
        reason = "stage_transition"
    elif agent and (a, b) == ("stage_transition", "seed_selection"):
        check(next_stage * per == held == flags and not after["wave"]["spawned"], "Invalid repick")
        reason = "seed_selection"
    elif agent and a in ("seed_selection", "starting") and b == "starting":
        check(step["executed_ticks"] == step["requested_ticks"], "Short entry step")
        reason = "budget"
    elif b == "playing" and (a in ("seed_selection", "starting") if agent else a == "stage_transition"):
        check(next_stage * per == flags, "Wrong stage after chooser")
        reason = "stage_started"
    elif (a, b) == ("playing", "finishing"):
        reason = "finishing"
    else:
        check(a == b and step["executed_ticks"] == step["requested_ticks"], "Unexpected short step")
        reason = "budget"
    check(step["stop_reason"] == reason, "Wrong Survival boundary")


def check_spatial_state(state):
    """Cross-check occupied cells against entity footprints and native geometry."""
    board = state["board"]
    survival = state.get("mode") in SURVIVAL_MODES
    pool = state["adventure_level"] == 21 or survival
    if survival:
        stage, wave, phase = state["survival_stage"], state["wave"], state["phase"]
        flags = wave["flags_completed"]
        per = 2 if state["mode"] in TWO_FLAGS else 1
        base = stage * per
        if state["mode"] in TWO_FLAGS:
            endless = state["mode"] == ENDLESS
            check(state.get("observation_version") == ("pool-endless-v1" if endless else "pool-hard-v1")
                  and equal(wave["target_flags"], None if endless else 10)
                  and state.get("loadout_control") == "agent", "Invalid pool metadata")
            for item in board["features"]:
                check(0 <= item["row"] < 6 and (
                    (item["type"] == "ladder" or full(state) and item["type"] == "crater") and 0 <= item["col"] < 9
                    or item["type"] == "ice" and 0 <= item["left_px"] < item["right_px"] == 800
                    and (item["first_col"] is None or 0 <= item["first_col"] < 9)), "Wrong field feature")
        deck = DECK
        if phase in ("starting", "seed_selection"):
            check(state.get("loadout_control") == "agent", "Unexpected selection phase")
        if state.get("loadout_control") == "agent":
            sel = state["seed_selection"]
            deck = [label(c) for c in state["seed_packets"]]
            candidates = FULL if full(state) else CANDIDATES
            labels = FULL[:-1] + ["imitater:" + n for n in FULL[:40]] if full(state) else CANDIDATES
            if phase == "seed_selection":
                preview = sel["enemy_preview"]
                check(preview is None or (state["mode"] in TWO_FLAGS or full(state)) and isinstance(preview, list)
                      and all(isinstance(t, str) for t in preview) and preview == sorted(set(preview)),
                      "Invalid street preview")
                check(deck == [] and flags == base and sel["count"] == 10 and sel["distinct"] is True
                      and sel["ordered"] is True and sel["imitater"] is full(state)
                      and (valid_names(sel["previous"], labels) if stage else sel["previous"] == [])
                      and [c["seed"] for c in sel["candidates"]] == candidates, "Invalid chooser")
                for n, c in choices_by_seed(sel).items():
                    check(type(c["available"]) is bool and all(type(c[k]) is int and c[k] >= 0 for k in
                          ("cost_sun", "recharge_ticks", "carried_ticks", "on_install_ticks"))
                          and (not stage or c["carried_ticks"] == c["on_install_ticks"])
                          and (n.partition(":")[0] in {p.partition(":")[0] for p in sel["previous"]} or not c["carried_ticks"]), "Invalid recharge")
            else:
                check(sel is None and valid_names(deck, labels) and all(
                    (p["seed"] == "imitater") == (p.get("imitates") is not None) for p in state["seed_packets"]), "Invalid active deck")
        check(state["adventure_level"] is None and type(stage) is int and stage >= 0
              and (stage < 5 or state["mode"] == ENDLESS)
              and (state["mode"] != ENDLESS or phase not in ("finishing", "won"))
              and wave["total"] == 10 * per and 0 <= wave["spawned"] <= wave["total"]
              and (flags == base + max(0, wave["spawned"] - 1) // 10
                   or phase in ("finishing", "stage_transition", "won")
                   and wave["spawned"] == wave["total"] and flags == base + per)
              and (phase not in ("starting", "seed_selection") or wave["spawned"] == 0)
              and (phase != "stage_transition" or (stage < 4 or state["mode"] == ENDLESS) and flags == base + per
                   or stage > 0 and not wave["spawned"] and flags == base)
              and (phase not in ("finishing", "won") or stage == 4 and wave["spawned"] == wave["total"])
              and (phase != "won" or flags == 5 * per)
              and state["terminal"]["done"] == (phase in ("won", "lost"))
              and [(s["slot"], label(s)) for s in state["seed_packets"]] == list(enumerate(deck)),
              "Wrong Survival progress or deck")
    if "geometry" not in board and not pool:
        return  # Older day fixtures did not expose body centers.
    grid = board["geometry"]
    check(grid == dict(left_px=40, top_px=80, cell_width_px=80, cell_height_px=85 if pool else 100)
          and board["rows"] == (6 if pool else 5) and board["cols"] == 9, "Unexpected board geometry")
    for z in state["zombies"]:
        if state.get("mode") in TWO_FLAGS:
            check(z["facing"] in ("left", "right") and type(z["chilled"]) is type(z["eating"]) is bool
                  and z["space"] in ("air", "ground", "underground", "submerged", "off_ground"),
                  "Invalid zombie space or facing")
        check(0 <= z["row"] < board["rows"] and abs(z["body_col"] - (z["body_x_px"] - 80) / 80) < 1e-12
              and z["water"] in ("dry", "entering", "in_pool", "leaving"), "Wrong zombie coordinates")
        if state.get("mode") == ENDLESS and z["type"] == "bungee":
            uid = z["target_plant_id"]
            check(type(z["target_col"]) is int and 0 <= z["target_col"] < 9
                  and type(z["altitude_px"]) in (int, float), "Invalid crosshair")
            if uid is not None:
                check(z["state"] not in ("bungee_diving", "bungee_diving_screaming", "bungee_at_bottom")
                      and any(p["id"] == uid and p["row"] == z["row"]
                              and p["col"] <= z["target_col"] < p["col"] + p.get("width", 1)
                              and p["bungee_state"] in ("grabbed", "rising") for p in state["plants"]),
                      "Unconfirmed bungee grab")
        if full(state):
            check(z["side"] in ("hostile", "friendly") and type(z["buttered"]) is type(z["frozen"]) is bool,
                  "Invalid zombie status")
    expected = {}
    for p in state["plants"]:
        layer = {"lily_pad": "base", "flower_pot": "base", "coffee_bean": "overlay",
                 "pumpkin": "armor"}.get(p.get("imitates") or p["type"], "main")
        held = p.get("bungee_state", "none")
        occupies = held != "rising" and p["state"] not in (
            "squished", "squash_rising", "squash_falling", "squash_done_falling")
        if full(state):
            check(p["type"] in FULL and p["width"] == (2 if p["type"] == "cob_cannon" else 1)
                  and (p["imitates"] in FULL[:40] if p["type"] == "imitater" else p["imitates"] is None)
                  and type(p["imitated"]) is bool, "Invalid form or footprint")
        if state.get("mode") == ENDLESS or full(state):
            check(held in ("none", "grabbed", "rising") and p["type_layer"] == layer
                  and p["occupied_layer"] == (layer if occupies else None)
                  and p["working"] is (occupies and held == "none" and not p["asleep"]
                                       and not p.get("wake_ticks") and p["type"] != "imitater"),
                  "Wrong plant activity")
        if occupies:
            for c in range(p["col"], p["col"] + p.get("width", 1)):
                expected[p["id"], c] = (p["row"], layer)
    check(len({p["id"] for p in state["plants"]}) == len(state["plants"]) and len(board["occupancy"]) == board["rows"],
          "Duplicate plant or wrong row count")
    if pool:
        check(board["terrain"] == [["water" if r in (2, 3) else "grass"] * 9 for r in range(6)],
              "Wrong pool terrain")
    for r, row in enumerate(board["occupancy"]):
        check(len(row) == board["cols"], "Wrong column count")
        for c, cell in enumerate(row):
            check(set(cell) == {"base", "main", "armor", "overlay"}, "Wrong layers")
            for layer, entity in cell.items():
                if entity is not None:
                    check(expected.pop((entity, c), None) == (r, layer), "Wrong occupancy reference")
    check(not expected, "Missing plant in occupancy")


def check_pool_facts(facts, state):
    """Recompute the optional summary from packet prices and occupied main-layer IDs."""
    sun = state["sun"]
    funds = sum(sun[key] for key in ("balance", "pending"))
    objects = [s["value_sun"] for s in state["collectible_sun"]]
    ids = {p["id"] for p in state["plants"] if p.get("working", True) and p["type"] in ("repeater", "peashooter")}
    lanes = {str(r): len(ids.intersection(cell["main"] for cell in row))
             for r, row in enumerate(state["board"]["occupancy"])}
    check(equal(facts, dict(payable_sun=funds, uncollected_sun_values=objects,
                            uncollected_sun_total=sum(objects), sustained_shooters_by_row=lanes,
                            sun_shortfall_by_card={p["seed"]: max(p["cost_sun"] - funds, 0)
                                                  for p in state["seed_packets"]})), "Wrong pool facts")


def compact_choices(prompt, state):
    """Expand both compact versions from the trace without importing the encoder or game."""
    view = prompt["state"]
    if "facts" in prompt:
        check_pool_facts(prompt["facts"], state)
    for key in ("adventure_level", "phase", "tick", "tutorial", "sun", "wave"):
        check(equal(view[key], state[key]), f"Wrong {key}")
    if state.get("mode") in SURVIVAL_MODES:
        check(view["mode"] == state["mode"] and view["survival_stage"] == state["survival_stage"],
              "Wrong Survival model input")
    board = view["board"]
    terrain = [([row] * board["cols"] if isinstance(row, str) else row) for row in board["terrain"]]
    original_board = state["board"]
    spatial = "geometry" in board
    expected_board = {k: original_board[k] for k in ("rows", "cols", "terrain")}
    if state.get("mode") in TWO_FLAGS or full(state):
        expected_board["features"] = original_board["features"]
    layers = {}
    if spatial:
        expected_board["geometry"] = original_board.get("geometry")
        layers = {pid: layer for row in original_board.get("occupancy", []) for cell in row
                  for layer, pid in cell.items() if pid is not None}
    check(equal(dict(board, terrain=terrain), expected_board), "Wrong terrain or geometry")
    for field, original, columns in (
            ("cards", "seed_packets", "slot seed cost_sun active cooldown_ticks"),
            ("plants", "plants", "row col type hp state asleep"),
            ("zombies", "zombies", "row x_px y_px type state body helmet shield flying"),
            ("mowers", "mowers", "row type state x_px y_px"),
            ("tokens", "collectible_sun", "source value_sun x_px y_px")):
        expected = [{"source": None, **obj, **obj.get("health", {})} for obj in state[original]]
        if spatial and field == "plants":
            columns = "row col layer type hp state asleep"
            for item in expected:
                item["layer"] = layers.get(item["id"])
            if state.get("mode") == ENDLESS or full(state):
                columns += " id type_layer bungee_state working"
            if full(state):
                columns += " width imitates imitated state_ticks special_ticks shooting_ticks wake_ticks"
        if field == "cards" and full(state):
            columns += " imitates"
        if spatial and field == "zombies":
            columns = "row body_col x_px y_px type state water body helmet shield flying"
            if state.get("mode") in TWO_FLAGS or full(state):
                columns += " facing space eating chilled"
            if full(state):
                columns += " side frozen buttered"
            for item in expected:
                item.setdefault("body_col", None)
                item.setdefault("water", None)
        rows = [[obj[k] for k in columns.split()] for obj in expected]
        if field == "zombies" and state.get("mode") == ENDLESS:
            for values, obj in zip(rows, expected):
                if obj["type"] == "bungee":
                    values.extend([obj["target_col"], obj["target_plant_id"], obj["altitude_px"]])
        check(equal(view[field], rows), f"Wrong {field}")

    legal = prompt["legal_actions"]
    if state.get("loadout_control") == "agent":
        if state["phase"] == "seed_selection":
            check(legal == {} and equal(prompt["selection"], state["seed_selection"])
                  and list(prompt["plant_rules"]) == (FULL if full(state) else CANDIDATES), "Changed chooser or candidate rules")
            return []
        names = {p["type"] for p in state["plants"]} | {p["seed"] for p in state["seed_packets"]}
        if full(state):
            names.update(p["imitates"] for p in state["plants"] + state["seed_packets"] if p["imitates"])
        check("selection" not in prompt and sorted(names) == list(prompt["plant_rules"]), "Wrong battle facts")
    check(set(legal) <= {"wait", "plant", "collect_sun", "shovel", "fire_cob"}, "Unknown legal action")
    indexed = {}

    def add(index, **action):
        check(type(index) is int and index not in indexed, "Invalid or duplicate choice")
        indexed[index] = action

    if "wait" in legal:
        add(legal["wait"], type="wait")
    for slot, cells in legal.get("plant", {}).items():
        check(str(int(slot)) == slot and cells, "Invalid slot")
        for i, row, col in cells:
            add(i, type="plant", slot=int(slot), row=row, col=col)
    for i, token in legal.get("collect_sun", []):
        check(type(token) is int and 0 <= token < len(state["collectible_sun"]), "Invalid token")
        add(i, type="collect_sun", id=state["collectible_sun"][token]["id"])
    for start, uid in legal.get("fire_cob", []):
        check(full(state) and state["phase"] == "playing" and start == len(indexed)
              and any(p["id"] == uid and p["type"] == "cob_cannon" and p["working"]
                      and p["state"] == "cobcannon_ready" for p in state["plants"]), "Bad cannon group")
        for offset in range(54):
            add(start + offset, type="fire_cob", target_id=uid, row=offset // 9, col=offset % 9)
    shovel = legal.get("shovel", [])
    if shovel:
        check(state.get("shovel_available") and state["phase"] == "playing" and state["mode"] in SURVIVAL_MODES,
              "Unavailable shovel")
        plants = {p["id"]: p for p in state["plants"]}
        ids = []
        for i, seed, r, c, layer, *extra in shovel:
            check(i == len(indexed) and type(r) is int and type(c) is int and 0 <= r < 6 and 0 <= c < 9,
                  "Wrong shovel position")
            if state["mode"] == ENDLESS or full(state):
                occupied, uid = extra
                p = plants[uid]
                check([r, c, layer, occupied] == [p["row"], p["col"], p["type_layer"], p["occupied_layer"]],
                      "Wrong shovel target")
            else:
                check(not extra, "Unexpected shovel fields")
                uid = original_board["occupancy"][r][c].get(layer)
            check(uid in plants and plants[uid]["type"] == seed, "Wrong shovel layer or seed")
            add(i, type="shovel", target_id=uid)
            ids.append(uid)
        check(ids == sorted(set(ids)), "Shovel targets changed order")
    check(indexed and set(indexed) == set(range(len(indexed))), "Noncontiguous choices")
    return [indexed[i] for i in range(len(indexed))]


def preview_at(state, previous):
    """Reconstruct public provenance from engine observations alone."""
    if state["phase"] == "seed_selection":
        return dict(episode_id=state["episode_id"], stage=state["survival_stage"], source="seed_selection",
                    tick=state["tick"], revision=state["revision"],
                    enemy_preview=state["seed_selection"]["enemy_preview"])
    if previous and (previous["episode_id"], previous["stage"]) == (state["episode_id"], state["survival_stage"]):
        return previous
    return None


def check_stage_update(value, choosing):
    if not choosing and value in (None, "clear"):
        return
    check(isinstance(value, dict) and set(value) == {"target_lineup", "stage_goal", "build_order", "rethink_if"}
          and all(isinstance(text, str) and text.strip() and text.isprintable() and len(text) <= 300
                  and not re.search(r"\b(?:choices?|slots?)\s*(?:#|:|=|index)?\s*\d|(?:卡槽|槽位|选项)\s*\d", text, re.I)
                  for text in value.values()), "Invalid stage plan")


def check_compact_call(row, state, config, plan, preview=None, plan_stage=None, formation=None):
    inputs = row["input"]
    prompt = json.loads(inputs["prompt"])
    if "action_experience" in config:
        check(inputs.get("experience_prompt_version") == "action-experience-v1"
              and prompt.get("action_experience") == config["action_experience"]["text"],
              "Action experience differs from the recorded run")
    else:
        check("action_experience" not in prompt and "experience_prompt_version" not in inputs,
              "Unexpected action experience")
    choices = compact_choices(prompt, state)
    planning = config["planning"]
    choosing = state["phase"] == "seed_selection"
    memo = formation.profile.get("initial_strategy_memo") if formation and choosing else None
    check(prompt.get("initial_strategy_memo") == memo, "Unexpected or changed initial strategy memo")
    basis = (formation.profile["initial_goal_basis"] if formation and choosing
             and formation.profile.get("experience_transfer") and state["revision"] == 0 else None)
    check(prompt.get("initial_goal_basis") == basis, "Unexpected or changed initial goal basis")
    if formation and choosing:
        check(inputs.get("formation_input_version") == formation.profile["version"]
              and inputs["instructions"].endswith(formation.instructions())
              and "previous_stage" in prompt and equal(prompt["previous_stage"], formation.feedback(state)),
              "Formation review differs from recorded guide, rules or confirmed steps")
    else:
        check("formation_input_version" not in inputs and "previous_stage" not in prompt
              and (not formation or all(formation.profile[k] not in inputs["instructions"]
                                        for k in ("guide", "mechanics"))),
              "Unexpected formation review")
    if state.get("loadout_control") == "agent":
        if full(state):
            check(inputs["plant_rules_version"] == "pool-full-rules-v1"
                  and inputs["plant_encoding"] == "pool-full-layers-v1", "Wrong full input version")
        check(inputs["loadout_version"] == ("pool-loadout-v2" if full(state) else "pool-loadout-v1") and not planning
              and ("seed_ids" in inputs) == choosing, "Unexpected loadout format")
        if choosing:
            check(inputs["seed_ids"] == [n for n, c in choices_by_seed(state["seed_selection"]).items()
                                          if c["available"]], "Unexpected output enum")
    if state.get("mode") == ENDLESS:
        check(inputs["endless_rules"] == "pool-endless-rules-v1"
              and inputs["endless_encoding"] == "pool-endless-layers-v1", "Wrong Endless input version")
    elif state.get("mode") == HARD:
        check(inputs["hard_rules"] == "pool-hard-rules-v1" and inputs["hard_encoding"] == "pool-hard-layers-v1",
              "Unexpected Hard model input version")
    variants = ("pool-roles-v1", "pool-focus-v1", "pool-economy-v1")
    check(("facts" in prompt) == (config["prompt_version"] == "pool-economy-v1")
          and "question" not in prompt, "Unexpected facts or question in game request")
    versions = {"day-columns-v1": ("adventure-day-v3",), "lawn-layers-v2": ("adventure-spatial-v4", *variants)}
    if config["prompt_version"] in variants:
        check(state["adventure_level"] == 21 and not planning, "Invalid pool prompt configuration")
    check(config["prompt_version"] in versions[config["state_encoding"]]
          and ("geometry" in prompt["state"]["board"]) == (config["state_encoding"] == "lawn-layers-v2"),
          "Unsupported model input version")
    shovel = prompt["legal_actions"].get("shovel", [])
    if "shovel_available" in state:
        check(inputs["shovel_version"] == "pool-shovel-v1", "Unknown shovel version")
    check(inputs.get("first_shovel_choice") == (shovel[0][0] if shovel else None)
          and prompt.get("shovel_n_ticks_range") == ([1, 1000] if shovel else None)
          and inputs["min_ticks"] == (1 if shovel else config["min_ticks"]), "Wrong shovel budget")
    check(equal(row["legal_actions"], choices) and len(choices) == inputs["choice_count"]
          and row["elapsed_ns"] >= 0 and prompt["calls_left_including_this"] == config["max_calls"] - row["call"] + 1 > 0
          and 1 <= row["attempt"] <= 1 + config["max_retries"]
          and prompt["n_ticks_range"] == [config["min_ticks"], inputs["max_ticks"]]
          == [config["min_ticks"], config["max_ticks"]], "Wrong compact request")
    staged = "stage_planning" in config
    check(inputs["planning"] is planning and ("plan" in prompt) == planning
          and equal(row["plan_before"], plan), "Incorrect prior plan")
    if "journal" in config:
        from journal_contract import CONFIG, instructions
        check(staged and config["journal"] == inputs.get("journal") == CONFIG
              and inputs["instructions"].startswith(instructions()), "Journal contract mismatch")
    else:
        check("journal" not in inputs, "Unexpected journal")
    if staged:
        prior = None if plan is None else dict(stage=plan_stage, intent=plan)
        check(inputs["stage_prompt_version"] == "pool-stage-memory-v1"
              and inputs["stage_schema_version"] == "stage-plan-v1" and not planning
              and equal(row["plan_stage"], plan_stage) and equal(prompt["prior_plan"], prior)
              and equal(row["seen_preview"], preview) and equal(prompt["seen_preview"], preview),
              "Stage memory does not match observed facts or confirmed plan")
    else:
        check(prompt.get("plan") == plan and not ({"seen_preview", "prior_plan"} & prompt.keys())
              and "stage_schema_version" not in inputs and "stage_prompt_version" not in inputs,
              "Unexpected memory in request")
    budget = row["budget"]
    if budget is not None:
        estimate = budget.get("estimated_input")
        check(budget["output_reserve"] == config["max_output_tokens"] and budget["margin"] > 0
              and budget["capacity"] > 0, "Invalid context reserve")
        if estimate is None:
            check(row["error"] == "context_unavailable", "Missing preflight")
        else:
            fits = estimate + budget["margin"] + budget["output_reserve"] <= budget["capacity"]
            check(fits == (row["error"] != "context_budget"), "Wrong context decision")
    elif config["backend"] == "apple_foundation_models":
        check(row["error"] and row["error"] not in ("context_budget", "context_unavailable"), "Missing budget")
    if row["error"]:
        check(row["plan_proposed"] is None, "Proposal accepted on failed call")
        return None
    output = json.loads(row["output"])
    if config.get("continuous_strategy") and inputs.get("strategic_review"):
        from strategy_memory import contract, valid
        check(valid(output.pop("strategy"), contract(choosing)), "Invalid strategy")
        if config.get("milestone"):
            output.pop("milestone",None)
    if "journal" in config:
        from journal_contract import valid
        check("journal" in output and valid(output.pop("journal")), "Invalid journal")
    if staged:
        check("stage_plan" in output and equal(output["stage_plan"], row["plan_proposed"]),
              "Missing or changed stage proposal")
        check_stage_update(output.pop("stage_plan"), choosing)
    if choosing:
        check(set(output) == {"seeds", "n_ticks"} and type(output["n_ticks"]) is int
              and 100 <= output["n_ticks"] <= 1000 and (staged or row["plan_proposed"] is None), "Invalid loadout output")
        return [], seed_action(state, output["seeds"]), output["n_ticks"]
    proposal = output.get("plan")
    check(set(output) == ({"choice", "n_ticks", "plan"} if planning else {"choice", "n_ticks"})
          and (staged or proposal == row["plan_proposed"])
          and (not planning or isinstance(proposal, str) and proposal.isprintable()
               and len(proposal) <= config["plan_limit"]), "Invalid proposal")
    choice, ticks = output["choice"], output["n_ticks"]
    check(type(choice) is int and 0 <= choice < len(choices) and type(ticks) is int
          and (1 if choices[choice]["type"] == "shovel" else config["min_ticks"]) <= ticks <= inputs["max_ticks"],
          "Invalid indexed decision")
    return choices, choices[choice], ticks


def check_call(row, state, config, plan=None, preview=None, plan_stage=None, formation=None):
    if "state_encoding" in config:
        return check_compact_call(row, state, config, plan, preview, plan_stage, formation)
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


PLAN_WARNINGS = {"plan_missing", "plan_invalid", "plan_stage_invalid", "plan_episode_mismatch"}


def imported_memory(start):
    """Old logs only contain the source receipt. New logs also report the actual import."""
    if "checkpoint_import" in start:
        return start["checkpoint_import"]["memory"]
    return start["resumed_from"]["memory"]


def check_import(start, stored, preview, source_preview):
    # Independently check the import, including the difference between an unknown
    # preview and a known empty one. Never infer that the model saw it before a call.
    cached = stored if isinstance(stored, dict) else {}
    prior = cached.get("prior_plan")
    issues = []
    if prior is None:
        issues.append("plan_missing")
    elif not isinstance(prior, dict) or set(prior) != {"stage", "intent"}:
        issues.append("plan_invalid")
    elif type(prior["stage"]) is not int or not 0 <= prior["stage"] <= preview["stage"]:
        issues.append("plan_stage_invalid")
    else:
        try:
            check_stage_update(prior["intent"], True)
        except ValueError:
            issues.append("plan_invalid")
    if issues:
        prior = None
    if not equal(cached.get("seen_preview"), source_preview):
        issues.append("preview_rebuilt")
    expected = dict(seen_preview=preview, prior_plan=prior)
    check(equal(start["checkpoint_import"], dict(memory=expected, warnings=issues)),
          "Incorrect checkpoint import or missing warning")
    return prior


def checkpoint_proof(receipt, state, start, *, restoring):
    """Verify the public projection without loading native state or trusting the controller."""
    def fingerprint(value):
        raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return sha256(raw.encode()).hexdigest()

    manifest = receipt["manifest"]
    compat = manifest["compat"]
    old = manifest["boundary"]["episode_id"]
    current = state["episode_id"]

    def original(value):
        if isinstance(value, list):
            return [original(v) for v in value]
        if isinstance(value, dict):
            return {k: original(v) for k, v in value.items()}
        if isinstance(value, str) and (value == current or value.startswith(current + "-")):
            return old + value[len(current):]
        return value

    check(manifest["format"] == start["engine"]["checkpoint_format"] == "pool-repick-v1"
          and receipt["id"] == fingerprint(manifest)
          and set(manifest["sha256"]) == {"boundary.v4", "handoff.cbor", "controller.json"}
          and compat["engine_build"] == start["engine"]["engine_build"]
          and compat["engine_version"] == start["engine"]["engine_version"]
          and compat["engineering_fixture"] == start["engine"].get("engineering_fixture")
          and equal(compat["stage_planning"], start["config"]["stage_planning"])
          and compat["catalog"] == "full49-v1" and compat["fixture"] == start["fixture"]
          and compat["protocol"] == start["protocol"], "Checkpoint compatibility or fingerprint changed")
    if restoring:
        check(current == "cp" + start["run_id"] and current != old
              and manifest["run_id"] != start["run_id"], "Branch reused source identity")
    else:
        check(current == old and start["run_id"] == manifest["run_id"], "Wrong checkpoint owner")
    check(state["mode"] == ENDLESS and full(state) and state["phase"] == "seed_selection"
          and not state["terminal"]["done"] and state["wave"]["spawned"] == 0
          and state["wave"]["flags_completed"] == state["survival_stage"] * 2 > 0
          and equal(manifest["boundary"], dict(episode_id=old, tick=state["tick"], revision=state["revision"],
                    flags=state["wave"]["flags_completed"], stage=state["survival_stage"])),
          "Unexpected saved boundary")
    controller = dict(observation=original(state))
    if "memory" in receipt:
        controller["memory"] = receipt["memory"]
    check(fingerprint(controller) == manifest["sha256"]["controller.json"], "Checkpoint state or memory mismatch")
    preview = preview_at(state, None)
    if restoring and "checkpoint_import" in start:
        return check_import(start, receipt.get("memory"), preview, original(preview))
    # Published memory and pre-022B imports must already be usable.
    memory = receipt["memory"]
    check(equal(memory["seen_preview"], original(preview)), "Checkpoint preview mismatch")
    prior = memory["prior_plan"]
    if prior is not None:
        check_stage_update(prior["intent"], True)
        check(type(prior["stage"]) is int and 0 <= prior["stage"] <= state["survival_stage"],
              "Plan from wrong stage")
    return prior


def read_episodes(lines, *, through=None):
    active = pending = run_id = None
    seen = set()
    count = 0
    for line_no, line in enumerate(lines, 1):
        row = json.loads(line)
        kind = row["kind"]
        check(kind == "transition" or "plan_resolution" not in row, "Unconfirmed stage resolution")
        identity = row["run_id"], row["episode_index"], row["episode_id"]
        if kind == "episode_start":
            run_id = run_id or row["run_id"]
            check(active is None and identity[:2] == (run_id, count + 1), "Unexpected episode start")
            active = identity
            cap = row.get("budgets", {}).get("evaluation_flag_cap")
            start = row
            state = row["initial"]
            restored = row.get("resumed_from")
            check("checkpoint_import" not in row or restored, "Import without source receipt")
            settings = row.get("checkpointing", {})
            autosave = settings.get("autosave", False)
            awaiting_save = False
            checkpoint_warnings = []
            check(not state or bool(restored) == settings.get("restore_requested", False),
                  "Missing restore evidence")
            if state is not None:
                check(state["episode_id"] == identity[2] and identity[2] not in seen
                      and (restored or state["revision"] == 0) and not state["terminal"]["done"], "Invalid reset")
                check_spatial_state(state)
                if state["adventure_level"] == 21:
                    deck = [label(s) for s in state["seed_packets"]]
                    check(deck == ["peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad", "repeater"]
                          and row["fixture"] == dict(mode="adventure", fixture="adventure_pool", level=21)
                          and row["fixture_setup"] == dict(first_adventure=True, fixed_deck=deck,
                                                           purchases=[], selection="fixture"), "Wrong pool fixture")
                if state.get("mode") in SURVIVAL_MODES:
                    setup = row["fixture_setup"]
                    if state["mode"] == ENDLESS:
                        check(setup["target_flags"] is None and setup["stages"] is None
                              and setup["waves_per_stage"] == 20 and (cap is None or
                              type(cap) is int and cap > 0 and cap % 2 == 0), "Invalid Endless fixture")
                    agent = state.get("loadout_control") == "agent"
                    fixture = "pool_survival_agent_10" if agent else "pool_survival_fixed_10"
                    if full(state):
                        fixture = "pool_survival_full_10"
                        check(setup["plant_catalog"] == "full49-v1" and "fire_cob" in row["engine"]["step_actions"],
                              "Missing catalog or fire action")
                    check(state["phase"] == ("seed_selection" if agent else "playing")
                          and state["wave"]["spawned"] == 0 and (restored or
                          state["survival_stage"] == 0 and state["sun"] == dict(balance=50, pending=0))
                          and row["fixture"] == dict(mode=state["mode"], fixture=fixture)
                          and setup["fixed_deck"] == (None if agent else DECK)
                          and setup["selection"] == ("agent" if agent else "fixture")
                          and (not agent or setup["candidates"] == (FULL if full(state) else CANDIDATES))
                          and setup["slots"] == 10 and setup["unlocked_seeds"] == 49
                          and setup["finished_adventure"] == 1 and setup["purchases"]["packet_upgrade"] == 4
                          and setup["purchases"]["imitater"] == 1 and not setup["purchases"].get("pool_cleaner"),
                          "Wrong Survival fixture")
                seen.add(identity[2])
            install = None
            steps = ticks = decisions = decision_ns = 0
            llm = row["agent"] == "llm"
            config = row["config"]
            last_events = ()
            previous_public = None
            from spatial_history import History, VERSION, RANGE, SPLASH, fragment, size
            strategy = None
            if config.get("continuous_strategy"):
                from strategy_memory import StrategyMemory
                strategy = StrategyMemory(config.get("milestone"))
            history = History(config["spatial_history"]) if "spatial_history" in config else None
            check(config.get("melon_range",RANGE)==RANGE,
                  "Unknown spatial extension")
            if "mechanics" in config:
                from knowledge.integration import verify
                check("stage_planning" in config and verify(config["mechanics"]), "Invalid frozen mechanics")
            if "action_experience" in config:
                experience = config["action_experience"]
                metadata = ("version", "source_review", "method_version", "model", "reasoning_effort",
                            "text", "source_sha256", "input_sha256", "text_sha256")
                check(llm and config["backend"] == "codex_cli" and "state_encoding" in config
                      and isinstance(experience, dict) and experience.keys() == set(metadata)
                      and all(isinstance(v, str) and v.strip() for v in experience.values())
                      and all(re.fullmatch("[0-9a-f]{64}", experience[k]) for k in ("input_sha256", "source_sha256"))
                      and sha256(experience["text"].encode()).hexdigest() == experience["text_sha256"],
                      "Invalid recorded action experience")
            staged = "stage_planning" in config
            formation = None
            if "formation_review" in config:
                check(staged, "Formation review without stage planning")
                formation = FormationReview(config["formation_review"])
            if staged:
                check(llm and config["backend"] == "codex_cli" and not config["planning"]
                      and config["max_retries"] == 0 and config["state_encoding"] == "lawn-layers-v2"
                      and config["prompt_version"] == "adventure-spatial-v4"
                      and row["fixture"] == dict(mode=ENDLESS, fixture="pool_survival_full_10")
                      and equal(config["stage_planning"], dict(prompt_version="pool-stage-memory-v1",
                          schema_version="stage-plan-v1", field_limit=300, total_limit=1200)),
                      "Invalid stage planning configuration")
            preview = plan_stage = None
            plan = "" if llm and config.get("planning") else None
            check(not settings or staged, "Checkpoint requires stage memory")
            if restored:
                prior = checkpoint_proof(restored, state, start, restoring=True)
                if start.get("checkpoint_import", {}).get("warnings"):
                    checkpoint_warnings.append(dict(operation="load", id=restored["id"],
                                                    warnings=start["checkpoint_import"]["warnings"]))
                preview = preview_at(state, None)
                if prior:
                    plan, plan_stage = prior["intent"], prior["stage"]
            if row.get("agent_memory"):
                from agent_memory import replay_state
                history, last_events, previous_public = replay_state(row, formation)
                if strategy:
                    strategy = StrategyMemory.restore(row["agent_memory"]["data"],state)
            proposal = None
            usage = {}
            physical = 0
            calls = retries = attempt = 0
            errors = Counter()
            accepted = None
            continue
        check(active == identity, f"Wrong episode at line {line_no}")
        if cap and state and state["phase"] == "seed_selection" and state["wave"]["flags_completed"] >= cap:
            check(kind in ("episode_end", "checkpoint_saved"), "Request after flag limit")
        check(not awaiting_save or kind in ("checkpoint_saved", "episode_end"), "Skipped checkpoint")
        if kind == "checkpoint_saved":
            check(awaiting_save and not pending and not accepted, "Unexpected checkpoint")
            receipt = row["checkpoint"]
            prior = checkpoint_proof(receipt, state, start, restoring=False)
            manifest = receipt["manifest"]
            issues = manifest.get("warnings", [])
            check(isinstance(issues, list)
                  and all(isinstance(code, str) and code in PLAN_WARNINGS | {"preview_rebuilt"} for code in issues)
                  and issues.count("preview_rebuilt") <= 1 and len(issues) - issues.count("preview_rebuilt") <= 1,
                  "Invalid checkpoint warnings")
            if issues:
                checkpoint_warnings.append(dict(operation="save", id=receipt["id"], warnings=issues))
            if PLAN_WARNINGS.intersection(issues):
                check(prior is None, "Discarded plan was saved")
                plan = plan_stage = None
            check(equal(prior, None if plan is None else dict(stage=plan_stage, intent=plan))
                  and equal(receipt["memory"]["seen_preview"], preview), "Saved unconfirmed memory")
            ancestry = [] if not restored else restored["manifest"]["history"] + [dict(
                id=restored["id"], run_id=restored["manifest"]["run_id"], spent=restored["manifest"]["spent"])]
            spent = manifest["spent"]
            check(equal(ancestry, manifest["history"]) and manifest["start_flags"] == start["initial"]["wave"]["flags_completed"]
                  and (spent["model_calls"], spent["decisions"], spent["ticks"], spent["steps"]) ==
                  (calls, decisions, ticks, steps) and equal(usage, spent["token_usage"])
                  and 0 <= spent["elapsed_s"] <= row["episode_elapsed_s"], "Incorrect checkpoint costs")
            if through and receipt["id"] == through:
                yield receipt
                return
            awaiting_save = False
            continue
        if kind == "model_call":
            calls += 1
            attempt += 1
            retries += int(attempt > 1)
            check(llm and pending is None and accepted is None and row["call"] == calls
                  and row["index"] == decisions + 1 and row["attempt"] == attempt, "Unexpected model call")
            if staged:
                preview = preview_at(state, preview)
            if "transport_v1" in config:
                from pvz_ai.transport_retry import audit
                physical = audit(config["transport_v1"],row,physical)
            req = row["input"]
            visible = json.loads(req["prompt"])
            if strategy:
                expected = strategy.context(state)
                check(all(visible.get(k)==expected.get(k) for k in
                          ("strategy_memory","resources","review_context","milestones")) and
                      req.get("milestone")==((config.get("milestone") or {}).get("format")
                                             if strategy.reason(state) else None) and
                      bool(req.get("strategic_review")) == bool(strategy.reason(state)), "Strategy mismatch")
                strategy_reply = json.loads(row["output"]) if not row["error"] else None
            if history and history.steps and (state["phase"]=="seed_selection" or
                                               (strategy and strategy.reason(state))):
                summary = history.summary(state)
                check(equal(visible.get("spatial_history"),summary) and req.get("history_receipt")==dict(
                    version=history.version,step=history.steps,bytes=size(fragment(summary)),omitted=summary["omitted"]), "Spatial history")
            else:
                check("spatial_history" not in visible and "history_receipt" not in req, "Unexpected history")
            melon = "melon_range" in config and bool({"melon_pult","winter_melon"} & visible.get("plant_rules",{}).keys())
            check((req.get("melon_range")==RANGE and SPLASH in req["instructions"]) if melon else
                  "melon_range" not in req, "Melon range")
            if "mechanics" in config or "mechanics" in row["input"]:
                from knowledge.integration import replay
                check(replay(row["input"], config.get("mechanics"), state, last_events, preview,
                             row["legal_actions"], previous_public),
                      "Mechanics differ from public state or frozen profile")
            accepted = check_call(row, state, config, plan, preview, plan_stage, formation)
            proposal = row.get("plan_proposed")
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
            check_cannon_actions(state, row["legal_actions"])
            targets = [a["target_id"] for a in row["legal_actions"] if a["type"] == "shovel"]
            if targets:
                check(state["mode"] in SURVIVAL_MODES and state["phase"] == "playing" and state.get("shovel_available")
                      and targets == sorted(set(targets)) and set(targets) <= {p["id"] for p in state["plants"] if p["state"] != "squished"}
                      and equal(row["legal_actions"][-len(targets):],
                                [dict(type="shovel", target_id=uid) for uid in targets]),
                      "Invalid shovel action suffix")
            decisions += 1
            if state["phase"] == "seed_selection":
                names = [label(card) for card in row["action"]["seeds"]]
                selection = seed_action(state, names, row["action"]["accept_warnings"])
                valid = row["legal_actions"] == [] and equal(row["action"], selection)
                install = {n: c["on_install_ticks"] for n, c in choices_by_seed(state["seed_selection"]).items()}
            else:
                valid = any(equal(row["action"], a) for a in row["legal_actions"])
                if state["phase"] == "starting":
                    check(row["legal_actions"] == [{"type": "wait"}], "Action during entry")
            check(row["index"] == decisions and valid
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
            check_spatial_state(after)
            executed = row["executed_ticks"]
            check(pending and pending["index"] == row["index"]
                  and 0 < executed <= row["requested_ticks"] == pending["requested_ticks"]
                  and after["episode_id"] == identity[2] and after["revision"] == state["revision"] + 1
                  and after["tick"] == state["tick"] + executed, "Broken step accounting")
            check(after["terminal"]["done"] == (row["stop_reason"] == "terminal"),
                  "Unexpected step boundary")
            if state.get("mode") in SURVIVAL_MODES:
                check_survival_boundary(state, after, row, pending["action"])
                if state.get("loadout_control") == "agent":
                    expected = ([label(s) for s in pending["action"]["seeds"]] if state["phase"] == "seed_selection"
                                else [label(s) for s in state["seed_packets"]])
                    actual = (after["seed_selection"]["previous"] if after["phase"] == "seed_selection"
                              else [label(s) for s in after["seed_packets"]])
                    check(expected == actual, "Selection order changed")
                    if row["stop_reason"] == "stage_started":
                        # SeedPacket::Update runs once on the entry tick. It does
                        # not decrement carried counters during chooser animations.
                        check(install is not None, "No chooser before entry")
                        for card in after["seed_packets"]:
                            left = max(0, install[label(card)] - 1)
                            check(type(card["cooldown_ticks"]) is int and card["cooldown_ticks"] == left
                                  and card["active"] is (left == 0), "Wrong entry cooldown by seed")
                        install = None
            check(("plan_resolution" in row) == staged, "Missing or unexpected stage resolution")
            if staged:
                cancelled = any(e["type"] == "cob_cancelled" for e in row["events"])
                operation = "keep" if proposal is None else "clear" if proposal == "clear" else "replace"
                committed = not cancelled and operation != "keep"
                check("plan_commit" not in row and equal(row["plan_resolution"],
                      dict(call=calls, operation=operation, committed=committed, cancelled=cancelled,
                           stage=state["survival_stage"], revision=after["revision"], tick=after["tick"])),
                      "Incorrect stage confirmation")
                if committed:
                    plan = proposal if operation == "replace" else None
                    plan_stage = state["survival_stage"] if plan else None
                preview = preview_at(after, preview)
            elif plan is not None:
                check(equal(row["plan_commit"], {"call": calls, "plan": proposal}), "Incorrect plan commit")
                plan = proposal
            else:
                check("plan_commit" not in row, "Unexpected plan commit")
            if formation:
                formation.confirm(state, pending["action"], row)
            steps += 1
            ticks += executed
            last_events = row.get("events", ())
            if strategy:
                strategy.confirm(state,pending["action"],row,strategy_reply,row["plan_resolution"])
            if history:
                history.confirm(state,row)
            previous_public = state, (row.get("plan_resolution") or {}).get("committed", False)
            state, pending = after, None
            awaiting_save = autosave and state["phase"] == "seed_selection"
        elif kind == "episode_end":
            result = row["result"]
            if llm:
                check((calls, retries, dict(errors), usage) ==
                      (result["model_calls"], result["model_retries"], result["model_errors"], result["token_usage"]),
                      "Wrong model call totals")
            check((result["run_id"], result["episode_index"], result["episode_id"]) == active
                  and (result["steps"], result["ticks"], result["decisions"], result["decision_ns"])
                  == (steps, ticks, decisions, decision_ns), "Incorrect episode totals")
            check(equal(result.get("checkpoint_warnings", []), checkpoint_warnings),
                  "Checkpoint warnings differ from receipts")
            check(not awaiting_save or result["outcome"] == "error"
                  or result["reason"] in ("timeout", "wall_limit", "keyboard_interrupt"),
                  "Checkpoint missing at stop")
            if result["reason"] == "flag_limit":
                check(cap and state["mode"] == ENDLESS and state["phase"] == "seed_selection"
                      and not state["terminal"]["done"] and not state["wave"]["spawned"]
                      and state["survival_stage"] * 2 == state["wave"]["flags_completed"] == cap
                      and result["outcome"] == "interrupted" and not pending, "Wrong evaluation boundary")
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


def verify_bundles(path, directory):
    """Independently verify local file hashes for all save/load receipts in a checked trace."""
    with path.open(encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            if row["kind"] not in ("episode_start", "checkpoint_saved"):
                continue
            receipt = row.get("resumed_from") if row["kind"] == "episode_start" else row["checkpoint"]
            if not receipt:
                continue
            folder = directory / receipt["id"]
            files = receipt["manifest"]["sha256"]
            check(not folder.is_symlink() and folder.is_dir()
                  and set(files) == {"boundary.v4", "handoff.cbor", "controller.json"},
                  "Invalid bundle directory or manifest")
            for name, digest in {**files, "manifest.json": receipt["id"]}.items():
                file = folder / name
                check(not file.is_symlink() and file.is_file() and file.stat().st_size > 0
                      and sha256(file.read_bytes()).hexdigest() == digest, "Damaged " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--source", type=Path, help="Verify parent trajectory of this restored branch")
    parser.add_argument("--checkpoint-dir", type=Path, help="Also verify local bundles against the trace")
    args = parser.parse_args()
    try:
        if args.source:
            with args.source.open(encoding="utf-8") as stream:
                list(read_episodes(stream))
            with args.trajectory.open(encoding="utf-8") as stream:
                origin = json.loads(next(stream)).get("resumed_from")
            with args.source.open(encoding="utf-8") as stream:
                check(origin and sum(equal(origin, r["checkpoint"]) for r in map(json.loads, stream)
                                     if r["kind"] == "checkpoint_saved") == 1,
                      "Restore does not match parent receipt")
        with args.trajectory.open(encoding="utf-8") as stream:
            results = list(read_episodes(stream))
        if args.checkpoint_dir:
            verify_bundles(args.trajectory, args.checkpoint_dir)
        for result in results:
            print(json.dumps(result))
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError) as error:
        print(f"Invalid trajectory: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
