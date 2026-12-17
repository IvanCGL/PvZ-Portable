"""Supported protocol v1 fixtures, request shapes and response invariants."""

from .transport import require, same_json


FIXTURES = {1: "adventure_smoke", 4: "adventure_multi_lane", 21: "adventure_pool"}
POOL_DECK = ("peashooter", "sunflower", "cherry_bomb", "wall_nut", "lily_pad", "repeater")
SURVIVAL = "pool_survival_normal"
HARD = "pool_survival_hard"
ENDLESS = "pool_survival_endless"
TWO_FLAGS = (HARD, ENDLESS)
SURVIVAL_MODES = (SURVIVAL, *TWO_FLAGS)
HARD_TYPES = frozenset("""normal flag conehead pole_vaulter buckethead newspaper screen_door football
dancer backup_dancer ducky_tube snorkel zamboni bobsled dolphin_rider jack_in_the_box balloon digger
pogo ladder catapult gargantuar imp""".split())
ENDLESS_TYPES = HARD_TYPES | {"bungee", "redeye_gargantuar"}
SURVIVAL_FIXTURE = {"mode": SURVIVAL, "fixture": "pool_survival_fixed_10"}
SURVIVAL_DECK = POOL_DECK + ("cattail", "gatling_pea", "tall_nut", "jalapeno")
AGENT_FIXTURE = {"mode": SURVIVAL, "fixture": "pool_survival_agent_10"}
HARD_FIXTURE = dict(AGENT_FIXTURE, mode=HARD)
ENDLESS_FIXTURE = dict(AGENT_FIXTURE, mode=ENDLESS)
AGENT_FIXTURES = (AGENT_FIXTURE, HARD_FIXTURE, ENDLESS_FIXTURE)
CANDIDATES = tuple(sorted(SURVIVAL_DECK + ("twin_sunflower", "torchwood", "snow_pea", "melon_pult",
                                           "winter_melon", "pumpkin")))
SHOP_SEEDS = ("gatling_pea", "twin_sunflower", "gloom_shroom", "cattail", "winter_melon",
              "gold_magnet", "spikerock", "cob_cannon", "imitater")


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
    require(result.get("state") == state and result.get("modes") in (["adventure"], ["adventure", SURVIVAL],
                                                                   ["adventure", SURVIVAL, HARD], ["adventure", *SURVIVAL_MODES])
            and result.get("adventure_levels") == list(FIXTURES)
            and result.get("capabilities") == ["reset", "observe", "get_legal_actions", "step"]
            and result.get("step_actions") in (["plant", "wait", "collect_sun"],
                                               ["plant", "wait", "collect_sun", "select_seeds"],
                                               ["plant", "wait", "collect_sun", "select_seeds", "shovel"])
            and type(result.get("max_step_ticks")) is int and result["max_step_ticks"] == 1000,
            f"Unexpected handshake capabilities: {result!r}")


def check_two_flag_state(obs):
    board, wave = obs["board"], obs["wave"]
    endless = obs["mode"] == ENDLESS
    require(obs.get("observation_version") == ("pool-endless-v1" if endless else "pool-hard-v1")
            and obs.get("loadout_control") == "agent" and (board["rows"], board["cols"]) == (6, 9)
            and same_json(wave["target_flags"], None if endless else 10), "Wrong fixture or version")
    require(isinstance(board["features"], list), "Expected features")
    for item in board["features"]:
        require(type(item["row"]) is int and 0 <= item["row"] < 6, "Invalid feature row")
        if item["type"] == "ladder":
            require(type(item["col"]) is int and 0 <= item["col"] < 9, "Invalid ladder")
        else:
            col = item["first_col"]
            require(item["type"] == "ice" and type(item["left_px"]) is int
                    and 0 <= item["left_px"] < item["right_px"] == 800
                    and (col is None or type(col) is int and 0 <= col < 9), "Invalid ice track")
    plants = {p["id"]: p for p in obs["plants"]}
    for z in obs["zombies"]:
        if endless and z["type"] == "bungee":
            uid = z["target_plant_id"]
            require(type(z["target_col"]) is int and 0 <= z["target_col"] < 9
                    and type(z["altitude_px"]) in (int, float), "Invalid bungee target")
            if uid is not None:
                p = plants.get(uid)
                require(p and (p["row"], p["col"]) == (z["row"], z["target_col"])
                        and p["bungee_state"] in ("grabbed", "rising")
                        and z["state"] not in ("bungee_diving", "bungee_diving_screaming", "bungee_at_bottom"),
                        "Invalid bungee hold")
        require(z["type"] in (ENDLESS_TYPES if endless else HARD_TYPES) and z["facing"] in ("left", "right")
                and z["space"] in ("ground", "underground", "air", "submerged", "off_ground")
                and type(z["eating"]) is bool and type(z["chilled"]) is bool and 0 <= z["row"] < 6,
                "Invalid Pool Survival zombie")
    links = {}
    for p in obs["plants"]:
        layer = {"pumpkin": "armor", "lily_pad": "base"}.get(p["type"], "main")
        occupied = p["state"] != "squished"
        if endless:
            status = p["bungee_state"]
            occupied = occupied and status != "rising"
            require(status in ("none", "grabbed", "rising") and p["type_layer"] == layer
                    and p["occupied_layer"] == (layer if occupied else None)
                    and p["working"] is (occupied and status == "none" and not p["asleep"]),
                    "Invalid plant activity or layer")
        if occupied:
            links[p["id"]] = (p["row"], p["col"], layer)
    for r, row in enumerate(board["occupancy"]):
        for c, cell in enumerate(row):
            for layer, uid in cell.items():
                if uid is not None:
                    require(links.pop(uid, None) == (r, c, layer), "Invalid occupied layer")
    require(not links, "Missing plant occupancy link")


