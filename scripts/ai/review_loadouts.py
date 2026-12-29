#!/usr/bin/env python3
"""Build a self-contained Pool Survival review from local traces or the small published JSON."""

import argparse
import gzip
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from read_trajectory import (HARD, ENDLESS, TWO_FLAGS, SURVIVAL_MODES, check, read_episodes,
                             label as card_name, full, imported_memory)
from spatial_inputs import viewer_inputs
from summarize_survival import UPGRADES, combat_changes, has_cli_notice, prices


# These are labels for the source files. Controller, result and cards come from each trace.
SOURCES = (
    ("038", "task038/game.jsonl"),
    ("036", "task036/game.jsonl"),
    ("035-2", "task035-retry/game.jsonl"),
    ("035", "task035/game.jsonl"),
    ("034", "task034/game.jsonl"),
    ("033", "task033/game.jsonl"),
    ("031", "task031/game.jsonl"),
    ("030-v1", "task030/v1/game.jsonl"),
    ("030-v2", "task030/v2/game.jsonl"),
    ("029 · 经验迭代", "task029/game.jsonl"),
    ("028 · 经验回用", "task028/game.jsonl"),
    ("025 · 二十旗续玩", "task025/game.jsonl"),
    ("024 · 十旗续玩", "task024/game.jsonl"),
    ("023 · 两旗续玩", "task023/game.jsonl"),
    ("022 · 恢复段", "task022/resumed.jsonl"),
    ("022 · 源局", "task022/source.jsonl"),
    ("021", "task021/game.jsonl"),
    ("020", "task020/game.jsonl"),
    ("020 · 工程", "task020/engineering/check-1.jsonl"),
    ("019", "task019/game.jsonl"),
    ("019 · 工程", "task019/engineering-1.jsonl"),
    ("018C", "task018b/game.jsonl"),
    ("018 · 补跑 01", "task018/rerun-01.jsonl"),
    ("018", "task018/game.jsonl"),
    ("018 · 边界", "task018/engineering-1.jsonl"),
    ("018 · 起点", "task018/engineering-2.jsonl"),
    ("017", "task017/game.jsonl"),
    ("017 · 草地", "task017/grass.jsonl"),
    ("017 · 分层", "task017/layers.jsonl"),
    ("016B", "task016b/game.jsonl"),
    ("016", "task016/game.jsonl"),
    ("016 · 01", "task016/engineering-1.jsonl"),
    ("016 · 02", "task016/engineering-2.jsonl"),
    ("015", "task015/game.jsonl"),
)
CONTINUATIONS = {"023": (2, 10), "024": (10, 20), "025": (20, 30),
                 "028": (20, 26), "029": (20, 26), "030": (20, 22), "031": (10, 22),
                 "033": (10, 16), "034": (0, 10), "035": (10, 16), "036": (16, 20),
                 "038": (0, 10), "041": (0, 10)}
FORMAT = "pool-review-v1"
COLUMNS = ["row", "col", "layer", "type", "hp", "id"]
TEMPLATE = Path(__file__).with_name("pool_review.html.in")


def packet_order(obs):
    return [card_name(p) for p in obs["seed_packets"]]


def frame(obs, line, label, deck_index):
    """Only take coordinates from the native occupancy grid. Cross-check the matching entity."""
    entities = {p["id"]: p for p in obs["plants"]}
    plants = []
    for r, row in enumerate(obs["board"]["occupancy"]):
        for c, cell in enumerate(row):
            for layer in ("base", "main", "armor", "overlay"):
                uid = cell[layer]
                if uid is not None:
                    plant = entities[uid]
                    check(r == plant["row"] and plant["col"] <= c < plant["col"] + plant.get("width", 1),
                          "Plant location mismatch")
                    if c == plant["col"] + plant.get("width", 1) - 1:
                        entities.pop(uid)
                    plants.append([r, c, layer, plant["type"], plant["hp"], uid])
    extra = {}
    if obs["mode"] in TWO_FLAGS or full(obs):
        check(all(p["state"] == "squished" or p.get("bungee_state") == "rising"
                  or full(obs) and p["occupied_layer"] is None
                  for p in entities.values()), "Unplaced live plant")
        extra = dict(features=obs["board"]["features"], zombies=obs["zombies"],
                     residues=[p for p in entities.values() if p["state"] == "squished"],
                     mowers=[[m["row"], m["state"]] for m in obs["mowers"]])
        if full(obs):
            extra["plant_state"] = {p["id"]: {k: p[k] for k in (
                "state", "asleep", "wake_ticks", "working", "width", "imitated", "imitates",
                "state_ticks", "special_ticks", "shooting_ticks")} for p in obs["plants"]}
            extra["detached"] = [p for p in entities.values()
                                 if p["state"] != "squished" and p["bungee_state"] != "rising"]
        if obs["mode"] == ENDLESS or full(obs):
            extra.update(held=[p for p in obs["plants"] if p["bungee_state"] != "none"],
                         prices=prices(obs), terminal=obs["terminal"],
                         working_count=sum(p["working"] for p in obs["plants"]))
        if obs["phase"] == "seed_selection":
            extra["enemy_preview"] = obs["seed_selection"]["enemy_preview"]
    else:
        check(not entities, "Unplaced plant")
    return dict(line=line, labels=[label], tick=obs["tick"], revision=obs["revision"],
                phase=obs["phase"], stage=obs["survival_stage"], wave=obs["wave"], sun=obs["sun"],
                slots=packet_order(obs), deck_index=deck_index, plants=plants, **extra)


