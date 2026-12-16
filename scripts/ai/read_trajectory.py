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


SURVIVAL = "pool_survival_normal"
DECK = ["peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad",
        "repeater", "cattail", "gatling_pea", "tall_nut", "jalapeno"]


def check_survival_boundary(before, after, step):
    """A step can stop at either edge of the countdown + chooser, including mid-repick budgets."""
    a, b = before["phase"], after["phase"]
    stage, next_stage = before["survival_stage"], after["survival_stage"]
    flags, held = before["wave"]["flags_completed"], after["wave"]["flags_completed"]
    check(after["mode"] == SURVIVAL and next_stage in (stage, stage + 1)
          and (next_stage == stage or a == "stage_transition")
          and flags <= held <= flags + 1, "Invalid Survival continuation")
    if b == "lost" or (a, b) == ("finishing", "won"):
        reason = "terminal"
    elif (a, b) == ("playing", "stage_transition"):
        check(held == stage + 1, "Missing intermediate flag")
        reason = "stage_transition"
    elif (a, b) == ("stage_transition", "playing"):
        check(next_stage == flags, "Wrong stage after chooser")
        reason = "stage_started"
    elif (a, b) == ("playing", "finishing"):
        reason = "finishing"
    else:
        check(a == b and step["executed_ticks"] == step["requested_ticks"], "Unexpected short step")
        reason = "budget"
    check(step["stop_reason"] == reason, "Wrong Survival boundary")