def check_types(obs):
    def integers(obj, *fields):
        require(all(type(obj[key]) is int for key in fields), f"Expected integer fields {fields}")

    integers(obs, "tick", "revision")
    survival = obs["mode"] in SURVIVAL_MODES
    if survival:
        integers(obs, "survival_stage")
        integers(obs["wave"], "flags_completed")
        stage, wave, phase = obs["survival_stage"], obs["wave"], obs["phase"]
        integers(wave, "spawned", "total")
        flags, spawned = wave["flags_completed"], wave["spawned"]
        per = 2 if obs["mode"] in TWO_FLAGS else 1
        # Native GetSurvivalFlagsCompleted withholds a freshly spawned flag
        # until the next wave, repick countdown or final reward fade.
        base = stage * per
        live = base + max(0, spawned - 1) // 10
        require(obs["adventure_level"] is None and stage >= 0
                and (stage < 5 or obs["mode"] == ENDLESS)
                and (obs["mode"] != ENDLESS or phase not in ("finishing", "won"))
                and wave["total"] == 10 * per and 0 <= spawned <= wave["total"]
                and (flags == live or phase in ("stage_transition", "finishing", "won")
                     and spawned == wave["total"] and flags == base + per)
                and (phase not in ("seed_selection", "starting") or spawned == 0)
                and (phase != "stage_transition" or (stage < 4 or obs["mode"] == ENDLESS) and flags == base + per
                     or stage > 0 and not spawned and flags == base)
                and (phase not in ("finishing", "won") or stage == 4 and spawned == wave["total"])
                and (phase != "won" or flags == 5 * per), "Invalid Survival progress")
    else:
        integers(obs, "adventure_level")
        require(obs["mode"] == "adventure" and obs["adventure_level"] in FIXTURES, "Invalid Adventure level")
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

    if obs["mode"] in TWO_FLAGS:
        check_two_flag_state(obs)
    autonomous = survival and obs.get("loadout_control") == "agent"
    if autonomous:
        selection = obs["seed_selection"]
        deck = [card["seed"] for card in obs["seed_packets"]]
        if phase == "seed_selection":
            preview = selection["enemy_preview"]
            require(preview is None or obs["mode"] in TWO_FLAGS and isinstance(preview, list) and preview
                    and all(name in (ENDLESS_TYPES if obs["mode"] == ENDLESS else HARD_TYPES) for name in preview) and preview == sorted(set(preview)),
                    "Invalid street preview")
            require(not deck and selection["count"] == 10 and selection["distinct"] is True
                    and selection["ordered"] is True and selection["imitater"] is False
                    and flags == base
                    and (valid_deck(selection["previous"]) if stage else selection["previous"] == [])
                    and tuple(c["seed"] for c in selection["candidates"]) == CANDIDATES,
                    "Invalid selection boundary")
            for card in selection["candidates"]:
                integers(card, "cost_sun", "recharge_ticks", "carried_ticks", "on_install_ticks")
                require(type(card["available"]) is bool and card["cost_sun"] >= 0
                        and 0 <= card["carried_ticks"] <= card["on_install_ticks"]
                        and (not stage or card["carried_ticks"] == card["on_install_ticks"])
                        and (card["seed"] in selection["previous"] or card["carried_ticks"] == 0),
                        "Invalid candidate or carried recharge")
        else:
            require(selection is None and valid_deck(deck)
                    and [p["slot"] for p in obs["seed_packets"]] == list(range(10)), "Invalid chosen deck")
    elif survival or obs["adventure_level"] == 21:
        deck = SURVIVAL_DECK if survival else POOL_DECK
        require(tuple(card["seed"] for card in obs["seed_packets"]) == deck
                and [card["slot"] for card in obs["seed_packets"]] == list(range(len(deck))),
                "Unexpected pool deck")
    phase = obs["phase"]
    if "shovel_available" in obs:
        require(survival and type(obs["shovel_available"]) is bool
                and (not obs["shovel_available"] or phase == "playing"), "Unexpected shovel availability")
    terminal = phase in ("won", "lost")
    require((phase in ("playing", "finishing", "won", "lost") or survival and phase == "stage_transition"
             or autonomous and phase in ("seed_selection", "starting"))
            and obs["revision"] >= 0 and obs["tick"] >= 0
            and obs["terminal"]["done"] is terminal
            and obs["terminal"]["outcome"] == (phase if terminal else None),
            "Unexpected lifecycle or result")