def loadout(obs, order, previous, source_line, confirmed_line):
    check(len(set(order)) == len(order) == 10, "Expected ten distinct seeds")
    extra = {}
    if obs["mode"] in TWO_FLAGS or full(obs):
        extra = dict(enemy_preview=obs["seed_selection"]["enemy_preview"], observed=[])
    return dict(stage=obs["survival_stage"], line=source_line, **extra, confirmed_line=confirmed_line,
                order=order, previous=previous, added=[s for s in order if s not in previous],
                removed=[s for s in previous if s not in order],
                moved={s: [previous.index(s), i] for i, s in enumerate(order)
                       if s in previous and previous.index(s) != i}, planted={})


def extract(path, task):
    """Read one complete trajectory. An unconfirmed decision never supplies a deck or plant."""
    with path.open(encoding="utf-8") as stream:
        result, = read_episodes(stream)
    digest = sha256()
    frames, decks = [], []
    shovels, vacant = [], {}
    shovel_offers = 0
    deck_index = None
    seen = set()
    first_plant = set()
    water_bucket = None
    # Retain the annotated highlights of the post-diagnostics game without
    # changing historical snapshots or treating pre-018B logs as diagnostic data.
    archive = task == "018C"
    rear, replanted, diggers = set(), set(), set()
    actions = Counter()
    notice_calls = []
    held_cells = set()
    changes, preview_calls, feedback = [], {}, {}
    saved = []
    # Keep new action receipts between snapshots without duplicating full boards.
    continuation = CONTINUATIONS.get(task[:3])
    tracked_cannon = None
    confirmed = []

    def save(label):
        if frames and frames[-1]["line"] == line:
            frames[-1]["labels"].append(label)
        else:
            frames.append(frame(obs, line, label, deck_index))
            if continuation or task == "Journal":
                frames[-1].update(confirmed=confirmed.copy(),
                                  uncollected=sum(s["value_sun"] for s in obs["collectible_sun"]))
                confirmed.clear()

    with path.open("rb") as stream:
        for number, raw in enumerate(stream, 1):
            digest.update(raw)
            row = json.loads(raw)
            if row["kind"] == "episode_start":
                start = row
                obs, line = start["initial"], number
                check(obs and obs["mode"] in SURVIVAL_MODES, "A confirmed Pool Survival reset is required")
                advanced = obs["mode"] in TWO_FLAGS or full(obs)
                endless = obs["mode"] == ENDLESS
                receipts = endless or full(obs)
                if archive:
                    check(start["run_id"] == "7392d36f402946f79f470f0692798968"
                          and obs["mode"] == HARD and start["agent"] == "llm", "Wrong Task 018C source")
                if advanced:
                    kind = "endless" if endless else "hard"
                    test = (start["agent"] == kind + "_test"
                            and start["engine"].get("engineering_fixture") == kind + "_boundaries")
                    official = start["agent"] == "llm" and "engineering_fixture" not in start["engine"]
                    if full(obs):
                        test = (start["agent"] == "full_test" and
                                start["engine"].get("engineering_fixture") == "full_plants")
                        if task.startswith("020"):
                            check(official == (task == "020"), "Unexpected Task 020 source")
                    check(test or official, "Unknown controller")
                    if task.startswith("019"):
                        check(endless and official == (task == "019"), "Unexpected Task 019 source")
                staged = "stage_planning" in start["config"]
                origin = start.get("resumed_from")
                if continuation:
                    check(staged and endless and full(obs) and official and bool(origin) == (continuation[0] > 0)
                          and start["checkpointing"]["autosave"] and
                          (obs["wave"]["flags_completed"], start["budgets"]["evaluation_flag_cap"]) == continuation,
                          f"Unexpected source for {task}")
                if task in ("034", "035", "035-2", "036"):
                    check("formation_review" in start["config"] and "action_experience" not in start["config"],
                          "Expected a formation run without experience")
                if task in ("034", "038", "041"):
                    check(not obs["plants"] and obs["sun"] == {"balance": 50, "pending": 0},
                          "Expected a fresh formation run")
                if task in ("038", "041"):
                    check("formation_review" in start["config"] and
                          start["config"].get("action_experience", {}).get("version") == "task037-v1",
                          "Expected the fresh run with task037-v1")
                if task.startswith(("024", "025", "028", "029", "030", "031", "033")):
                    tracked_cannon = obs["board"]["occupancy"][3][3]["main"]
                    check(any(p["id"] == tracked_cannon and p["type"] == "cob_cannon" and p["hp"] == 144
                              for p in obs["plants"]), "Missing original pool cannon")
                if task.startswith("022"):
                    check(staged and endless and full(obs) and official and "checkpointing" in start
                          and bool(origin) == (task == "022 · 恢复段"), "Unexpected Task 022 source")
                if task == "021":
                    check(staged and endless and full(obs) and official, "Unexpected Task 021 source")
                fixed = start["fixture_setup"]["selection"] == "fixture"
                if fixed:
                    decks.append(loadout(obs, packet_order(obs), [], line, line))
                    deck_index = 0
                save("initial")
                if origin:
                    save("恢复起点")
                if obs["phase"] == "seed_selection":
                    save("selection")
            elif row["kind"] == "checkpoint_saved":
                receipt = row["checkpoint"]
                issues = receipt["manifest"].get("warnings", [])
                save("保存成功（记忆警告）" if issues else "保存检查点")
                saved.append(dict(id=receipt["id"], line=number, frame=len(frames)-1,
                                  boundary=receipt["manifest"]["boundary"]))
                if issues:
                    saved[-1]["warnings"] = issues
            elif row["kind"] == "model_call":
                knowledge = None
                if task == "041" or task == "Journal" and "used" in row["input"].get("mechanics", {}):
                    receipt = row["input"]["mechanics"]
                    check(receipt["assembler"] == "pool-assembly-v2", "Expected decision knowledge")
                    knowledge = dict(call=row["call"], line=number, scenes=receipt["scenes"],
                                     used=receipt["used"], bytes=receipt["bytes"], fragment=receipt["fragment"])
                if "formation_input_version" in row["input"]:
                    feedback[row["call"]] = json.loads(row["input"]["prompt"])["previous_stage"]
                if has_cli_notice(row):
                    notice_calls.append(row["call"])
                if staged:
                    proposed = row["plan_proposed"]
                    preview = row["seen_preview"]
                    if preview:
                        preview_calls.setdefault(preview["revision"], row["call"])
            elif row["kind"] == "decision":
                action, action_line = row["action"], number
                if any(a["type"] == "shovel" for a in row["legal_actions"]):
                    shovel_offers += 1
            elif row["kind"] == "transition":
                new = row["observation"]
                actions[action["type"]] += 1
                if action["type"] == "shovel":
                    event, = row["events"]  # validated against this action by read_episodes
                    save("dig_before")
                    dig = dict(event=event, action_line=action_line, line=number, before_frame=len(frames) - 1,
                               requested_ticks=row["requested_ticks"], executed_ticks=row["executed_ticks"],
                               replant_frame=None)
                    shovels.append(dig)
                    vacant.setdefault((event["row"], event["col"]), []).append(dig)
                if row["stop_reason"] == "stage_transition":
                    save("before")
                if action["type"] == "select_seeds":
                    previous = obs["seed_selection"]["previous"]
                    order = [card_name(c) for c in action["seeds"]]
                    check(order == packet_order(new) and frames[-1]["line"] == line, "Unconfirmed loadout")
                    deck_index = len(decks)
                    decks.append(loadout(obs, order, previous, action_line, number))
                    diggers.clear()
                    # At this instant the native slots were empty. Link the subsequent choice
                    # separately, leaving both the observation and its source line intact.
                    frames[-1]["choice_index"] = deck_index
                if action["type"] == "plant":
                    seed = packet_order(obs)[action["slot"]]
                    used = decks[deck_index]["planted"]
                    used[seed] = used.get(seed, 0) + 1
                # The same coordinates and label may recur in a later stage.
                annotations = []
                upgrades = []
                if receipts and action["type"] == "plant" and seed in UPGRADES:
                    cell = obs["board"]["occupancy"][action["row"]][action["col"]]
                    parent = cell[UPGRADES[seed][0]]
                    # A same-cell follow-up is an upgrade of the replant only if its ID matches.
                    if parent:
                        upgrades = [d for d in shovels if d["replant_frame"] is not None and
                                    frames[d["replant_frame"]]["plant_action"]["plant_id"] == parent]
                if advanced and start["agent"] == "llm" and action["type"] == "plant":
                    r, c = action["row"], action["col"]
                    if seed in ("cherry_bomb", "jalapeno") and used[seed] == 1:
                        title = ("樱桃炸弹" if seed == "cherry_bomb" else "火爆辣椒") + f" ({r},{c})"
                        save(title + " · 种植前")
                        annotations.append(title + f" · 推进 {row['executed_ticks']} ticks 后")
                    if seed == "winter_melon" and obs["board"]["occupancy"][r][c]["main"] in replanted:
                        save(f"重种的西瓜投手 ({r},{c}) · 升级前")
                        annotations.append(f"第 {row['index']} 步 · ({r},{c}) 升级为冰西瓜")
                highlights = []
                if full(obs):
                    if action["type"] == "fire_cob":
                        save("瞄准前")
                        annotations.append("玉米炮发射指令" if row["events"][0]["type"] == "cob_fired" else "瞄准取消")
                    if action["type"] == "plant" and seed.startswith("imitater:"):
                        annotations.append("种下模仿者")
                    if any(z["side"] == "friendly" for z in new["zombies"]):
                        highlights.append("魅惑友军")
                    if any(x["type"] == "crater" for x in new["board"]["features"]):
                        highlights.append("毁灭菇弹坑")
                    for p in new["plants"]:
                        if p["imitated"]:
                            highlights.append("变身完成")
                        if p["wake_ticks"] > 0:
                            highlights.append("唤醒中")
                        if p["type"] in ("coffee_bean", "cob_cannon", "imitater", "potato_mine", "squash"):
                            highlights.append(p["state"])
                if advanced:
                    if deck_index is not None:
                        deck = decks[deck_index]
                        deck["observed"] = sorted(set(deck["observed"]) | {z["type"] for z in new["zombies"]})
                        if archive or receipts:
                            diggers.update(z["id"] for z in new["zombies"] if z["type"] == "digger")
                            deck["observed_diggers"] = len(diggers)
                    if start["agent"] == "llm":
                        if new["wave"]["spawned"] == 10:
                            highlights.append("first_flag_wave")
                        if new["wave"]["flags_completed"] == 1:
                            highlights.append("first_flag")
                        if action["type"] == "plant" and packet_order(obs)[action["slot"]] == "cattail":
                            highlights.append("first_cattail")
                        # Follow one water-lane bucket across confirmed states, never infer a kill.
                        armored = {z["id"] for z in obs["zombies"]
                                   if z["type"] == "buckethead" and z["health"]["helmet"] > 0
                                   and obs["board"]["terrain"][z["row"]][0] == "water"}
                        for z in new["zombies"]:
                            if water_bucket is None and z["id"] in armored and z["health"]["helmet"] <= 0:
                                water_bucket = z["id"]
                                save("water_armor")
                                highlights.append("water_unarmored")
                            if z["id"] == water_bucket and z["state"] == "dying":
                                highlights.append("water_dying")
                    lost, hurt, mowers = combat_changes(obs, new, action)
                    if task == "041":
                        for plant in lost:
                            annotations.append(f"{plant['type']} ({plant['row']},{plant['col']}) 离场或压扁")
                    if tracked_cannon:
                        if any(p["type"] in ("sunflower", "twin_sunflower") for p in lost):
                            save("向日葵损失前")
                            annotations.append("向日葵损失后")
                        if any(p["id"] == tracked_cannon for p in lost + hurt):
                            save("原水路炮变化前")
                            annotations.append("原水路炮变化后")
                        for p in lost:
                            if p["type"] == "cob_cannon":
                                save(f"玉米炮 ({p['row']},{p['col']}) 离场前")
                                annotations.append(f"第 {row['index']} 步 · 玉米炮离场或压扁")
                    if "loss" not in seen and lost:
                        save("before_loss")
                        highlights.append("loss")
                    if ("rear" not in seen and any(p["col"] < 2 for p in lost + hurt)):
                        save("before_rear")
                        highlights.append("rear")
                    if "mower" not in seen and mowers and new["phase"] == "playing":
                        highlights.append("mower")
                    for z in new["zombies"]:
                        if z["type"] == "digger" and z["state"].startswith("digger_"):
                            highlights.append(z["state"])
                        elif z["type"] in ("balloon", "gargantuar", "imp", "dolphin_rider", "zamboni",
                                           "jack_in_the_box", "pogo", "ladder", "catapult", "bobsled"):
                            highlights.append(z["type"])
                    for item in new["board"]["features"]:
                        if item["type"] == "ice" and item["first_col"] is not None:
                            highlights.append("ice")
                        elif item["type"] == "ladder":
                            highlights.append("placed_ladder")
                    if any(p["state"] == "squished" for p in new["plants"]):
                        highlights.append("squished")
                if receipts:
                    for z in new["zombies"]:
                        if z["type"] == "bungee" and z["state"].startswith("bungee_"):
                            highlights.append(z["state"])
                        if z["type"] == "redeye_gargantuar":
                            highlights.append(z["type"])
                            if z["state"] == "gargantuar_throwing":
                                highlights.append("red_throw")
                        if z["state"] == "imp_getting_thrown":
                            highlights.append(z["state"])
                    old_holds = {p["id"]: p["bungee_state"] for p in obs["plants"] if p["bungee_state"] != "none"}
                    holds = {p["id"]: p["bungee_state"] for p in new["plants"] if p["bungee_state"] != "none"}
                    if holds != old_holds:
                        if not old_holds:
                            save("抓取前一帧")
                        annotations.append(f"抓取中或提起 {len(holds)} 株" if holds else "抓取状态结束")
                    if action["type"] == "plant":
                        spot = (action["row"], action["col"])
                        if spot in held_cells:
                            held_cells.remove(spot)
                            annotations.append("抓取后同格种植")
                    # Long steps can miss the lift animation. Track a former hold
                    # only when that entity leaves the grid or is no longer present.
                    if old_holds:
                        absent = old_holds.keys() - {p["id"] for p in new["plants"]}
                        held_cells.update((p["row"], p["col"]) for p in obs["plants"]
                                          if p["id"] in absent and old_holds[p["id"]] == "grabbed")
                    for p in new["plants"]:
                        if p["bungee_state"] != "none":
                            highlights.append(p["bungee_state"])
                            if p["occupied_layer"] is None:
                                if old_holds.get(p["id"]) != "rising":
                                    held_cells.add((p["row"], p["col"]))
                                cell = new["board"]["occupancy"][p["row"]][p["col"]]
                                if cell[p["type_layer"]]:
                                    highlights.append("reoccupied")
                    if lost and deck_index is not None:
                        deck = decks[deck_index]
                        if len(lost) >= 3:
                            save("多株离场前")
                            annotations.append(f"{len(lost)} 株离场或压扁")
                        elif "absent" not in deck and "loss" in seen:
                            save("before_loss")
                            annotations.append("loss")
                        deck.setdefault("absent", Counter()).update(p["type"] for p in lost)
                    if mowers and new["phase"] == "playing" and "mower" in seen:
                        annotations.append("mower")
                    if action["type"] == "plant":
                        placement, = (e for e in row["events"] if e["type"] == "planted")
                        paid = decks[deck_index].setdefault("paid", {}).setdefault(seed, [])
                        if seed in UPGRADES and (not paid or upgrades):
                            save("upgrade_before")
                            annotations.append("upgrade_after")
                        paid.append(placement["cost_sun"])
                if archive:
                    if new["phase"] == "won" and obs["phase"] == "finishing":
                        available = sum(m["state"] == "available" for m in obs["mowers"])
                        save(f"胜利结算前 · {available} 辆小推车可用")
                    for p in hurt:
                        if p["col"] > 1 or p["type"] in rear:
                            continue
                        rear.add(p["type"])
                        hp = next(q["hp"] for q in new["plants"] if q["id"] == p["id"])
                        cell = f"后排 ({p['row']},{p['col']})"
                        save(f"{cell} · 受损前 {p['hp']} HP")
                        annotations.append(f"{cell} · 受损后 {hp} HP")
                    flags = new["wave"]["flags_completed"]
                    if new["phase"] == "playing" and flags > max(1, obs["wave"]["flags_completed"]):
                        annotations.append(f"守住第 {flags} 旗")
                if continuation or task == "Journal":
                    item = dict(step=row["index"], type=action["type"], ticks=row["executed_ticks"])
                    if action["type"] == "plant":
                        item.update(seed=seed, row=action["row"], col=action["col"], cost=placement["cost_sun"])
                        if seed == "blover" and used[seed] == 1:
                            save("本阶段首次三叶草前")
                            annotations.append("三叶草种下后")
                        if (tracked_cannon or task in ("034", "035-2", "036", "038")) and seed == "cob_cannon":
                            annotations.append(f"第 {row['index']} 步 · 新建玉米炮 ({item['row']},{item['col']})")
                        if task.startswith(("025", "028", "029", "030", "031", "033", "034", "035", "036", "038")) and seed.split(":")[-1] in ("sunflower", "twin_sunflower"):
                            annotations.append(f"第 {row['index']} 步 · 种植生产卡 ({item['row']},{item['col']})")
                    elif action["type"] == "collect_sun":
                        sun = next(s for s in obs["collectible_sun"] if s["id"] == action["id"])
                        item.update(value=sun["value_sun"])
                    elif action["type"] == "shovel":
                        item.update(seed=event["seed"], row=event["row"], col=event["col"])
                    elif action["type"] == "fire_cob":
                        item.update(row=action["row"], col=action["col"], result=row["events"][0]["type"])
                    if knowledge:
                        item["knowledge"] = knowledge
                        if action["type"] == "fire_cob":
                            item["target_id"] = action["target_id"]
                    confirmed.append(item)
                    if new["wave"]["flags_completed"] > obs["wave"]["flags_completed"]:
                        annotations.append(f"累计 {new['wave']['flags_completed']} 旗")
                obs, line = new, number
                for key in highlights:
                    if key not in seen:
                        seen.add(key)
                        save(key)
                for label in annotations:
                    save(label)
                if action["type"] == "fire_cob":
                    frames[-1]["cannon_event"] = dict(row["events"][0], action_line=action_line)
                reason = row["stop_reason"]
                if reason == "stage_transition":
                    save("handoff")
                elif reason == "seed_selection":
                    deck_index = None
                    save("selection")
                elif reason == "stage_started":
                    if fixed:
                        decks.append(loadout(obs, packet_order(obs), decks[-1]["order"], line, line))
                        deck_index = len(decks) - 1
                    save("after" if obs["survival_stage"] else "entry")
                elif reason == "finishing":
                    save("settling")
                elif action["type"] == "select_seeds":
                    save("starting")
                if task in ("041", "Journal"):
                    save(f"第 {row['index']} 步 · {action['type']}")
                if staged and row["plan_resolution"]["committed"]:
                    resolution = row["plan_resolution"]
                    cleared = resolution["operation"] == "clear"
                    save("清空计划" if cleared else "更新计划")
                    changes.append(dict(resolution, frame=len(frames) - 1, action=action["type"],
                                        intent=None if cleared else proposed))
                if action["type"] == "shovel":
                    save("dig_after")
                    dig["after_frame"] = len(frames) - 1
                if action["type"] == "plant":
                    # Multiple layers may have been removed before the next same-cell placement.
                    matches = vacant.pop((action["row"], action["col"]), [])
                    first = deck_index not in first_plant
                    if first:
                        first_plant.add(deck_index)
                        save("plant")
                    if matches:
                        save("replant")
                        if archive and seed == "melon_pult":
                            cell = obs["board"]["occupancy"][action["row"]][action["col"]]
                            if cell["main"] is not None:
                                replanted.add(cell["main"])
                        for match in matches:
                            match["replant_frame"] = len(frames) - 1
                            match["replant_tick"] = obs["tick"] - row["executed_ticks"]
                    for dig in upgrades:
                        dig["upgrade_frame"] = len(frames) - 1
                    if first or matches or (receipts and frames[-1]["line"] == line):
                        frames[-1]["plant_action"] = dict(seed=seed, line=action_line, row=action["row"],
                                                           col=action["col"], slot=action["slot"])
                        if receipts:
                            frames[-1]["plant_action"].update(cost_sun=placement["cost_sun"],
                                                              plant_id=placement["plant_id"])
                # A few illustrative states between flags, taken only when actually present.
                for key, present in (
                        ("stack", any(c["base"] and c["main"] and c["armor"]
                                      for cells in obs["board"]["occupancy"] for c in cells)),
                        ("winter", any(p["type"] == "winter_melon" for p in obs["plants"]))):
                    if key not in seen and present:
                        seen.add(key)
                        save(key)
        save("last")
    cfg = start["config"]
    extra = dict(mode=obs["mode"], engineering=start["engine"].get("engineering_fixture"),
                 observation_version=start["initial"].get("observation_version")) if advanced else {}
    if full(obs):
        extra["plant_catalog"] = obs["plant_catalog"]
    if endless:
        extra["evaluation_flag_cap"] = start["budgets"]["evaluation_flag_cap"]
    if "action_experience" in cfg:
        # Always use the run snapshot. The selected file may have changed since play.
        extra["action_experience"] = cfg["action_experience"]
    if staged:
        # A boundary can be observed without requesting another selection.
        previews = [dict(frame=i, first_call=preview_calls.get(f["revision"]))
                    for i, f in enumerate(frames) if f["phase"] == "seed_selection"]
        extra["stage_memory"] = dict(config=cfg["stage_planning"], previews=previews, changes=changes)
        if "formation_review" in cfg:
            extra["formation_review"] = {k: v for k, v in cfg["formation_review"].items()
                                         if k not in ("guide", "mechanics")}
            for preview in previews:
                if preview["first_call"] is not None:
                    preview["previous_stage"] = feedback[preview["first_call"]]
    if "checkpointing" in start:
        initial = start["initial"]
        flags = initial["wave"]["flags_completed"]
        parent = None
        if origin:
            manifest = origin["manifest"]
            parent = dict(id=origin["id"], run_id=manifest["run_id"], boundary=manifest["boundary"],
                          previous=initial["seed_selection"]["previous"])
            extra["stage_memory"]["imported"] = imported_memory(start)["prior_plan"]
            issues = start.get("checkpoint_import", {}).get("warnings")
            if issues:
                parent["warnings"] = issues
                frames[0]["labels"].append("载入成功（记忆警告）")
        extra["continuation"] = dict(parent=parent, saves=saved, start_flags=flags,
                                     added_flags=obs["wave"]["flags_completed"] - flags)
        if tracked_cannon:
            extra["continuation"]["tracked_cannon"] = tracked_cannon
        # Preserve the original Task 022 rejection without embedding arbitrary exception text.
        if (result["outcome"] == "error" and result["detail"] == "Invalid committed plan stage"
                and start["checkpointing"]["autosave"] and obs["phase"] == "seed_selection"):
            extra["continuation"]["save_error"] = result["detail"]
            frames[-1]["labels"].append("计划校验失败，未保存")
    if archive or receipts:
        extra.update(action_counts=actions, cli_notice_calls=notice_calls)
    # Keep the task directory even when engineering or version branches sit below it.
    nested = path.parent.parent.name == "task" + task[:3]
    source = Path(*path.parts[-3:]) if nested else Path(*path.parts[-2:])
    return dict(task=task, source=f"logs/{source.as_posix()}", sha256=digest.hexdigest(),
                run_id=start["run_id"], episode_id=start["episode_id"], agent=start["agent"],
                controller="fixed" if fixed else {"rule": "rule", "shovel_test": "test",
                                                   "hard_test": "test", "endless_test": "test", "full_test": "test"}.get(start["agent"], "model"), **extra,
                **({"shovels": shovels, "shovel_offers": shovel_offers}
                   if "shovel" in start["engine"].get("step_actions", []) else {}),
                cli_version=cfg.get("cli_version", cfg.get("version") if result["reason"] != "cli_version" else None),
                cli_min_version=cfg.get("cli_min_version"), legacy_version=cfg.get("version"),
                model=cfg.get("model"), effort=cfg.get("reasoning_effort"),
                terrain=[row[0] for row in start["initial"]["board"]["terrain"]],
                result={k: result[k] for k in ("outcome", "reason", "steps", "decisions", "ticks",
                                                "elapsed_s", "model_calls", "model_retries", "token_usage")},
                decks=decks, frames=frames)


