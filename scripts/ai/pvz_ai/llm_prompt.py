"""Compact public facts and lossless indices into the current legal action list."""

import json

from .stage_plan import FIELD_LIMIT, PROMPT_VERSION, SCHEMA_VERSION
from .protocol import ENDLESS, TWO_FLAGS, SURVIVAL_MODES, full_catalog, selectable_names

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
    "potato_mine": "ground mine, needs arming time, one close blast",
    "chomper": "swallows at close range then digests, can bite large targets",
    "puff_shroom": "nocturnal, short range spores right",
    "sun_shroom": "nocturnal, produces small sun then grows and gives larger sun",
    "fume_shroom": "nocturnal, piercing mist right",
    "grave_buster": "consumes a grave, requires one (normally absent in pool)",
    "hypno_shroom": "nocturnal, when eaten awake turns the eater friendly",
    "scaredy_shroom": "nocturnal, long range right, hides at close range",
    "ice_shroom": "nocturnal, one board-wide freeze",
    "doom_shroom": "nocturnal, one large blast leaves temporary unplantable crater",
    "squash": "leaps at a nearby target once",
    "threepeater": "fires right in this and adjacent lanes",
    "tangle_kelp": "open water, pulls one target under",
    "spikeweed": "ground spikes damage targets passing over",
    "sea_shroom": "nocturnal, open water short range spores right",
    "plantern": "illuminates nearby fog",
    "cactus": "shoots right, changes height for airborne targets",
    "blover": "one gust clears balloons and temporarily pushes back fog",
    "split_pea": "fires peas both left and right",
    "starfruit": "shoots stars in five directions",
    "magnet_shroom": "nocturnal, removes nearby metal items then recharges",
    "cabbage_pult": "lobs cabbages right",
    "flower_pot": "base for land plants",
    "kernel_pult": "lobs kernels or immobilizing butter right",
    "coffee_bean": "temporary overlay wakes a sleeping plant on its tile",
    "garlic": "bites divert eaters into another lane",
    "umbrella_leaf": "deflects nearby airborne grabs and basketballs",
    "marigold": "produces coins, not sun",
    "gloom_shroom": "nocturnal, replaces Fume-shroom, inherits wake, attacks around itself",
    "gold_magnet": "replaces Magnet-shroom, collects coins",
    "spikerock": "replaces Spikeweed, stronger ground spikes",
    "cob_cannon": "replaces two adjacent Kernel-pults in one row at left tile, occupies both. "
                   "Manual blast at any listed cell centre, reloads after firing",
    "imitater": "one extra copy of a listed ordinary seed, may coexist with original. "
                "Separate packet, transforms after planting with new entity ID",
}
FULL_RULES = """Day pool. Nocturnal plants sleep until awakened. Craters block planting.
Plant rows append [id,type_layer,bungee_state,working,width,imitates,imitated,state_ticks,
special_ticks,shooting_ticks,wake_ticks]. Width counts cells to the right including origin.
Null occupied layer includes lifted, squished or jumping plants. working means present and
enabled, not necessarily firing or ready. notready is the native default state, not a
cooldown. Timers are current counters, 0 may mean animation controlled. imitates is the
pending copy target. imitated marks a transformed copy. Cards append imitates.
Zombie rows append [side,frozen,buttered] before optional Bungee [target_col,target_plant_id,
altitude_px]. Friendly zombies fight hostiles."""
FULL_SELECTION = """For the single optional imitater slot use exactly "imitater:<seed>" with an
available targets entry. It can be selected even with its original. Costs and cooldowns are
listed per target. Changing targets carries the imitater packet counter, not the original's.
Selection does not imply there is a planting site."""
FIRE = """fire_cob lists [first_choice,cannon_plant_id] groups. Each covers all 54 aim cells.
Choose first_choice + 9*row + col. The shot aims at that cell centre, uses normal 100..1000
ticks, includes a 30 tick near-click guard and may cancel if the cannon becomes unavailable."""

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

    full = full_catalog(obs)
    hard = obs.get("mode") in TWO_FLAGS or full
    if hard:
        state["board"]["features"] = board["features"]

    def columns(key, fields):
        return [[obj[field] for field in fields.split()] for obj in obs[key]]

    state["cards"] = columns("seed_packets", "slot seed cost_sun active cooldown_ticks" + (" imitates" if full else ""))
    state["plants"] = []
    for plant in obs["plants"]:
        r, c = plant["row"], plant["col"]
        cell = board["occupancy"][r][c]
        if plant["state"] == "squished" or plant.get("bungee_state") == "rising" or (full and plant["occupied_layer"] is None):
            if plant["id"] in cell.values():
                raise ValueError("Off-board plant occupies a layer")
            layer = None
        else:
            layer, = (key for key, value in cell.items() if value == plant["id"])
        state["plants"].append([r, c, layer, plant["type"], plant["hp"], plant["state"], plant["asleep"]])
        if full or obs.get("mode") == ENDLESS:
            state["plants"][-1].extend(plant[k] for k in ("id", "type_layer", "bungee_state", "working"))
        if full:
            state["plants"][-1].extend(plant[k] for k in ("width", "imitates", "imitated", "state_ticks",
                                                          "special_ticks", "shooting_ticks", "wake_ticks"))
    # Archived day observations predate geometry and body centers. Never infer these from sprite x.
    state["zombies"] = [[z["row"], z.get("body_col"), z["x_px"], z["y_px"], z["type"], z["state"], z.get("water"),
                         *(z["health"][k] for k in ("body", "helmet", "shield", "flying"))]
                        for z in obs["zombies"]]
    if hard:
        for row, z in zip(state["zombies"], obs["zombies"]):
            row.extend(z[k] for k in ("facing", "space", "eating", "chilled"))
            if full:
                row.extend(z[k] for k in ("side", "frozen", "buttered"))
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
        elif kind == "fire_cob":
            if action["row"] == action["col"] == 0:
                legal.setdefault(kind, []).append([i, action["target_id"]])
            start, uid = legal[kind][-1]
            if uid != action["target_id"] or i != start + 9 * action["row"] + action["col"]:
                raise ValueError("Cannon choices out of order")
        elif kind == "shovel":
            p = plants[action["target_id"]]
            r, c = p["row"], p["col"]
            if obs["mode"] == ENDLESS or full_catalog(obs):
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


