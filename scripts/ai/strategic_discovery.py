"""Task 044B. Freeze one input, then explicitly submit the identical bytes once."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

from retrospective import SCHEMA, check, cli, compact, save, submit

ROOT = Path(__file__).resolve().parents[2] / "logs"
OUT = ROOT / "task044b"
BOUNDARY = "c6c131ce62e0a48d4a24e199d1153802ce723729bcd6c4125b2f6f6ed605aba2"
PROMPTS = {
    "A": """你刚刚完成了泳池无尽模式的一段真实游戏。目标是尽可能长期存活。游戏在研究者指定的位置暂停，并非由于失败结束。
请根据提供的游戏记录，独立评价自己的表现。分析你做得好的地方、值得质疑的决策、可能被忽视的机会，以及当前发展方式对后续游戏的影响。
请引用记录依据，区分实际发生的事实、合理推测和无法确认的结论。如果重新开始一局，你会保留哪些做法？你会改变哪些做法？为什么？
请按照你认为的重要程度自行组织复盘内容。""",
    "B": """你将独立挑战泳池无尽生存模式。你的最终目标是尽可能长期地存活，游戏没有预先指定的结束旗数。
在实际行动之前，请自主设计一套长期发展战略。请考虑整个游戏过程中需要解决的主要问题，不同选择对未来发展能力的影响，以及如何应对不断变化的游戏条件。
你可以自主决定是否需要划分不同的发展阶段、如何组织它们、每个阶段追求什么目标，以及如何判断应该维持或改变当前战略。
请考虑不同的发展路线及其利弊，并选择你认为最适合长期生存的方案。说明你的关键判断依据、需要观察的游戏状态、可能失效的条件，以及应当如何调整。
允许提出多种具有实质差异的候选路线，不要求使用任何指定植物或阵型。""",
    "C": """你现在拥有一段真实游戏记录、一次独立的赛后复盘，以及一份在未看到该局结果时制定的长期战略。
请独立判断这些材料中的结论是否合理。识别实际行动与长期战略之间的一致性和冲突，检查已有方案中的假设是否受到游戏证据支持。
你可以接受、修改或拒绝其中的任何建议。请为下一次全新开局制定一份可执行的长期发展计划，并说明当前局面发生哪些变化时，你会重新评估和修改该计划。
最后，将你认为最重要的战略原则浓缩为一份适合后续游戏决策使用的简短备忘录。""",
}
COMMON = "仅依据所附材料，用中文自主组织内容。将全文放入返回 JSON 的 review 字符串。"


def rules():
    from knowledge.integration import Knowledge
    from pvz_ai.llm_prompt import ENDLESS_RULES, FIRE, FULL_SELECTION, INSTRUCTIONS, PLANT_RULES, PREVIEW
    kb = Knowledge().entries
    catalog = {}
    for name, ability in PLANT_RULES.items():
        entry = kb["plant." + name]
        check(entry["status"] == "verified", name)
        v = entry["values"]
        catalog[name] = [v["base_sun"], v["refresh_ticks"], v["nocturnal"], v["prerequisite"], ability]
    check(len(catalog) == 49, "Unexpected catalog")
    facts = {}
    for key, entry in kb.items():
        if "effect" not in entry or key in ("economy.break_even", "movement.imp_window"):
            continue
        if entry["status"] == "verified":
            facts[key] = [entry["when"], entry["effect"], entry["limit"]]
        elif entry["status"] == "partial":
            facts[key] = [entry["when"], entry["facet"]["confirmed"], "仅限此已核实部分"]
    return dict(basics=[INSTRUCTIONS.split("Columns (x,y")[0], ENDLESS_RULES, PREVIEW, FULL_SELECTION, FIRE],
                controls="白天6行9列，初始50阳光，每行一辆一次性车，跨段不补车。每段自选10个不同卡包。"
                         "决策间暂停，每次从合法表执行一个动作后推进最多所选步数，100步/秒，"
                         "通常选100..1000步，铲指定实体可选1..1000。可更新计划。未列细节未知。",
                columns="基价,refresh_ticks,夜行,前置,能力。模仿者价格和刷新按目标。", catalog=catalog,
                facts=facts, spawn_rows_scope=kb["spawn.rows"]["objects"],
                payment=kb["economy.payment"]["values"], production=kb["economy.production"]["values"])


def cell(item):
    return item["row"] * 9 + item["col"]


def record():
    from read_trajectory import read_episodes
    with (ROOT / "task044/game.jsonl").open() as stream:
        lines = []
        for line in stream:
            lines.append(line)
            if json.loads(line)["kind"] == "checkpoint_saved":
                break
    check(next(read_episodes(lines, through=BOUNDARY))["id"] == BOUNDARY, "Wrong prefix")
    data = dict(legend="""坐标零基，水行2、3，格号=9×行+列。100 tick/秒，决策时暂停。卡槽按deck从0编号。