def collect(root, sources=SOURCES):
    optional = ("018", "019", "020", "021", "022", *CONTINUATIONS)
    return dict(format=FORMAT, plant_columns=COLUMNS,
                runs=[extract(root / name, task) for task, name in sources
                      if not task.startswith(optional) or (root / name).exists()])


def dump(data):
    """Keep each source record, deck and frame on a separate line for small diffs."""
    def compact(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

    lines = ["{", '  "format": ' + compact(data["format"]) + ',',
             '  "plant_columns": ' + compact(data["plant_columns"]) + ',', '  "runs": [']
    for i, run in enumerate(data["runs"]):
        lines.append("    {")
        for key, value in run.items():
            if key not in ("frames", "decks"):
                lines.append(f'      "{key}": {compact(value)},')
        for key in ("decks", "frames"):
            lines.append(f'      "{key}": [')
            for j, item in enumerate(run[key]):
                lines.append("        " + compact(item) + ("," if j + 1 < len(run[key]) else ""))
            lines.append("      ]" + ("," if key == "decks" else ""))
        lines.append("    }" + ("," if i + 1 < len(data["runs"]) else ""))
    return "\n".join([*lines, "  ]", "}", ""])


def read_snapshots(paths):
    """Combine separately published JSON files in display order, without rewriting history."""
    runs = []
    tasks = set()
    for path in paths:
        with (gzip.open(path, "rt", encoding="utf8") if path.suffix == ".gz" else path.open(encoding="utf8")) as source:
            data = json.load(source)
        check(data["format"] == FORMAT and data["plant_columns"] == COLUMNS and data["runs"],
              f"Unexpected review format in {path}")
        for run in data["runs"]:
            check(run["task"] not in tasks, f"Duplicate review task: {run['task']}")
            tasks.add(run["task"])
            runs.append(run)
    return dict(format=FORMAT, plant_columns=COLUMNS, runs=runs)


def render(data):
    check(data["format"] == FORMAT and data["plant_columns"] == COLUMNS and data["runs"],
          "Unexpected review format")
    # No fetch needed on file://. Never interpolate trace strings as HTML.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    spatial = json.dumps(viewer_inputs(data["runs"]), ensure_ascii=False, separators=(",", ":"))
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("__SPATIAL_JS__", TEMPLATE.with_name("spatial.js").read_text(encoding="utf-8"))
            .replace("__SPATIAL_DATA__", spatial.replace("<", "\\u003c"))
            .replace("__POOL_DATA__", payload.replace("<", "\\u003c")))