STAGE_RULES = f"""seen_preview is a public observation from this stage's chooser. Null means unknown,
[] means no types shown. It is not a complete spawn schedule. prior_plan is your earlier
intent, not evidence of existing plants or completed actions. It can be from a prior stage.
Use current facts and legal choices first. Assess risks from what is known. Consider resources,
cooldowns, space and build time so you can prepare before threats develop. Maintain an
adjustable long-term target lineup and revise priorities as conditions change.
A full stage_plan has four nonblank single-line strings of at most {FIELD_LIMIT} printable
characters each (1200 total). target_lineup is your longer-term goal, possibly beyond the
current deck. stage_goal describes this stage's objectives and preparation. build_order
gives current priorities. rethink_if gives conditions to reconsider. Refer to plants by
stable seed names or board positions, never choice or slot numbers. No explanations."""


def build_input(observation, actions, remaining_calls, plan=None, *, variant="baseline", memory=None,
                experience=None, formation=None):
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
        full = full_catalog(observation)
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
            extra["seed_ids"] = selectable_names(selection)
            instructions = (advanced_rules + "\n" + SELECTION.replace("No enemy preview.", PREVIEW)
                            if hard else LOADOUT_RULES + "\n" + SELECTION)
        else:
            ids = sorted({p["seed"] for p in observation["seed_packets"]}
                         | {p["type"] for p in observation["plants"]})
            instructions = advanced_rules + "\n" + HARD_SPATIAL if hard else LOADOUT_RULES + "\n" + (HARD_SPATIAL if full else INSTRUCTIONS)
            if full:
                copies = {p["imitates"] for p in observation["seed_packets"] + observation["plants"] if p["imitates"]}
                ids = sorted(set(ids) | copies)
        if endless:
            instructions = instructions.replace("Finishing is reward settlement, which also takes time.", "")
            if not full:
                instructions += "\n" + ENDLESS_COLUMNS
        if full:
            extra.update(plant_rules_version="pool-full-rules-v1", plant_encoding="pool-full-layers-v1",
                         loadout_version="pool-loadout-v2")
            instructions = instructions.replace("No enemy preview.", PREVIEW) + "\n" + FULL_RULES
            if observation["phase"] == "seed_selection":
                instructions += "\n" + FULL_SELECTION
            if "fire_cob" in fields["legal_actions"]:
                instructions += "\n" + FIRE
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
        if observation.get("mode") == ENDLESS or full_catalog(observation):
            choices = choices.replace("col,layer]", "col,type_layer,occupied_layer,plant_id]")
        instructions += "\n" + choices
    if variant != "baseline":
        if observation["adventure_level"] != 21 or plan is not None:
            raise ValueError("Pool prompt variants require level 21 and planning off")
        if variant == "facts":
            fields["facts"] = pool_facts(observation)
        else:
            instructions = ADDITIONS[variant] + "\n" + instructions
    if memory is not None:
        if (not full_catalog(observation) or observation["mode"] != ENDLESS
                or observation.get("loadout_control") != "agent" or plan is not None or variant != "baseline"):
            raise ValueError("Stage memory requires full49 autonomous Endless with baseline")
        fields.update(seen_preview=memory["seen_preview"], prior_plan=memory["prior_plan"])
        extra.update(stage_prompt_version=PROMPT_VERSION, stage_schema_version=SCHEMA_VERSION)
        if observation["phase"] == "seed_selection":
            instructions = instructions.replace("Return only seeds (array of strings) and integer n_ticks",
                                                "Return seeds (array of strings), a full stage_plan and integer n_ticks")
            instructions += "\n" + STAGE_RULES + "\nReturn a complete stage_plan with this selection."
        else:
            instructions += "\n" + STAGE_RULES + """
Also return stage_plan with your single action. Use null to keep it unchanged, the string
"clear" to discard it, or a complete object to replace it. Plans never execute actions."""
    if plan is not None:
        fields["plan"] = plan
        instructions += PLAN_INSTRUCTIONS
    if experience is not None:
        if not isinstance(experience, str) or not experience.strip():
            raise ValueError("Expected action experience text")
        extra["experience_prompt_version"] = "action-experience-v1"
        fields["action_experience"] = experience
        instructions += ("\naction_experience is historical advice. Adapt or ignore it. "
                         "Current observations and legal actions take priority.")
    if formation is not None:
        if memory is None:
            raise ValueError("Formation review requires stage memory")
        if observation["phase"] == "seed_selection":
            extra["formation_input_version"] = formation.profile["version"]
            fields["previous_stage"] = formation.feedback(observation)
            if "initial_strategy_memo" in formation.profile:
                fields["initial_strategy_memo"] = formation.profile["initial_strategy_memo"]
            if formation.profile.get("experience_transfer") and observation["revision"] == 0:
                fields["initial_goal_basis"] = formation.profile["initial_goal_basis"]
            instructions += formation.instructions()
    return {**extra, "instructions": instructions, "prompt": serialize_prompt(fields), "choice_count": len(actions),
            "planning": plan is not None, "min_ticks": SHOVEL_MIN_TICKS if shovel else MIN_TICKS,
            "max_ticks": MAX_TICKS}