def check_spatial_state(state):
    """Validate native geometry and the one-to-one occupancy links in a live-format snapshot."""
    board = state["board"]
    survival = state.get("mode") == SURVIVAL
    pool = state["adventure_level"] == 21 or survival
    if survival:
        stage, wave, phase = state["survival_stage"], state["wave"], state["phase"]
        flags = wave["flags_completed"]
        check(state["adventure_level"] is None and 0 <= stage <= 4
              and wave["total"] == 10 and 0 <= wave["spawned"] <= 10
              and flags in (stage, stage + 1) and (flags == stage or wave["spawned"] == 10)
              and (phase != "playing" or flags == stage)
              and (phase != "stage_transition" or 1 <= flags <= 4)
              and (phase not in ("finishing", "won") or stage == 4 and wave["spawned"] == 10)
              and (phase != "won" or flags == 5)
              and state["terminal"]["done"] == (phase in ("won", "lost"))
              and [(s["slot"], s["seed"]) for s in state["seed_packets"]] == list(enumerate(DECK)),
              "Wrong Survival progress or deck")
    if "geometry" not in board and not pool:
        return  # Older day fixtures did not expose body centers.
    grid = board["geometry"]
    check(grid == dict(left_px=40, top_px=80, cell_width_px=80, cell_height_px=85 if pool else 100)
          and board["rows"] == (6 if pool else 5) and board["cols"] == 9, "Unexpected board geometry")
    for z in state["zombies"]:
        check(0 <= z["row"] < board["rows"] and abs(z["body_col"] - (z["body_x_px"] - 80) / 80) < 1e-12
              and z["water"] in ("dry", "entering", "in_pool", "leaving"), "Wrong zombie coordinates")
    expected = {p["id"]: (p["row"], p["col"], "base" if p["type"] == "lily_pad" else "main")
                for p in state["plants"]}
    check(len(expected) == len(state["plants"]) and len(board["occupancy"]) == board["rows"],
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
                    check(expected.pop(entity, None) == (r, c, layer), "Wrong occupancy reference")
    check(not expected, "Missing plant in occupancy")


def check_pool_facts(facts, state):
    """Recompute the optional summary from packet prices and occupied main-layer IDs."""
    sun = state["sun"]
    funds = sum(sun[key] for key in ("balance", "pending"))
    objects = [s["value_sun"] for s in state["collectible_sun"]]
    ids = {p["id"] for p in state["plants"] if p["type"] in ("repeater", "peashooter")}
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
    if state.get("mode") == SURVIVAL:
        check(view["mode"] == SURVIVAL and view["survival_stage"] == state["survival_stage"],
              "Wrong Survival model input")
    board = view["board"]
    terrain = [([row] * board["cols"] if isinstance(row, str) else row) for row in board["terrain"]]
    original_board = state["board"]
    spatial = "geometry" in board
    expected_board = {k: original_board[k] for k in ("rows", "cols", "terrain")}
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
                item["layer"] = layers[item["id"]]
        if spatial and field == "zombies":
            columns = "row body_col x_px y_px type state water body helmet shield flying"
            for item in expected:
                item.setdefault("body_col", None)
                item.setdefault("water", None)
        check(equal(view[field], [[obj[k] for k in columns.split()] for obj in expected]), f"Wrong {field}")

    legal = prompt["legal_actions"]
    check(set(legal) <= {"wait", "plant", "collect_sun"}, "Unknown legal action")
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
    check(indexed and set(indexed) == set(range(len(indexed))), "Noncontiguous choices")
    return [indexed[i] for i in range(len(indexed))]


def check_compact_call(row, state, config, plan):
    inputs = row["input"]
    prompt = json.loads(inputs["prompt"])
    choices = compact_choices(prompt, state)
    planning = config["planning"]
    variants = ("pool-roles-v1", "pool-focus-v1", "pool-economy-v1")
    check(("facts" in prompt) == (config["prompt_version"] == "pool-economy-v1")
          and "question" not in prompt, "Unexpected facts or question in game request")
    versions = {"day-columns-v1": ("adventure-day-v3",), "lawn-layers-v2": ("adventure-spatial-v4", *variants)}
    if config["prompt_version"] in variants:
        check(state["adventure_level"] == 21 and not planning, "Invalid pool prompt configuration")
    check(config["prompt_version"] in versions[config["state_encoding"]]
          and ("geometry" in prompt["state"]["board"]) == (config["state_encoding"] == "lawn-layers-v2"),
          "Unsupported model input version")
    check(equal(row["legal_actions"], choices) and len(choices) == inputs["choice_count"]
          and row["elapsed_ns"] >= 0 and prompt["calls_left_including_this"] == config["max_calls"] - row["call"] + 1 > 0
          and 1 <= row["attempt"] <= 1 + config["max_retries"]
          and prompt["n_ticks_range"] == [inputs["min_ticks"], inputs["max_ticks"]]
          == [config["min_ticks"], config["max_ticks"]], "Wrong compact request")
    check(inputs["planning"] is planning and ("plan" in prompt) == planning
          and prompt.get("plan") == plan == row["plan_before"], "Incorrect prior plan")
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
    proposal = output.get("plan")
    check(set(output) == ({"choice", "n_ticks", "plan"} if planning else {"choice", "n_ticks"})
          and proposal == row["plan_proposed"]
          and (not planning or isinstance(proposal, str) and proposal.isprintable()
               and len(proposal) <= config["plan_limit"]), "Invalid proposal")
    choice, ticks = output["choice"], output["n_ticks"]
    check(type(choice) is int and 0 <= choice < len(choices) and type(ticks) is int
          and inputs["min_ticks"] <= ticks <= inputs["max_ticks"], "Invalid indexed decision")
    return choices, choices[choice], ticks


def check_call(row, state, config, plan=None):
    if "state_encoding" in config:
        return check_compact_call(row, state, config, plan)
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
                check_spatial_state(state)
                if state["adventure_level"] == 21:
                    deck = [s["seed"] for s in state["seed_packets"]]
                    check(deck == ["peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad", "repeater"]
                          and row["fixture"] == dict(mode="adventure", fixture="adventure_pool", level=21)
                          and row["fixture_setup"] == dict(first_adventure=True, fixed_deck=deck,
                                                           purchases=[], selection="fixture"), "Wrong pool fixture")
                if state.get("mode") == SURVIVAL:
                    setup = row["fixture_setup"]
                    check(state["survival_stage"] == 0 and state["wave"]["spawned"] == 0
                          and state["sun"] == dict(balance=50, pending=0)
                          and row["fixture"] == dict(mode=SURVIVAL, fixture="pool_survival_fixed_10")
                          and setup["fixed_deck"] == DECK and setup["selection"] == "fixture"
                          and setup["slots"] == 10 and setup["unlocked_seeds"] == 49
                          and setup["finished_adventure"] == 1 and setup["purchases"]["packet_upgrade"] == 4
                          and setup["purchases"]["imitater"] == 1 and not setup["purchases"].get("pool_cleaner"),
                          "Wrong Survival fixture")
                seen.add(identity[2])
            steps = ticks = decisions = decision_ns = 0
            llm = row["agent"] == "llm"
            config = row["config"]
            plan = "" if llm and config.get("planning") else None
            proposal = None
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
            accepted = check_call(row, state, config, plan)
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
            check_spatial_state(after)
            executed = row["executed_ticks"]
            check(pending and pending["index"] == row["index"]
                  and 0 < executed <= row["requested_ticks"] == pending["requested_ticks"]
                  and after["episode_id"] == identity[2] and after["revision"] == state["revision"] + 1
                  and after["tick"] == state["tick"] + executed, "Broken step accounting")
            check(after["terminal"]["done"] == (row["stop_reason"] == "terminal"),
                  "Unexpected step boundary")
            if state.get("mode") == SURVIVAL:
                check_survival_boundary(state, after, row)
            if plan is not None:
                check(equal(row["plan_commit"], {"call": calls, "plan": proposal}), "Incorrect plan commit")
                plan = proposal
            else:
                check("plan_commit" not in row, "Unexpected plan commit")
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
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError) as error:
        print(f"Invalid trajectory: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