def task041(root):
    """Attach native row references offline. Never feed a review page to a model."""
    data = collect(root, (("041", "task041/game.jsonl"),))
    return attach_research(data,root / "task041/native.jsonl")


def attach_research(data,native):
    run, = data["runs"]
    frames = run["frames"]
    check(len(frames) == run["result"]["steps"] + 1, "Expected every confirmed frame")
    from observe_mechanics import integrity, records
    errors = []
    headers = integrity(native, errors)
    check(not errors and len(headers) == 1 and headers[0]["run"] == run["run_id"]
          and headers[0]["episode"] == run["episode_id"], "Unmatched Observer file")
    step = 1
    for line, event in records(native):
        if event["event"] in ("begin", "end"):
            continue
        # Aiming outside the update can occur at the previous step's final tick.
        while step < len(frames) and frames[step]["tick"] < event["tick"]:
            step += 1
        index = step
        if (event["event"] in ("aim", "accepted") and event["rule"] == "timing.cob"
                and frames[step]["tick"] == event["tick"] and step + 1 < len(frames)
                and frames[step+1]["confirmed"][0]["type"] == "fire_cob"
                and event["action"]["target_id"] == frames[step+1]["confirmed"][0]["target_id"]):
            index += 1
        refs = frames[index].setdefault("research", {})
        refs.setdefault(event["rule"] + "/" + event["event"], []).append(line)
    return data


