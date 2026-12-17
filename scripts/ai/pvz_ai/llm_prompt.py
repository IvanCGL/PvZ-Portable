"""Compact public facts and lossless indices into the current legal action list."""

import json

from .protocol import ENDLESS, TWO_FLAGS, SURVIVAL_MODES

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
SHOVEL_MIN_TICKS = 1
SHOVEL_VERSION = "pool-shovel-v1"
SHOVEL_RULES = """During playing, a listed shovel removes one reachable plant for no cost or refund.
Other layers stay. Removing Cattail under Pumpkin restores a Lily Pad. Replanting requires
a separate later legal action with normal costs and cooldowns."""
SHOVEL_CHOICES = """legal_actions.shovel lists [choice,seed,row,col,layer]. Use the choice number.
Only shovel uses shovel_n_ticks_range (1..1000). Specify 1 tick to decide again immediately
after one update. All other choices require n_ticks_range (100..1000)."""
PLAN_LIMIT = 96
SURVIVAL_RULES = """Pool Survival Normal, five flags. survival_stage is zero-based (0..4).
wave.spawned counts waves in this stage. flags_completed counts defended flags.
stage_transition includes the countdown and automatic reselection of the same ten cards.
The board carries over. Finishing settles the last flag. Water rows 2 and 3 need Lily Pads
for ordinary plants. Cattail replaces a bare Lily Pad and fires across lanes including air.
Gatling Pea upgrades Repeater. Sunflowers produce sun, Repeaters fire pairs to the right.
Wall-nuts and Tall-nuts block. Cherry Bomb blasts nearby, Jalapeno clears a row.
Ordinary mowers sink on water entry. No pool cleaners. Zombies can rise from water."""
LOADOUT_VERSION = "pool-loadout-v1"
LOADOUT_RULES = """Pool Survival Normal. Defend five flags. survival_stage is 0..4, wave.spawned is
this stage's wave count, flags_completed counts defended flags. The board and sun carry over.
Each stage begins with seed_selection. starting allows wait only until the playing boundary.
Water rows 2 and 3 need a Lily Pad base for ordinary main plants. Grass needs no base.
Ordinary mowers sink in water. No pool cleaners. Zombies can rise from water.
Upgrades replace a matching plant already on the board, including one from a prior stage.
No shovel, relocation or automatic collection. Card slot numbers apply only to the current deck."""
HARD_VERSION = "pool-hard-rules-v1"
HARD_ENCODING = "pool-hard-layers-v1"
TWO_FLAG_RULES = """The board and sun carry over. Each stage begins with seed_selection. starting permits wait only.
Water rows 2 and 3 need a Lily Pad base for ordinary plants. Zombies can rise from water.
Ordinary mowers sink in water. No pool cleaners. Upgrades replace matching plants including
prior-stage ones. No relocation or automatic collection. Slots apply to this deck only.
features: ice extends from left_px to right_px, blocking planting from first_col to column 8
(null if no cell blocked). Ladders let zombies climb over a barrier at row,col.
Squished plants are temporary remains with null layer, no defense or occupancy.
Digger tunnels left, normally rises at the house side, is stunned, then walks right.
Air balloons differ from jumps. Peas hit ground, melons also cover submerged, Cattail
includes air. Cherry Bomb and Jalapeno damage categories include underground and off_ground.
These categories do not guarantee range or a hit. Zamboni leaves ice, bobsled can ride ice.
Gargantuar can smash plants and throw an Imp. Catapult launches basketballs."""
HARD_RULES = """Pool Survival Hard. Defend ten flags over stages 0..4. Each stage spawns 20 waves
(wave.spawned) and has two flags. flags_completed is the native cumulative count, not wave
generation. Repick after flags 2,4,6,8. The last stage must finish settlement to win.
""" + TWO_FLAG_RULES
ENDLESS_RULES = """Pool Survival Endless. No final flag or win. Stages start at 0, repeat with
20 waves and two flags each. wave.spawned counts generated waves in this stage.
flags_completed counts flags held across stages. Repick after every two flags.
Upgrade prices change with the number of non-dead plants of that type. Use current cost_sun.
Replanting requires sun, recharge and the correct prerequisite. Redeye Gargantuar has 6000
initial body HP and can smash or throw an Imp. Bungee aims at a row and target_col.
A crosshair does not select a layer. Only target_plant_id confirms a held plant.
Grabbed plants stop working but keep their layer. Rising plants no longer occupy a layer.
A lifted Cattail under Pumpkin leaves a native Lily Pad.
""" + TWO_FLAG_RULES
ENDLESS_COLUMNS = """Endless plants append [id,type_layer,bungee_state,working]. The earlier layer
column is actual occupancy, null for rising or squished entities. Bungee zombies alone append
[target_col,target_plant_id,altitude_px]. A null target ID means no visible held plant."""
PREVIEW = """enemy_preview lists distinct types on the native street display (null if unavailable).
It can include extra types such as ducky_tube. It gives no counts, timing or full wave plan."""
PLANT_RULES = {
    "cattail": "replaces Lily Pad with no main, homing spikes across rows including air",
    "cherry_bomb": "one nearby blast",
    "gatling_pea": "replaces Repeater, fires four peas right",
    "jalapeno": "one row-clearing blast",
    "lily_pad": "base on open water, no attack",
    "melon_pult": "lobs splash melons right",
    "peashooter": "fires peas right",
    "pumpkin": "armor layer with or without main, on grass, a pad or Cattail",
    "repeater": "fires two peas right",
    "snow_pea": "shoots slowing snow peas right",
    "sunflower": "produces collectible sun",
    "tall_nut": "blocks and prevents pole vaulting over it",
    "torchwood": "no attack. Passing peas become fire peas, snow peas become plain at first torch. "
                 "A later torch can ignite them. Fire removes chill. Melons and spikes unaffected",
    "twin_sunflower": "replaces Sunflower, produces two sun tokens at a time",
    "wall_nut": "blocks, no attack",
    "winter_melon": "replaces Melon-pult, lobs slowing splash melons right",
}
SELECTION = """Choose exactly ten distinct available seed strings in slot order, slots 0..9.
Return only seeds (array of strings) and integer n_ticks in range for the selection animation
and entry. Time is frozen until you decide. Each tick is 0.01 s. Execution stops at playing.
No planting this turn. Native advisory warnings are accepted. No requirement to choose a
prerequisite alongside an upgrade. previous lists the prior deck. No enemy preview.
cost_sun is the planting cost. recharge_ticks is after use. carried_ticks is the saved
remaining cooldown by identity from the previous stage. on_install_ticks includes initial
recharge or carry. Cards absent last stage have no carry. Planting needs a legal cell.
Rows and columns are zero-based from top left. Plants=[row,col,layer,type,hp,state,asleep].
Mowers=[row,type,state,x,y]. Sun balance plus pending is spendable. Tokens are uncollected."""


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
HARD_SPATIAL = (INSTRUCTIONS
    .replace("Zombies move left toward the house.", "Most zombies approach from the right.")
    .replace("Smaller columns lie ahead of a left-moving center, larger ones behind. This is not bite range.",
             "Ahead means smaller columns for left motion, larger for right. Centers do not imply bite range.")
    .replace("shield,flying]", "shield,flyingHP,facing,space,eating,chilled]")
    .replace("Zombie x,y are sprite origins.", "Zombie x,y are sprite origins. Facing is orientation, not motion. "
             "Rising/stunned diggers are stationary. flyingHP is health. space distinguishes ground, "
             "air, underground, submerged and off_ground transitions."))
