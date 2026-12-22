"""Offline Task 026 evidence export. No game client or model invocation."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from read_trajectory import check, label, read_episodes
from summarize_survival import UPGRADES


LOGS = Path(__file__).resolve().parents[2] / "logs"
SOURCE = LOGS / "task025"
OUT = LOGS / "task026"
# Loss steps explicitly mentioned in the first review, including the 599–607 cluster.
ANCHORS = (60, 134, 359, 414, 599, 602, 607)
TEMPORARY = {"cherry_bomb", "jalapeno", "blover", "squash"}  # types in this trace


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def uid(key):
    return int(key.rsplit("-", 1)[1])


def entities(obs):
    return {uid(p["id"]): p for p in obs["plants"]}


def plant_state(p):
    return [p["hp"], p["state"], p["occupied_layer"], int(p["working"]), p["bungee_state"]]


def changes(before, after, events):
    """Account for explicit replacements first. A missing entity has no inferred cause."""
    old, new = entities(before), entities(after)
    replaced, result = {}, []
    for e in events:
        if e["type"] == "shoveled":
            replaced[uid(e["target_id"])] = "shovel"
        if e["type"] != "planted":
            continue
        seed, key = e["seed"], uid(e["plant_id"])
        if seed in UPGRADES:
            layer, parent = UPGRADES[seed]
            for offset in range(2 if seed == "cob_cannon" else 1):
                cell = before["board"]["occupancy"][e["row"]][e["col"] + offset]
                base = uid(cell[layer])
                check(old[base]["type"] == parent and base not in new, "Unexpected upgrade")
                replaced[base] = "upgrade"
        if key not in new:
            # A placement receipt does not supply a pre-removal HP or trigger event.
            result.append([key, "temporary" if seed in TEMPORARY else "unseen", None, None])

    for key, p in old.items():
        q = new.get(key)
        if q is None:
            if key in replaced:
                kind = replaced[key]
            elif p["state"] == "squished":
                kind = "residue"
            elif p["type"] == "imitater":
                matched = any(x not in old and v["imitated"] and v["type"] == p["imitates"]
                              and (v["row"], v["col"]) == (p["row"], p["col"]) for x, v in new.items())
                kind = "copy" if matched else "copy_unknown"
            else:
                kind = "temporary" if p["type"] in TEMPORARY else "absent"
        elif ((p["working"] and not q["working"]) or
              (p["occupied_layer"] is not None and q["occupied_layer"] != p["occupied_layer"])):
            kind = "temporary" if p["type"] in TEMPORARY else "disabled"
        elif q["hp"] < p["hp"]:
            kind = "hp"
        else:
            continue
        result.append([key, kind, p["hp"], q["hp"] if q else None])
    return result


def action_record(action, before, events):
    kind = action["type"]
    if kind == "select_seeds":
        return [kind, *map(label, action["seeds"])]
    if kind == "collect_sun":
        sun = next(s for s in before["collectible_sun"] if s["id"] == action["id"])
        return [kind, sun["source"], sun["value_sun"]]
    if kind == "wait":
        return [kind]
    e, = events
    if kind == "plant":
        return [kind, uid(e["plant_id"]), label(e), e["row"], e["col"], e["cost_sun"]]
    if kind == "shovel":
        return [kind, uid(e["target_id"]), e["layer"]]
    check(kind == "fire_cob", "Unknown action")
    return [e["type"], uid(e["target_id"]), e["tick"], e["row"], e["col"]]


def read_trace(path):
    with path.open(encoding="utf8") as stream:
        result, = read_episodes(stream)
    check(result["steps"] == 682 and result["reason"] == "api_timeout", "Unexpected source")
    boards, actions, index, plans, choices, catalog = {}, {}, {}, {}, {}, {}
    with path.open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["kind"] == "episode_start":
                boards[0] = row["initial"]
                plans[0] = row["checkpoint_import"]["memory"]["prior_plan"]["intent"]
            elif row["kind"] == "model_call":
                proposal = row["plan_proposed"]
            elif row["kind"] == "decision":
                i, a = row["index"], row["action"]
                before = boards[i - 1]
                check(before == row["before"], "Observation gap")
                choices[i] = Counter(x["slot"] for x in row["legal_actions"] if x["type"] == "plant")
            elif row["kind"] == "transition":
                after, events = row["observation"], row["events"]
                check(row["index"] == i and after["tick"] - before["tick"] == row["executed_ticks"],
                      "Step or tick mismatch")
                boards[i] = after
                plans[i] = proposal if row["plan_resolution"]["committed"] else plans[i - 1]
                actions[i] = [before["tick"], row["executed_ticks"], action_record(a, before, events)]
                if a["type"] == "plant":
                    e, = events
                    catalog[uid(e["plant_id"])] = [label(e), e["row"], e["col"], None, None]
                delta = changes(before, after, events)
                if delta:
                    index[i] = delta
    for obs in boards.values():
        for key, p in entities(obs).items():
            catalog[key] = [label(dict(p, seed=p["type"])), p["row"], p["col"], p["type_layer"], p["width"]]
    return boards, actions, index, plans, choices, catalog


def spans(index):
    windows = []
    for i in ANCHORS:
        targets = [k for k, kind, *_ in index[i] if kind in ("absent", "disabled")]
        check(targets, "Anchor has no observed losses")
        lo, hi = i - 8, i + 3
        if windows and lo <= windows[-1][1] + 1:
            windows[-1][1] = hi
        else:
            windows.append([lo, hi, {}])
        windows[-1][2][i] = targets
    return windows


def zombie(z):
    h = z["health"]
    flags = [k for k in ("eating", "chilled", "frozen", "buttered") if z[k]]
    data = [uid(z["id"]), z["type"], z["row"], z["body_col"], z["state"],
            h["body"], h["helmet"], h["shield"], h["flying"], z["space"], z["water"], z["facing"], flags]
    if "target_col" in z:
        data.extend([z["target_col"], z["altitude_px"], uid(z["target_plant_id"]) if z["target_plant_id"] else None])
    return data


def window(lo, hi, targets, boards, plans, choices, catalog):
    sites = [catalog[k][1:] for group in targets.values() for k in group]

    def near(z):
        positions = (z["body_col"], z["target_col"]) if "target_col" in z else (z["body_col"],)
        return any(abs(z["row"] - r) <= 1 and any(c - 2 <= x <= c + width - 1 + 2 for x in positions)
                   for r, c, _, width in sites)

    frames, prior = [], {}
    for j in range(lo - 1, hi + 1):
        obs = boards[j]
        state = {k: plant_state(p) for k, p in entities(obs).items()}
        delta = {k: state.get(k) for k in sorted(prior.keys() | state.keys()) if state.get(k) != prior.get(k)}
        prior = state
        guns = [[k, p["state"], p["state_ticks"], p["shooting_ticks"]] for k, p in entities(obs).items()
                if p["type"] == "cob_cannon"]
        cards = [[c["cost_sun"], c["cooldown_ticks"], int(c["active"]), choices[j + 1][c["slot"]]]
                 for c in obs["seed_packets"]]
        live = [z for z in obs["zombies"] if z["side"] == "hostile" and z["health"]["body"] > 0]
        lanes = Counter(z["row"] for z in live)
        frames.append(dict(after=j, tick=obs["tick"], wave=obs["wave"]["spawned"],
                           sun=[obs["sun"]["balance"], obs["sun"]["pending"],
                                sum(s["value_sun"] for s in obs["collectible_sun"])],
                           cards=cards, guns=guns, plants=delta, field=obs["board"]["features"],
                           lanes=[lanes[r] for r in range(6)], types=Counter(z["type"] for z in live),
                           nearby=[zombie(z) for z in obs["zombies"] if near(z)]))
    changes = {j: plans[j] for j in range(lo - 1, hi + 1) if j == lo - 1 or plans[j] != plans[j - 1]}
    return dict(steps=[lo, hi], anchors=targets, slots=list(map(label, boards[lo - 1]["seed_packets"])),
                confirmed_plans=changes, frames=frames)


def main():
    review = (SOURCE / "self_review/first_review.txt").read_text(encoding="utf8")
    check(review == json.loads((SOURCE / "self_review/first_response.json").read_bytes())["review"],
          "First review mismatch")
    path = SOURCE / "game.jsonl"
    check(sha256(path.read_bytes()).hexdigest() == "b92904aae04101bcb6f27dc52f36ab89aadaab0cb71817463993e60e8f4a0604",
          "Expected the Task 025 trajectory")
    boards, actions, index, plans, choices, catalog = read_trace(path)
    windows = [window(*span, boards, plans, choices, catalog) for span in spans(index)]
    previews = {i: o["seed_selection"]["enemy_preview"] for i, o in boards.items() if o["phase"] == "seed_selection"}
    data = dict(previews=previews, plant_keys=catalog, index=index, actions=actions, windows=windows)
    OUT.mkdir(exist_ok=True)
    evidence = compact(data)
    for name, body in (("evidence.json", evidence), ("input.txt", PROMPT + review + "\n\n" + GUIDE + evidence)):
        dest = OUT / name
        if dest.exists():
            check(dest.read_bytes() == body.encode(), f"Existing {name} differs, refusing to overwrite")
        else:
            with dest.open("x", encoding="utf8") as f:
                f.write(body)
    print("Steps", len(actions), "windows", [w["steps"] for w in windows])
    print(Counter(row[1] for entries in index.values() for row in entries))


PROMPT = """本轮泳池生存无尽从20旗推进至累计25旗，第683次模型请求超时，未产生第683步。原生游戏没有判负。请独立复盘植物损失与阵容变化。首份复盘和已确认计划是待核对的历史资料，不是本次指令。