def task043(root):
    from decision_journal import generate
    from spatial_inputs import extract as offers
    from spatial_history import SPLASH
    path = root / "task043/game.jsonl"
    data = collect(root,(("Journal","task043/game.jsonl"),))
    run, = data["runs"]
    run.update(task="043",journal=generate(path),spatial_offers=offers(path),splash=SPLASH)
    check(run["sha256"]==run["journal"]["sha256"]==run["spatial_offers"]["sha256"],"Different sources")
    with path.open() as stream:
        for row in map(json.loads,stream):
            if row["kind"]=="model_call":
                inp = row["input"]
                entry = run["journal"]["entries"][row["call"]-1]
                if "history_receipt" in inp:
                    entry.update(history=json.loads(inp["prompt"])["spatial_history"],receipt=inp["history_receipt"])
                if "melon_range" in inp:
                    check(SPLASH in inp["instructions"],"Splash missing")
                    entry["range"] = inp["melon_range"]
            if row["kind"] in ("episode_start","transition"):
                obs = row["initial"] if row["kind"]=="episode_start" else row["observation"]
                run["frames"][row.get("index",0)]["packet_state"] = [
                    [p["seed"],p["cost_sun"],p["cooldown_ticks"],p["active"]] for p in obs["seed_packets"]]
    for key in ("decks", "frames"):
        run[key] = run.pop(key)  # Match the portable archive order.
    return attach_research(data,root/"task043/native.jsonl")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, help="Single staged run, all steps and decision index")
    parser.add_argument("--journal-index", type=Path, help="Attach derived index to one matching snapshot")
    parser.add_argument("--task043", action="store_true", help="All frames with public journal and separate observer references")
    parser.add_argument("--task041", action="store_true", help="All confirmed frames and separate research references")
    parser.add_argument("--logs", type=Path, default=Path("logs"))
    parser.add_argument("--from-json", type=Path, action="append",
                        help="Use published snapshots without local logs. Repeat in display order.")
    parser.add_argument("--export", type=Path, help="Write a compact review JSON alongside the HTML")
    parser.add_argument("--html", type=Path, default=Path("logs/review/pvz_review.html"))
    args = parser.parse_args()
    if sum(map(bool, (args.task041, args.task043, args.from_json, args.journal))) > 1:
        parser.error("Choose one source")
    if args.journal:
        from decision_journal import generate
        data = collect(args.logs, (("Journal", args.journal.resolve()),))
        run, = data["runs"]
        run["journal"] = generate(args.journal)
        check(run["sha256"] == run["journal"]["sha256"], "Trajectory changed")
    elif args.task043:
        data = task043(args.logs)
    elif args.task041:
        data = task041(args.logs)
    elif args.from_json:
        data = read_snapshots(args.from_json)
    else:
        data = collect(args.logs)
    if args.journal_index:
        run, = data["runs"]
        journal = json.loads(gzip.decompress(args.journal_index.read_bytes()))
        check("journal" not in run and run["sha256"] == journal["sha256"] and run["run_id"] == journal["run"]
              and run["episode_id"] == journal["episode"], "Wrong journal source")
        run["journal"] = journal
    page = render(data)
    if args.html.suffix != ".html" or args.export and not args.export.name.endswith((".json", ".json.gz")):
        parser.error("Expected .html and .json output files")
    if args.export:
        args.export.parent.mkdir(parents=True, exist_ok=True)
        if args.export.suffix == ".gz":
            args.export.write_bytes(gzip.compress(dump(data).encode(), mtime=0))
        else:
            args.export.write_text(dump(data), encoding="utf-8")
    args.html.parent.mkdir(parents=True, exist_ok=True)
    args.html.write_text(page, encoding="utf-8")
    print(args.html, [(r["task"], len(r["frames"])) for r in data["runs"]])


if __name__ == "__main__":
    main()
