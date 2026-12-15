"""Supported protocol v1 fixtures, request shapes and response invariants."""

from .transport import require


FIXTURES = {1: "adventure_smoke", 4: "adventure_multi_lane", 21: "adventure_pool"}
POOL_DECK = ("peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad", "repeater")


def fixture_for_level(level):
    if type(level) is not int or level not in FIXTURES:
        raise ValueError("Expected Adventure level 1, 4 or 21")
    return {"mode": "adventure", "fixture": FIXTURES[level], "level": level}


FIXTURE = fixture_for_level(1)


def step_args(obs, action, ticks):
    return {"episode_id": obs["episode_id"], "revision": obs["revision"],
            "action": action, "n_ticks": ticks}


def check_hello(result, state):
    for key in ("engine_version", "engine_build"):
        require(isinstance(result.get(key), str) and result[key], f"Missing {key}")
    require(result.get("state") == state and result.get("modes") == ["adventure"]
            and result.get("adventure_levels") == list(FIXTURES)
            and result.get("capabilities") == ["reset", "observe", "get_legal_actions", "step"]
            and result.get("step_actions") == ["plant", "wait", "collect_sun"]
            and type(result.get("max_step_ticks")) is int and result["max_step_ticks"] == 1000,
            f"Unexpected handshake capabilities: {result!r}")


def check_types(obs):
    def integers(obj, *fields):
        require(all(type(obj[key]) is int for key in fields), f"Expected integer fields {fields}")

    integers(obs, "tick", "revision", "adventure_level")
    integers(obs["board"], "rows", "cols")
    grid = obs["board"]["geometry"]
    integers(grid, "left_px", "top_px", "cell_width_px", "cell_height_px")
    require(grid["cell_width_px"] > 0 and grid["cell_height_px"] > 0, "Invalid board pitch")
    integers(obs["sun"], "balance", "pending")
    integers(obs["wave"], "spawned", "total")
    require(isinstance(obs["episode_id"], str) and obs["episode_id"]
            and isinstance(obs["tutorial"], str) and type(obs["terminal"]["done"]) is bool,
            "Invalid episode, tutorial or terminal field")
    for key in ("plants", "seed_packets", "collectible_sun", "mowers", "zombies"):
        require(isinstance(obs[key], list), f"Expected array for {key}")
    for packet in obs["seed_packets"]:
        integers(packet, "slot", "cost_sun", "cooldown_ticks")
        require(type(packet["active"]) is bool, "Expected boolean active")
    for key in ("plants", "collectible_sun", "mowers", "zombies"):
        ids = [entity["id"] for entity in obs[key]]
        require(all(isinstance(item, str) and item for item in ids) and ids == sorted(set(ids)),
                f"Invalid or unordered {key} IDs")
        for entity in obs[key]:
            if key == "plants":
                integers(entity, "row", "col", "hp")
                require(type(entity["asleep"]) is bool, "Expected boolean asleep")
            else:
                integers(entity, "value_sun" if key == "collectible_sun" else "row")
                if key == "zombies":
                    require(entity["water"] in ("dry", "entering", "in_pool", "leaving")
                            and all(type(entity[k]) in (float, int) for k in ("body_col", "body_x_px"))
                            and entity["body_col"] == (entity["body_x_px"] - grid["left_px"]) / grid["cell_width_px"] - 0.5,
                            "Invalid zombie position or water state")
                    integers(entity["health"], "body", "helmet", "shield", "flying")
                    require(isinstance(entity["state"], str) and isinstance(entity["type"], str),
                            "Expected zombie state and type strings")
                require(all(type(entity[k]) in (int, float) for k in ("x_px", "y_px")),
                        "Expected numeric pixel coordinates")

    if obs["adventure_level"] == 21:
        require(tuple(card["seed"] for card in obs["seed_packets"]) == POOL_DECK
                and [card["slot"] for card in obs["seed_packets"]] == list(range(len(POOL_DECK))),
                "Unexpected pool deck")
    phase = obs["phase"]
    terminal = phase in ("won", "lost")
    require(phase in ("playing", "finishing", "won", "lost")
            and obs["mode"] == "adventure" and obs["adventure_level"] in FIXTURES
            and obs["revision"] >= 0 and obs["tick"] >= 0
            and obs["terminal"]["done"] is terminal
            and obs["terminal"]["outcome"] == (phase if terminal else None),
            "Unexpected lifecycle or result")


def valid_action(action):
    if not isinstance(action, dict):
        return False
    kind = action.get("type")
    if kind == "wait":
        return set(action) == {"type"}
    if kind == "plant":
        return set(action) == {"type", "slot", "row", "col"} and all(
            type(action[key]) is int and -(2**31) <= action[key] < 2**31
            for key in ("slot", "row", "col"))
    if kind == "collect_sun":
        return set(action) == {"type", "id"} and isinstance(action["id"], str) and bool(action["id"])
    return False


def check_step(old, result, ticks):
    new = result["observation"]
    executed = result["executed_ticks"]
    require(type(result["requested_ticks"]) is int and result["requested_ticks"] == ticks
            and type(executed) is int and 0 < executed <= ticks
            and new["tick"] - old["tick"] == executed and new["revision"] == old["revision"] + 1
            and new["episode_id"] == old["episode_id"] and result["events"] == [],
            "Invalid step accounting")
    if new["terminal"]["done"]:
        stop = "terminal"
    elif new["phase"] == "finishing" and old["phase"] == "playing":
        stop = "finishing"
    else:
        require(new["phase"] == old["phase"] and executed == ticks, "Unexpected phase or short step")
        stop = "budget"
    require(result["stop_reason"] == stop, "Incorrect stop reason")
