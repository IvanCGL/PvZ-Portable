"""Compact public facts and lossless indices into the current legal action list."""

import json

VERSION = "adventure-day-v3"
ENCODING = "day-columns-v1"
MIN_TICKS, MAX_TICKS = 100, 1000
PLAN_LIMIT = 96
LEVEL_RULES = {
    1: "Adventure 1-1 has one playable lane. Its tutorial requires two plants before waves begin.",
    4: """Adventure 1-4 has five lanes. Waves advance with time. Sunflowers produce collectible
sun. Wall-nuts block enemies. Cherry bombs explode once around their cell and disappear."""
}
INSTRUCTIONS = """Defend the lawn and survive every wave. Zombies move left toward the house.
Peashooters fire to the right in their row. All indices start at zero.
Defeat occurs if a zombie gets into the house. A mower is single use.
Plant uses a seed slot, spends sun and starts cooldown. Active cards may still be unaffordable.
Collect_sun picks up one token before it expires. Sun in flight is pending and counts toward
purchases. Uncollected tokens give no income. Wait does nothing except pass time.
Columns (x,y in pixels). Terrain names cover whole rows unless given per cell.
cards=[slot,seed,cost,active,cooldown_ticks], plants=[row,col,type,hp,state,asleep],
zombies=[row,x,y,type,state,body,helmet,shield,flying], mowers=[row,type,state,x,y],
tokens=[source,value,x,y]. Legal choices: wait is its choice number,
plant maps each slot to [choice,row,col] entries, collect_sun lists [choice,token index].
Return one integer choice and integer n_ticks in range. The action executes once immediately,
then time advances by up to n_ticks (100 ticks per second). Time is frozen between decisions.
Longer intervals allow more time for changes before the next choice. The runner can shorten
a step at a budget or phase boundary. Finishing is reward settlement, which also takes time.
No explanation."""
PLAN_INSTRUCTIONS = f"""
Also return plan, one short line (at most {PLAN_LIMIT} characters) for your next turn.
Replace your prior goal or condition, or use an empty string to clear it. Current facts
override old plans. Choice numbers are temporary. No reasoning or action sequence."""


def compact_state(obs):
    board = obs["board"]
    state = {key: obs[key] for key in ("adventure_level", "phase", "tick", "tutorial", "sun", "wave")}
    state["board"] = {"rows": board["rows"], "cols": board["cols"],
                      "terrain": [row[0] if len(set(row)) == 1 else row for row in board["terrain"]]}

    def columns(key, fields):
        return [[obj[field] for field in fields.split()] for obj in obs[key]]

    state["cards"] = columns("seed_packets", "slot seed cost_sun active cooldown_ticks")
    state["plants"] = columns("plants", "row col type hp state asleep")
    state["zombies"] = [[z["row"], z["x_px"], z["y_px"], z["type"], z["state"],
                         *(z["health"][k] for k in ("body", "helmet", "shield", "flying"))]
                        for z in obs["zombies"]]
    state["mowers"] = columns("mowers", "row type state x_px y_px")
    # The 1-1 fixture omits source. Keep that unknown instead of inferring it.
    state["tokens"] = [[s.get("source"), s["value_sun"], s["x_px"], s["y_px"]]
                       for s in obs["collectible_sun"]]
    return state


def compact_actions(obs, actions):
    tokens = {sun["id"]: i for i, sun in enumerate(obs["collectible_sun"])}
    legal = {}
    for i, action in enumerate(actions):
        kind = action["type"]
        if kind == "wait" and kind not in legal:
            legal[kind] = i
        elif kind == "plant":
            cells = legal.setdefault(kind, {}).setdefault(str(action["slot"]), [])
            cells.append([i, action["row"], action["col"]])
        elif kind == "collect_sun":
            legal.setdefault(kind, []).append([i, tokens[action["id"]]])
        else:
            raise ValueError("Unexpected legal action")
    return legal


def build_input(observation, actions, remaining_calls, plan=None):
    instructions = LEVEL_RULES[observation["adventure_level"]] + "\n" + INSTRUCTIONS
    fields = {"state": compact_state(observation), "legal_actions": compact_actions(observation, actions),
              "calls_left_including_this": remaining_calls, "n_ticks_range": [MIN_TICKS, MAX_TICKS]}
    if plan is not None:
        fields["plan"] = plan
        instructions += PLAN_INSTRUCTIONS
    # One JSON member per line for SDK component counts. Embedded newlines stay escaped.
    prompt = "{\n" + ",\n".join(json.dumps({key: value}, separators=(",", ":"), allow_nan=False,
                                        ensure_ascii=False)[1:-1] for key, value in fields.items()) + "\n}"
    return {"instructions": instructions, "prompt": prompt, "choice_count": len(actions),
            "planning": plan is not None, "min_ticks": MIN_TICKS, "max_ticks": MAX_TICKS}
