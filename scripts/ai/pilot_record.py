"""Public-only projection for the independent post-game review. No evaluation budgets or observer."""
from collections import Counter
import json

from read_trajectory import check, read_episodes
from spatial_history import History, occupied, positions


def funds(state):
    return state["sun"]["balance"] + state["sun"]["pending"]


def layout(state):
    return sorted([p["row"], p["col"], p["type"], p["hp"], p["width"], p["working"]]
                  for p in occupied(state).values())


def pressure(state):
    active = [z for z in state["zombies"] if z["side"] == "hostile" and z["health"]["body"] > 0]
    return [min((round(z["body_col"], 2) for z in active if z["row"] == row), default=None)
            for row in range(6)]


def steps(path):
    with path.open() as stream:
        for line in stream:
            if not line.endswith("\n"):
                break
            row = json.loads(line)
            if row["kind"] == "model_call":
                call = row
            elif row["kind"] == "decision":
                decision = row
            elif row["kind"] == "transition":
                check(call["index"] == decision["index"] == row["index"], "Unpaired decision")
                yield call, decision, row


def payment(o, action, transition):
    picked = cost = 0
    if action["type"] == "collect_sun":
        picked = next(t["value_sun"] for t in o["collectible_sun"] if t["id"] == action["id"])
    elif action["type"] == "plant":
        cost = next(e["cost_sun"] for e in transition["events"] if e["type"] == "planted")
    return picked, cost


def project(path, *, history=None):
    data = dict(legend="""泳池无尽。行列从0起，100 tick/秒，金额为余额加在途。各段从选卡到下次选卡前或记录终点。
waves按行动前已生成波数分组，每项为[波,首步,末步,起始tick,结束tick,拾取额,支出,末额,六行最靠左敌人身体中心列,等待次数,收取次数,逐槽在等待或收取前有合法种植位置的次数]。只计公开决策端点有本体血的敌人，null为未见。不能推断逐帧命中或等待期间始终可种。
actions列出全部建设、铲除和炮操作。每项为[步,tick,行动前金额,动作,植物,行,列,成本,行动后金额,行动前六行最靠左敌人]，开炮附事件。changes为已确认计划版本及结构化声明，省略单独的FOLLOW字符串。departures为公开确认的非一次性实体消失或压扁，排除升级消耗、变身和主动铲除，不推断攻击者。board每项为[行,列,植物,hp,宽,工作中]。""", stages=[])
    history = history or History()
    stage = None
    for m, decision, tr in steps(path):
        i = tr["index"]
        o, n = decision["before"], tr["observation"]
        a = decision["action"]
        move = a["type"]
        if move == "select_seeds":
            stage = dict(start=i, preview=o["seed_selection"]["enemy_preview"], deck=a["seeds"],
                         initialSun=funds(o), changes=[], waves=[], actions=[], departures=[], cars=[])
            data["stages"].append(stage)
        waves = stage["waves"]
        wave = o["wave"]["spawned"]
        if not waves or waves[-1][0] != wave:
            waves.append([wave, i, i, o["tick"], n["tick"], 0, 0, funds(n), [None]*6, 0, 0, [0]*10])
        w = waves[-1]
        w[2], w[4], w[7] = i, n["tick"], funds(n)
        picked, cost = payment(o, a, tr)
        w[5] += picked
        w[6] += cost
        nearest = pressure(o)
        for row, col in enumerate(nearest):
            if col is not None and (w[8][row] is None or col < w[8][row]):
                w[8][row] = col
        if move in ("collect_sun", "wait"):
            w[9 if move == "wait" else 10] += 1
            for slot in {x["slot"] for x in decision["legal_actions"] if x["type"] == "plant"}:
                w[11][slot] += 1
        elif move != "select_seeds":
            if move == "plant":
                p = o["seed_packets"][a["slot"]]
                name = p["seed"] + (":" + p["imitates"] if p["imitates"] else "")
                target = a
            else:
                p = occupied(o)[a["target_id"]]
                name = p["type"]
                target = p if move == "shovel" else a
            event = [i, o["tick"], funds(o), move, name, target["row"], target["col"], cost, funds(n), nearest]
            if move == "fire_cob":
                event.append(tr["events"])
            stage["actions"].append(event)
        j = json.loads(m["output"])["journal"]
        committed = tr["plan_resolution"]["committed"]
        if committed or j != "FOLLOW":
            change = dict(step=i, tick=o["tick"], sun=funds(o), nearest=nearest, action=move, journal=j)
            if committed:
                change.update(confirmed=m["plan_proposed"], effective_tick=n["tick"])
            stage["changes"].append(change)
        length = len(history.departures)
        history.confirm(o, tr)
        for p in history.departures[length:]:
            stage["departures"].append([i, p["type"], p["cells"]])
        cars = [m["row"] for m in n["mowers"] if m["state"] == "available"]
        if not stage["cars"] or stage["cars"][-1][1] != cars:
            stage["cars"].append([i, cars])
        stage.update(end=i, phase=n["phase"], flags=n["wave"]["flags_completed"], board=layout(n))
    return data