def valid_deck(names):
    return (isinstance(names, list) and len(names) == 10
            and all(name in CANDIDATES for name in names) and len(set(names)) == 10)


def select_action(names):
    return dict(type="select_seeds", seeds=[dict(seed=name, imitates=None) for name in names],
                accept_warnings=True)


def allowed(obs, actions, action):
    if obs["phase"] != "seed_selection":
        return any(same_json(action, a) for a in actions)
    if actions or not valid_action(action) or action["type"] != "select_seeds":
        return False
    names = [c["seed"] for c in action["seeds"]]
    available = {c["seed"] for c in obs["seed_selection"]["candidates"] if c["available"]}
    return valid_deck(names) and set(names) <= available and all(c["imitates"] is None for c in action["seeds"])


def valid_action(action):
    if not isinstance(action, dict):
        return False
    kind = action.get("type")
    if kind == "select_seeds":
        return (set(action) == {"type", "seeds", "accept_warnings"} and type(action["accept_warnings"]) is bool
                and isinstance(action["seeds"], list)
                and all(isinstance(c, dict) and set(c) == {"seed", "imitates"} and isinstance(c["seed"], str)
                        and (c["imitates"] is None or isinstance(c["imitates"], str)) for c in action["seeds"]))
    if kind == "wait":
        return set(action) == {"type"}
    if kind == "plant":
        return set(action) == {"type", "slot", "row", "col"} and all(
            type(action[key]) is int and -(2**31) <= action[key] < 2**31
            for key in ("slot", "row", "col"))
    if kind == "collect_sun":
        return set(action) == {"type", "id"} and isinstance(action["id"], str) and bool(action["id"])
    if kind == "shovel":
        return (set(action) == {"type", "target_id"} and isinstance(action["target_id"], str)
                and bool(action["target_id"]))
    return False


def check_shovel_actions(obs, actions):
    ids = [a["target_id"] for a in actions if a["type"] == "shovel"]
    if ids:
        require(obs["mode"] in SURVIVAL_MODES and obs["phase"] == "playing" and obs.get("shovel_available")
                and ids == sorted(set(ids)) and set(ids) <= {p["id"] for p in obs["plants"] if p["state"] != "squished"}
                and all(a["type"] == "shovel" for a in actions[-len(ids):]), "Invalid shovel targets")


def check_shovel_event(old, new, action, events):
    target = action["target_id"]
    plant = next((p for p in old["plants"] if p["id"] == target), None)
    require(old["mode"] in SURVIVAL_MODES and old["phase"] == "playing" and old.get("shovel_available")
            and plant and len(events) == 1 and all(p["id"] != target for p in new["plants"]),
            "Unconfirmed shovel")
    cell = old["board"]["occupancy"][plant["row"]][plant["col"]]
    layer = next((k for k, uid in cell.items() if uid == target), None)
    event = events[0]
    pad = event["restored_lily_pad_id"]
    restore = plant["type"] == "cattail" and cell["armor"] is not None
    extra = {}
    if old["mode"] == ENDLESS:
        extra["occupied_layer"] = layer
        layer = plant["type_layer"]
    require(layer and type(event["ladder_removed"]) is bool and
            ((isinstance(pad, str) and pad.startswith(old["episode_id"] + "-plant-")
              and all(p["id"] != pad for p in old["plants"])) if restore else pad is None)
            and same_json(event, dict(type="shoveled", target_id=target, seed=plant["type"],
                                      row=plant["row"], col=plant["col"], layer=layer, tick=old["tick"],
                                      survival_stage=old["survival_stage"], sun_delta=0,
                                      ladder_removed=event["ladder_removed"], restored_lily_pad_id=pad, **extra)),
            "Unexpected direct shovel effect")