PLAN_INSTRUCTIONS = f"""
Also return plan, one short line (at most {PLAN_LIMIT} characters) for your next turn.
Replace your prior goal or condition, or use an empty string to clear it. Current facts
override old plans. Choice numbers are temporary. No reasoning or action sequence."""


def compact_state(obs):
    board = obs["board"]
    state = {key: obs[key] for key in ("adventure_level", "phase", "tick", "tutorial", "sun", "wave")}
    if obs.get("mode") in SURVIVAL_MODES:
        state.update(mode=obs["mode"], survival_stage=obs["survival_stage"])
    state["board"] = {"rows": board["rows"], "cols": board["cols"], "geometry": board.get("geometry"),
                      "terrain": [row[0] if len(set(row)) == 1 else row for row in board["terrain"]]}

    hard = obs.get("mode") in TWO_FLAGS
    if hard:
        state["board"]["features"] = board["features"]

    def columns(key, fields):
        return [[obj[field] for field in fields.split()] for obj in obs[key]]

    state["cards"] = columns("seed_packets", "slot seed cost_sun active cooldown_ticks")
    state["plants"] = []
    for plant in obs["plants"]:
        r, c = plant["row"], plant["col"]
        cell = board["occupancy"][r][c]
        if plant["state"] == "squished" or plant.get("bungee_state") == "rising":
            if plant["id"] in cell.values():
                raise ValueError("Off-board plant occupies a layer")
            layer = None
        else:
            layer, = (key for key, value in cell.items() if value == plant["id"])
        state["plants"].append([r, c, layer, plant["type"], plant["hp"], plant["state"], plant["asleep"]])
        if obs.get("mode") == ENDLESS:
            state["plants"][-1].extend(plant[k] for k in ("id", "type_layer", "bungee_state", "working"))
    # Archived day observations predate geometry and body centers. Never infer these from sprite x.
    state["zombies"] = [[z["row"], z.get("body_col"), z["x_px"], z["y_px"], z["type"], z["state"], z.get("water"),
                         *(z["health"][k] for k in ("body", "helmet", "shield", "flying"))]
                        for z in obs["zombies"]]
    if hard:
        for row, z in zip(state["zombies"], obs["zombies"]):
            row.extend(z[k] for k in ("facing", "space", "eating", "chilled"))
            if z["type"] == "bungee":
                row.extend(z[k] for k in ("target_col", "target_plant_id", "altitude_px"))
    state["mowers"] = columns("mowers", "row type state x_px y_px")
    # The 1-1 fixture omits source. Keep that unknown instead of inferring it.
    state["tokens"] = [[s.get("source"), s["value_sun"], s["x_px"], s["y_px"]]
                       for s in obs["collectible_sun"]]
    return state