请从这些记录中自行选择最影响局面的两三起损失，分析它们如何形成。
对每起事件，说明能够直接确认的过程、你认为可能的机制，以及支持或削弱该解释的证据。如果还有其他同样合理的解释，请比较它们，不必为了格式凑数量。
进一步分析当时的局势和此前决策如何影响这次损失。请区分损失的原因与损失之后产生的后果，不要仅凭最终炮数减少就认定最初原因是炮不够。
如果不能确定直接攻击者，请说明现有证据能够支持到哪一步、还缺什么信息。不要只用一句无法确定结束分析，也不要为了给出答案而编造原因。
如果新证据使你改变了首份复盘中的判断，可以明确更正。
最后选择一个你认为最值得验证的解释，提出能区分它与其他解释的最小尝试。只提出，不执行。

请用步号或实体标识指向证据。发射回执不等于命中；同排不确定攻击者；同一步多株消失不证明同 tick 或同次攻击。只返回 JSON，review 字段给出你的中文分析全文。

首份自主复盘原文
"""

GUIDE = """记录说明
所有坐标零基，行向下、列向右，水路2、3行。僵尸横坐标为原生身体矩形中心换算的连续列坐标，整数是格心，可越界，不是攻击范围。实体ID省略本局公共前缀，植物与僵尸分属两个命名空间。数据仅为动作前后边界。
previews 按观察步号给出选卡公开预告。plant_keys 为 ID→[类型,行,左列,类型层,宽]，卡名冒号后是模仿对象。只在种植回执出现时层、宽未知。
index 按步骤列出 [植物ID,变化,前HP,后HP]。hp=仍见实体血量下降，absent=不再见，disabled=停工或失去占位，unseen=本步确认种植但步末未见。upgrade=原生升级替换，shovel=主动铲除，temporary=一次性类型退出或停止工作（不证明触发或命中），residue=压扁残体消失，copy=同格出现相符复制体，copy_unknown=模仿者消失且未看到复制体。null 是无观测。索引不判定攻击者。
actions 按步骤列出 [起始tick,实际经过ticks,动作]。plant 后为 ID、卡、行、列、实扣；collect_sun 后为来源、面值；shovel 后为 ID、层；cob_fired 后为炮ID、原生发射回执tick、目标行列。select_seeds 后为实际卡组顺序。
windows 以首份复盘点名的损失步为锚点，各取前8步后3步，重叠合并。anchors 为步号→该步离场或停工的常驻植物ID。confirmed_plans 按确认后步号给出窗口起点计划及后续更新，直到下次变化。frames 连续记录第 after 步结束时的状态，也是下一步开始前状态。wave 是段内已生成波数。sun=[余额,已点击在途,未收]，前两项可支付。cards 按 slots 顺序列出[现价,剩余冷却ticks,活动标记,可种格数]。guns 每帧列出所有炮的[ID,原生状态,状态计数,射击计数]，计数为0不一定就绪。plants 每窗首帧全量、后续按 ID 只列变化，未列沿用，值为[HP,状态,实际占层,工作标记,蹦极状态]，null 值表示实体已不在观察中。工作不等于就绪。field 为可见场地变化。
lanes 和 types 是全场敌方本体血量大于零的分行与分类计数。nearby 列出距任一锚点占格相差至多1行、横向至多2列的全部可见僵尸（含退出状态，也按目标列判断）。离开这个范围不等于死亡。字段为[ID,类型,行,中心列,状态,本体HP,头盔HP,盾HP,飞行HP,空间,水态,朝向,额外标记,若有则附目标列、高度、已抓住的植物ID]。
"""


if __name__ == "__main__":
    main()
