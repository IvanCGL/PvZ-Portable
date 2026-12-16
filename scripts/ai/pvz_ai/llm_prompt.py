"""Compact public facts and lossless indices into the current legal action list."""

import json

VERSION = "adventure-spatial-v4"
VERSIONS = {"baseline": VERSION, "roles": "pool-roles-v1", "focus": "pool-focus-v1",
            "facts": "pool-economy-v1"}
ROLES = """Only Peashooter (slot 0) and Repeater (5) are sustained shooters.
Sunflower (1) gives income, Cherry Bomb (2) is a single blast, Wall-nut (3) blocks
without firing, Lily Pad (4) is only a base. A bare pad provides no firepower.
There is no shovel or relocation action."""
FOCUS = """Compare visible threats with actual shooters in each lane. Check whether a new
right-firing shooter or blocker would face an approaching center or sit behind it.
Weigh immediate defense against more income or bases. Collecting and saving sun
for a shooter is an option even when cheaper plants are legal."""
ADDITIONS = {"baseline": "", "roles": ROLES, "focus": FOCUS}
ENCODING = "lawn-layers-v2"
MIN_TICKS, MAX_TICKS = 100, 1000
PLAN_LIMIT = 96
SURVIVAL_RULES = """Pool Survival Normal, five flags. survival_stage is zero-based (0..4).
wave.spawned counts waves in this stage. flags_completed counts defended flags.
stage_transition includes the countdown and automatic reselection of the same ten cards.
The board carries over. Finishing settles the last flag. Water rows 2 and 3 need Lily Pads
for ordinary plants. Cattail replaces a bare Lily Pad and fires across lanes including air.
Gatling Pea upgrades Repeater. Sunflowers produce sun, Repeaters fire pairs to the right.
Wall-nuts and Tall-nuts block. Cherry Bomb blasts nearby, Jalapeno clears a row.
Ordinary mowers sink on water entry. No pool cleaners. Zombies can rise from water."""
LEVEL_RULES = {
    1: "Adventure 1-1 has one playable lane. Its tutorial requires two plants before waves begin.",
    4: """Adventure 1-4 has five lanes. Waves advance with time. Sunflowers produce collectible
sun. Wall-nuts block enemies. Cherry bombs explode once around their cell and disappear.""",
    21: """Adventure 3-1. Six lanes. Waves advance with time. Sunflowers produce sun, Wall-nuts block,
Cherry Bombs explode once nearby. Repeaters fire pairs to the right. Water rows 2 and 3
take Lily Pads as base. A separate main plant can occupy a pad. Check legal choices for each.
Ordinary lawn mowers in water rows sink on entry. No pool cleaners. Zombies can rise from water."""
}
INSTRUCTIONS = """Defend the lawn and survive every wave. Zombies move left toward the house.
Peashooters fire right in their row. Zero-based rows go top to bottom, columns left to right.
Geometry is in logical board pixels. Cell centers are integer columns 0 through 8.
body_col is the zombie body rectangle center on this same axis, possibly outside the grid.
Smaller columns lie ahead of a left-moving center, larger ones behind. This is not bite range.
Zombie x,y are sprite origins. Use row for the lane. Null means unknown.
Defeat occurs if a zombie gets into the house. A mower is single use.
Plant uses a seed slot, spends sun and starts cooldown. Active cards may still be unaffordable.
Collect_sun picks up one token before it expires. Sun in flight is pending and counts toward
purchases. Uncollected tokens give no income. Wait does nothing except pass time.
Columns (x,y in pixels). Terrain names cover whole rows unless given per cell.
cards=[slot,seed,cost,active,cooldown_ticks], plants=[row,col,layer,type,hp,state,asleep],
zombies=[row,body_col,x,y,type,state,water,bodyHP,helmet,shield,flying], mowers=[row,type,state,x,y],
tokens=[source,value,x,y]. In legal_actions, wait is its choice number,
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
    if obs.get("mode") == "pool_survival_normal":
        state.update(mode=obs["mode"], survival_stage=obs["survival_stage"])
    state["board"] = {"rows": board["rows"], "cols": board["cols"], "geometry": board.get("geometry"),
                      "terrain": [row[0] if len(set(row)) == 1 else row for row in board["terrain"]]}

    def columns(key, fields):
        return [[obj[field] for field in fields.split()] for obj in obs[key]]

    state["cards"] = columns("seed_packets", "slot seed cost_sun active cooldown_ticks")
    state["plants"] = []
    for plant in obs["plants"]:
        r, c = plant["row"], plant["col"]
        cell = board["occupancy"][r][c]
        layer, = (key for key, value in cell.items() if value == plant["id"])
        state["plants"].append([r, c, layer, plant["type"], plant["hp"], plant["state"], plant["asleep"]])
    # Archived day observations predate geometry and body centers. Never infer these from sprite x.
    state["zombies"] = [[z["row"], z.get("body_col"), z["x_px"], z["y_px"], z["type"], z["state"], z.get("water"),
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


def pool_facts(obs):
    """Summarize public state only. Packet availability still comes from legal_actions."""
    payable = obs["sun"]["balance"] + obs["sun"]["pending"]
    loose = [s["value_sun"] for s in obs["collectible_sun"]]
    shooters = {str(r): 0 for r in range(obs["board"]["rows"])}
    for plant in obs["plants"]:  # Live entities, one record per ID, including idle shooters.
        if plant["type"] in ("peashooter", "repeater"):
            shooters[str(plant["row"])] += 1
    return {"payable_sun": payable, "uncollected_sun_values": loose,
            "uncollected_sun_total": sum(loose),
            "sun_shortfall_by_card": {c["seed"]: max(0, c["cost_sun"] - payable)
                                      for c in obs["seed_packets"]},
            "sustained_shooters_by_row": shooters}


def serialize_prompt(fields):
    # One JSON member per line for SDK component counts. Embedded newlines stay escaped.
    return "{\n" + ",\n".join(json.dumps({key: value}, separators=(",", ":"), allow_nan=False,
                                         ensure_ascii=False)[1:-1] for key, value in fields.items()) + "\n}"


def build_input(observation, actions, remaining_calls, plan=None, *, variant="baseline"):
    rules = (SURVIVAL_RULES if observation.get("mode") == "pool_survival_normal"
             else LEVEL_RULES[observation["adventure_level"]])
    instructions = rules + "\n" + INSTRUCTIONS
    fields = {"state": compact_state(observation), "legal_actions": compact_actions(observation, actions),
              "calls_left_including_this": remaining_calls, "n_ticks_range": [MIN_TICKS, MAX_TICKS]}
    if variant != "baseline":
        if observation["adventure_level"] != 21 or plan is not None:
            raise ValueError("Pool prompt variants require level 21 and planning off")
        if variant == "facts":
            fields["facts"] = pool_facts(observation)
        else:
            instructions = ADDITIONS[variant] + "\n" + instructions
    if plan is not None:
        fields["plan"] = plan
        instructions += PLAN_INSTRUCTIONS
    return {"instructions": instructions, "prompt": serialize_prompt(fields), "choice_count": len(actions),
            "planning": plan is not None, "min_ticks": MIN_TICKS, "max_ticks": MAX_TICKS}