def compact_actions(obs, actions):
    tokens = {sun["id"]: i for i, sun in enumerate(obs["collectible_sun"])}
    plants = {p["id"]: p for p in obs["plants"]}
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
        elif kind == "shovel":
            p = plants[action["target_id"]]
            r, c = p["row"], p["col"]
            if obs["mode"] == ENDLESS:
                legal.setdefault(kind, []).append([i, p["type"], r, c, p["type_layer"], p["occupied_layer"], p["id"]])
            else:
                layer, = (k for k, uid in obs["board"]["occupancy"][r][c].items() if uid == p["id"])
                legal.setdefault(kind, []).append([i, p["type"], r, c, layer])
        else:
            raise ValueError("Unexpected legal action")
    return legal


def pool_facts(obs):
    """Summarize public state only. Packet availability still comes from legal_actions."""
    payable = obs["sun"]["balance"] + obs["sun"]["pending"]
    loose = [s["value_sun"] for s in obs["collectible_sun"]]
    shooters = {str(r): 0 for r in range(obs["board"]["rows"])}
    for plant in obs["plants"]:  # Live entities, one record per ID, including idle shooters.
        if plant.get("working", True) and plant.get("state") != "squished" and plant["type"] in ("peashooter", "repeater"):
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
    rules = (SURVIVAL_RULES if observation.get("mode") in SURVIVAL_MODES
             else LEVEL_RULES[observation["adventure_level"]])
    instructions = rules + "\n" + INSTRUCTIONS
    fields = {"state": compact_state(observation), "legal_actions": compact_actions(observation, actions),
              "calls_left_including_this": remaining_calls, "n_ticks_range": [MIN_TICKS, MAX_TICKS]}
    extra = {}
    if observation.get("loadout_control") == "agent":
        if plan is not None or variant != "baseline":
            raise ValueError("Agent loadouts require baseline without planning")
        extra["loadout_version"] = LOADOUT_VERSION
        hard = observation["mode"] in TWO_FLAGS
        endless = observation["mode"] == ENDLESS
        advanced_rules = ENDLESS_RULES if endless else HARD_RULES
        if endless:
            extra.update(endless_rules="pool-endless-rules-v1", endless_encoding="pool-endless-layers-v1")
        elif hard:
            extra.update(hard_rules=HARD_VERSION, hard_encoding=HARD_ENCODING)
        if observation["phase"] == "seed_selection":
            if actions:
                raise ValueError("Selection does not take indexed actions")
            selection = observation["seed_selection"]
            fields["selection"] = selection
            ids = [c["seed"] for c in selection["candidates"]]
            extra["seed_ids"] = [c["seed"] for c in selection["candidates"] if c["available"]]
            instructions = (advanced_rules + "\n" + SELECTION.replace("No enemy preview.", PREVIEW)
                            if hard else LOADOUT_RULES + "\n" + SELECTION)
        else:
            ids = sorted({p["seed"] for p in observation["seed_packets"]}
                         | {p["type"] for p in observation["plants"]})
            instructions = advanced_rules + "\n" + HARD_SPATIAL if hard else LOADOUT_RULES + "\n" + INSTRUCTIONS
        if endless:
            instructions = instructions.replace("Finishing is reward settlement, which also takes time.", "")
            instructions += "\n" + ENDLESS_COLUMNS
        fields["plant_rules"] = {name: PLANT_RULES[name] for name in ids}
    # Older traces lack the tool field. Rebuilding them must preserve their exact instructions.
    shovel = fields["legal_actions"].get("shovel")
    if "shovel_available" in observation or shovel:
        extra["shovel_version"] = SHOVEL_VERSION
        instructions = instructions.replace("No shovel, relocation", "No relocation") + "\n" + SHOVEL_RULES
    if shovel:
        extra["first_shovel_choice"] = shovel[0][0]
        fields["shovel_n_ticks_range"] = [SHOVEL_MIN_TICKS, MAX_TICKS]
        choices = SHOVEL_CHOICES
        if observation.get("mode") == ENDLESS:
            choices = choices.replace("col,layer]", "col,type_layer,occupied_layer,plant_id]")
        instructions += "\n" + choices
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
    return {**extra, "instructions": instructions, "prompt": serialize_prompt(fields), "choice_count": len(actions),
            "planning": plan is not None, "min_ticks": SHOVEL_MIN_TICKS if shovel else MIN_TICKS,
            "max_ticks": MAX_TICKS}