steps每行=[步骤,起始tick,实际推进tick,已生成波,已完成旗,余额,在途,可拾取面值列表,卡冷却剩余(按槽),合法种植[槽,sites下标]列表,动作,结束余额,结束在途]。在途可付。动作plant附槽、格号、支出，collect附面值，shovel附植物编号。
prices按步记录行动前卡价变化。declarations为当步模型声明，省略FOLLOW。plans为提交的计划。
changes按步记录行动后[新增或更新的植物,离场编号]，离场含升级、变身、消耗等，原因不能仅凭消失判断。植物=[编号,种类,格号,层,hp,状态,工作,模仿目标]。
snapshots在波数变化及末步记录行动后[波,旗,植物全表]。enemies逐步记录行动前敌人[编号,种类,行,身体中心列,本体hp,头盔hp,盾hp,状态,啃食]。mowers记录可用车所在行及变动，0键为初始。""",
                steps=[], prices={}, sites=[], plans={}, declarations={}, changes={}, snapshots={},
                enemies=[], mowers={})
    ids = {}

    def uid(key):
        return ids.setdefault(key, len(ids) + 1)

    board = {}
    prices = cars = wave = None
    for line in lines[1:-1]:
        r = json.loads(line)
        i = r["index"]
        if r["kind"] == "model_call":
            if r["plan_proposed"]:
                data["plans"][i] = r["plan_proposed"]
            journal = json.loads(r["output"])["journal"]
            if journal != "FOLLOW":
                data["declarations"][i] = journal
        elif r["kind"] == "decision":
            o, a, legal = r["before"], r["action"], r["legal_actions"]
            check((i == 1 and a["type"] == "select_seeds") or a in legal, "Action outside legal set")
        else:
            check(r["kind"] == "transition" and i == len(data["steps"]) + 1, "Unexpected step")
            n = r["observation"]
            if i == 1:
                data.update(preview=o["seed_selection"]["enemy_preview"], deck=a["seeds"])
                cars = data["mowers"][0] = [m["row"] for m in o["mowers"] if m["state"] == "available"]
            packets = o["seed_packets"]
            costs = [p["cost_sun"] for p in packets]
            if costs != prices:
                prices = data["prices"][i] = costs
            offers = {}
            for action in legal:
                if action["type"] == "plant":
                    offers.setdefault(action["slot"], []).append(cell(action))
            sites = data["sites"]
            for slot, cells in offers.items():
                if cells not in sites:
                    sites.append(cells)
                offers[slot] = sites.index(cells)
            tokens = {s["id"]: s["value_sun"] for s in o["collectible_sun"]}
            move = [a["type"]]
            if a["type"] == "plant":
                move += [a["slot"], cell(a), next(e["cost_sun"] for e in r["events"] if e["type"] == "planted")]
            elif a["type"] == "collect_sun":
                move.append(tokens[a["id"]])
            elif a["type"] == "shovel":
                move.append(uid(a["target_id"]))
            data["steps"].append([i, o["tick"], r["executed_ticks"], o["wave"]["spawned"],
                                  o["wave"]["flags_completed"], o["sun"]["balance"], o["sun"]["pending"],
                                  list(tokens.values()), [p["cooldown_ticks"] for p in packets],
                                  list(offers.items()), move, n["sun"]["balance"], n["sun"]["pending"]])
            data["enemies"].append([[uid(z["id"]), z["type"], z["row"], z["body_col"], z["health"]["body"],
                                     z["health"]["helmet"], z["health"]["shield"], z["state"], int(z["eating"])]
                                    for z in o["zombies"]])
            new = {uid(p["id"]): [uid(p["id"]), p["type"], cell(p), p["occupied_layer"], p["hp"],
                                  p["state"], int(p["working"]), p["imitates"]] for p in n["plants"]}
            if new != board:
                data["changes"][i] = [[v for k, v in new.items() if board.get(k) != v], sorted(board.keys()-new.keys())]
                board = new
            current = [m["row"] for m in n["mowers"] if m["state"] == "available"]
            if current != cars:
                cars = data["mowers"][i] = current
            if n["wave"]["spawned"] != wave or n["phase"] == "seed_selection":
                wave = n["wave"]["spawned"]
                data["snapshots"][i] = [wave, n["wave"]["flags_completed"], list(board.values())]
    check(i == 321 and n["phase"] == "seed_selection" and n["wave"]["flags_completed"] == 2, "Wrong end")
    return data


def digest(raw):
    return sha256(raw).hexdigest()


def accepted(label):
    return archived(OUT / label)


def archived(folder):
    result = json.loads((folder / "result.json").read_bytes())
    payload = (folder / "input.txt").read_bytes()
    answer = (folder / "first_review.txt").read_bytes()
    raw = (folder / "first_response.json").read_bytes()
    check(result["success"] and result["input_sha256"] == digest(payload)
          and result["text_sha256"] == digest(answer) and result["response_sha256"] == digest(raw)
          and json.loads(raw)["review"] == answer.decode(), "Invalid dependency")
    return json.loads(payload.splitlines()[-1]), answer.decode(), result["session_hash"]


def materials(label):
    if label == "A":
        return {"record": record()}
    if label == "B":
        return {"rules": rules()}
    a, review, sa = accepted("A")
    b, strategy, sb = accepted("B")
    check(sa != sb and set(a) == {"record"} and set(b) == {"rules"}, "Invalid sources")
    return dict(**a, **b, review=review, strategy=strategy)


def run_study(out, prompts, build):
    parser = argparse.ArgumentParser()
    parser.add_argument("label", choices=prompts)
    parser.add_argument("--send", action="store_true", help="submit an already frozen input once")
    args = parser.parse_args()
    folder = out / args.label
    payload = ("\n".join([prompts[args.label], COMMON, compact(build(args.label))])).encode()
    schema = compact(SCHEMA).encode()
    meta = dict(task="review", model=cli.MODEL, reasoning_effort=cli.EFFORT, timeout_seconds=300,
                max_requests=1, application_retries=0, input_sha256=digest(payload), schema_sha256=digest(schema))
    if not args.send:
        folder.mkdir(parents=True)
        save(folder / "input.txt", payload)
        save(folder / "schema.json", schema)
        save(folder / "request.json", meta)
        print(args.label, len(payload), digest(payload))
        return
    check((folder / "input.txt").read_bytes() == payload and (folder / "schema.json").read_bytes() == schema
          and json.loads((folder / "request.json").read_bytes()) == meta, "Frozen request mismatch")
    submit(folder, meta, payload, schema)


def main():
    run_study(OUT, PROMPTS, materials)


if __name__ == "__main__":
    main()