def public_record(path):
    with path.open() as stream:
        result, = read_episodes(stream)
    data = project(path)
    data["outcome"] = result["outcome"]
    return data


def stage_stats(path, limit=2, *, history=None):
    """Account for confirmed payments once. No inferred roles, kill credit or refunds."""
    stage = None
    history = history or History()
    groups = []
    for _, d, tr in steps(path):
        a, o, n = d["action"], d["before"], tr["observation"]
        if a["type"] == "select_seeds":
            if len(groups) >= limit:
                break
            stage = dict(first=tr["index"], start=o["tick"], sun=funds(o), received=0, spent=Counter(),
                         peak=0, peakEquivalent=0, removals=[], losses=[], occupied=set(), clicked=set(),
                         seen={}, actions=Counter(), nearest=[None]*6, damage=Counter(), firstBuilt={})
            groups.append(stage)
        op = a["type"]
        stage["actions"][op] += 1
        picked, paid = payment(o, a, tr)
        stage["received"] += picked
        stage["seen"].update({s["id"]: s["value_sun"] for s in o["collectible_sun"]})
        if op == "collect_sun":
            stage["clicked"].add(a["id"])
        if op == "plant":
            packet = o["seed_packets"][a["slot"]]
            name = packet["imitates"] or packet["seed"]
            stage["spent"][name] += paid
            stage["firstBuilt"].setdefault(name, [tr["index"], o["tick"]])
        if op == "shovel":
            p = occupied(o)[a["target_id"]]
            stage["removals"].append([tr["index"], p["type"], p["row"], p["col"]])
        before = len(history.departures)
        history.confirm(o, tr)
        for p in history.departures[before:]:
            stage["losses"].append([tr["index"], p["type"], p["cells"]])
        for row, col in enumerate(pressure(o)):
            best = stage["nearest"][row]
            if col is not None and (best is None or col < best):
                stage["nearest"][row] = col
        plants = occupied(n)
        for uid, p in occupied(o).items():
            if uid in plants and p["hp"] > plants[uid]["hp"]:
                stage["damage"][p["row"]] += p["hp"] - plants[uid]["hp"]
        counts = Counter(p["type"] for p in plants.values())
        cells = {cell for p in plants.values() for cell in positions(p)}
        stage["occupied"].update(cells)
        slots = counts["sunflower"] + counts["twin_sunflower"]
        stage["peak"] = max(stage["peak"], slots)
        stage["peakEquivalent"] = max(stage["peakEquivalent"], slots + counts["twin_sunflower"])
        stage.update(last=tr["index"], flags=n["wave"]["flags_completed"], tick=n["tick"], end=funds(n),
                     cars=[x["row"] for x in n["mowers"] if x["state"] == "available"],
                     plants=counts, cells=len(cells), phase=n["phase"])
    for g in groups:
        check(g["sun"] + g["received"] - sum(g["spent"].values()) == g["end"], "Cash mismatch")
        seen, clicked = g.pop("seen"), g.pop("clicked")
        g["observedUnclicked"] = sum(seen[key] for key in seen.keys() - clicked)
        g["neverOccupied"] = sorted(set(divmod(x, 9) for x in range(54)) - g.pop("occupied"))
        g["incomePerSecond"] = round(g["received"] * 100 / (g["tick"] - g["start"]), 2)
    return groups