def check_step(old, result, ticks, action=None):
    new = result["observation"]
    executed = result["executed_ticks"]
    require(type(result["requested_ticks"]) is int and result["requested_ticks"] == ticks
            and type(executed) is int and 0 < executed <= ticks
            and new["tick"] - old["tick"] == executed and new["revision"] == old["revision"] + 1
            and new["episode_id"] == old["episode_id"] and isinstance(result["events"], list),
            "Invalid step accounting")
    if action and action["type"] == "plant" and old["mode"] == ENDLESS:
        packet = old["seed_packets"][action["slot"]]
        cost = packet["cost_sun"]
        event, = result["events"]
        uid = event["plant_id"]
        require(isinstance(uid, str) and uid.startswith(old["episode_id"] + "-plant-")
                and all(p["id"] != uid for p in old["plants"])
                and same_json(event, dict(type="planted", tick=old["tick"], seed=packet["seed"], plant_id=uid,
                                          row=action["row"], col=action["col"], cost_sun=cost, sun_delta=-cost)),
                "Unconfirmed native planting price")
    elif action and action["type"] == "shovel":
        check_shovel_event(old, new, action, result["events"])
    else:
        require(all(old["phase"] in ("seed_selection", "starting") and e["type"] == "warning_accepted"
                    and isinstance(e["key"], str) for e in result["events"]), "Unexpected step event")
    survival = old["mode"] in SURVIVAL_MODES
    if survival:
        change = new["survival_stage"] - old["survival_stage"]
        flags = old["wave"]["flags_completed"]
        per = 2 if old["mode"] in TWO_FLAGS else 1
        require(new["mode"] == old["mode"] and change in (0, 1)
                and (not change or old["phase"] == "stage_transition")
                and flags <= new["wave"]["flags_completed"] <= flags + 1
                and (change or old["wave"]["spawned"] <= new["wave"]["spawned"]),
                "Survival stage skipped or progress regressed")
    autonomous = old.get("loadout_control") == "agent"
    if autonomous:
        names = ([p["seed"] for p in action["seeds"]] if old["phase"] == "seed_selection"
                 else [p["seed"] for p in old["seed_packets"]])
        actual = (new["seed_selection"]["previous"] if new["phase"] == "seed_selection"
                  else [p["seed"] for p in new["seed_packets"]])
        require(new.get("loadout_control") == "agent" and names == actual, "Loadout continuity broken")
    if new["terminal"]["done"]:
        require(not survival or new["phase"] != "won" or old["phase"] == "finishing",
                "Missing Survival settlement")
        stop = "terminal"
    elif survival and old["phase"] == "playing" and new["phase"] == "stage_transition":
        require(new["wave"]["flags_completed"] == (old["survival_stage"] + 1) * per, "Missing defended flag")
        stop = "stage_transition"
    elif autonomous and old["phase"] == "stage_transition" and new["phase"] == "seed_selection":
        require(new["survival_stage"] * per == flags, "Wrong selection stage")
        stop = "seed_selection"
    elif autonomous and old["phase"] in ("seed_selection", "starting") and new["phase"] == "starting":
        require(executed == ticks, "Short selection animation")
        stop = "budget"
    elif survival and new["phase"] == "playing" and (
            old["phase"] in ("seed_selection", "starting") if autonomous else old["phase"] == "stage_transition"):
        require(new["survival_stage"] * per == flags, "Wrong stage after repick")
        stop = "stage_started"
    elif new["phase"] == "finishing" and old["phase"] == "playing":
        stop = "finishing"
    else:
        require(new["phase"] == old["phase"] and executed == ticks, "Unexpected phase or short step")
        stop = "budget"
    require(result["stop_reason"] == stop, "Incorrect stop reason")
