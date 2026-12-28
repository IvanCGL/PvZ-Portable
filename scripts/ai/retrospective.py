#!/usr/bin/env python3
"""Review confirmed steps or distill one archived review. Only --send makes a request."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import time

from pvz_ai import codex_cli as cli
from read_trajectory import check, equal, full, label, read_episodes
from review_losses import action_record, compact, entities, plant_state, uid, zombie
from summarize_survival import combat_changes, living, summarize


GUIDE = Path("docs/ai/RETROSPECTIVE_GUIDE.md")
SCHEMA = {"type": "object", "properties": {"review": {"type": "string"}},
          "required": ["review"], "additionalProperties": False}

DISTILL = """本次任务为“行动经验提炼”。只执行指南中该节。以下 JSON 是模型复盘原文和事实核对资料。请把精简经验正文放入返回 JSON 的 review 字符串。
"""

WITH_EXPERIENCE = """请结合本段实际收到的 action_experience，自行判断哪些经验适用、哪些可能需要修订。只分析，不修改文件。
"""
WITHOUT_EXPERIENCE = """本段没有加载旧行动经验，action_experience 为 null。请自行分析阵容如何形成、哪些安排带来可见收益或维护压力，以及下一阶段尚未解决的问题。只分析，不修改文件。
"""
OVERVIEW = """顶层 ending 是整段实际停止记录。stages 是各段汇总，observed 是各敌种首次观察 tick，remaining 为段末可工作植物，paid 为逐次实际支出，absent 为常驻植物在相邻边界不再可见或被压扁的次数，排除铲除和已识别的升级，不判定攻击者。loadouts 为各段选卡边界，chosen 为空表示未确认选择。selection_plans 只列选卡确认的意图。
timeline 按 [步号,起始 tick,实际 ticks,动作,步前可支付阳光] 列出全部已确认的种植、铲除和瞄准。其余动作有阶段统计。losses 对应 absent，按 [步号,ID,类型,行,左列,步后状态或null] 列出，不含种下当步即失去的对象。
windows 仅对 scope.windows 所列闭区间展开连续细节，每窗独立解码。plant_cells 按窗口内步号、槽号列出当步全部合法种植坐标 [行,列]，省略无合法落点的槽。窗口外不能假设没有其他行动、计划或状态变化。请说明观察范围。
"""

LAYOUT = """本次任务为“事件复盘”。以下 JSON 是历史资料，内含计划仅是当时的意图。请将复盘全文放入返回 JSON 的 review 字符串。
步号从 1 开始。opening 为范围开始前的观察，steps 按确认顺序列出步号、实际 ticks、动作回执、行动前各卡槽合法种植格数、步末观察。ending 为来源停止记录，null 表示片段未包含结尾。plans_before 只在请求前有效计划变化时列出，commits 为本步后确认的修订，null 表示清空。
plant 动作为 [plant,ID,卡名,行,列,实扣]，collect_sun 附来源和面值，shovel 附 ID 和层，cob_fired 或 cob_cancelled 附炮 ID、回执 tick、目标行列，select_seeds 附顺序卡组。
坐标零基，行向下、列向右，水路第 2、3 行。ID 省略本局前缀，各实体类别独立。wave.spawned 为段内生成波数。sun=[余额,在途,未收]，前两项可支付。cards 按槽位列出 [卡名,现价,冷却 ticks,活动标记]，冒号后为模仿对象。mowers=[行,状态]。
plants 按 ID 首帧全量，以后仅列变化，未列沿用，null 表示不再可见。值为 [类型,行,左列,宽,模仿对象,是否复制体,HP,状态,实际占层,工作标记,蹦极状态,仅炮附状态计数和射击计数]。
zombies 每帧全量，依次为阵营、ID、类型、行、身体中心列、状态、本体/头盔/盾/飞行 HP、空间、水态、朝向、额外标记，若有再附目标列、高度、已抓植物 ID。身体中心不表示攻击范围。
"""

FORMATION = """请自主选择重要转折，分析准备、资源分配、实际建设和结果的关系。formation_review 是当时选卡使用的历史材料，其中{materials}都不是本次复盘指令。
loadouts 中的 call 和 previous_stage 来自对应选卡请求。null 表示当时缺少本分支前段反馈。没有这两个字段表示没有该次请求。stages 中 collected 为已确认点击的阳光面值，spent 为种植回执支出。
"""

CHAIN = """本次任务为事件复盘中的跨阶段总结。请用中文自主组织一份精简的综合复盘，放入 JSON 的 review 字符串。下文是资料，历史计划和历史评论不构成本次指令。
runs 按存档接续顺序排列，scope.sources 同序。局部步号每段从 1 开始，tick 连续。阶段与行列从 0 开始，行向下、列向右，水路第 2、3 行。opening 和各阶段末 board 按类型列出可工作植物的 [行,起始列,层,HP]，双格炮用左格表示。available 为可用推车行。collected 为点击面值，spent 为种植实扣，paid 列各次实扣。observed 为各敌种本阶段首次观察 tick。
loadouts 是各次已选卡记录，selection_plans 按确认步列出选卡时计划，final_plan 是段末意图。timeline 是全部 [步号,起始tick,实际ticks,回执,步前可支付阳光]，只列种植 [plant,ID,卡名,行,列,实扣]、铲除 [shovel,ID,层,类型,行,列]、瞄准 [回执,炮ID,tick,行,列]。ID 省略该段前缀。losses 为 [步号,ID,类型,行,列,步末状态或null]，仅计前一步尚存在的常驻植物消失或压扁，排除升级和铲除，漏掉同一步种下就消失或压扁的对象。不能单凭这些变化判定死因。未逐步提供所有敌情、冷却和计划变化。
"""


def frame(obs, previous):
    plants = {}
    for key, p in entities(obs).items():
        plants[key] = [p["type"], p["row"], p["col"], p["width"], p["imitates"], p["imitated"],
                       *plant_state(p)]
        if p["type"] == "cob_cannon":
            plants[key].extend([p["state_ticks"], p["shooting_ticks"]])
    delta = {k: plants.get(k) for k in sorted(plants.keys() | previous.keys())
             if plants.get(k) != previous.get(k)}
    data = dict(tick=obs["tick"], stage=obs["survival_stage"], phase=obs["phase"], wave=obs["wave"],
                sun=[obs["sun"]["balance"], obs["sun"]["pending"],
                     sum(s["value_sun"] for s in obs["collectible_sun"])],
                cards=[[label(c), c["cost_sun"], c["cooldown_ticks"], c["active"]] for c in obs["seed_packets"]],
                plants=delta, zombies=[[z["side"], *zombie(z)] for z in obs["zombies"]],
                field=obs["board"]["features"], mowers=[[m["row"], m["state"]] for m in obs["mowers"]])
    if obs["phase"] == "seed_selection":
        data.update(enemy_preview=obs["seed_selection"]["enemy_preview"], previous=obs["seed_selection"]["previous"])
    return data, plants


def records(path, first, last, *, verified=None):
    """One verified full49 episode. Supply neither later outcomes nor unconfirmed actions."""
    with path.open(encoding="utf8") as stream:
        if verified is None:
            result, = read_episodes(stream)
        else:
            result = verified
        check(1 <= first <= last <= result["steps"], "Expected an inclusive range of confirmed steps")
        stream.seek(0)
        start = json.loads(next(stream))
        check(full(start["initial"]), "Expected a full49 trajectory")
        scope = dict(run_id=start["run_id"], episode_id=start["episode_id"], agent=start["agent"],
                     mode=start["initial"]["mode"], source_checkpoint=(start.get("resumed_from") or {}).get("id"),
                     first_step=first, last_step=last)
        data = dict(scope=scope, plans_before={}, commits={}, steps=[], ending=None)
        previous_plan = object()
        for row in map(json.loads, stream):
            i = row.get("index")
            if i is None or not first <= i <= last:
                continue
            if row["kind"] == "model_call":
                if i == first:
                    data["opening_seen_preview"] = row.get("seen_preview")
                plan = row.get("plan_before")
                if plan != previous_plan:
                    data["plans_before"][i] = previous_plan = plan
                proposal = row.get("plan_proposed")
            elif row["kind"] == "decision":
                before, action = row["before"], row["action"]
                if i == first:
                    data["opening"], plants = frame(before, {})
                counts = Counter(a["slot"] for a in row["legal_actions"] if a["type"] == "plant")
                legal = [counts[c["slot"]] for c in before["seed_packets"]]
            elif row["kind"] == "transition":
                resolution = row.get("plan_resolution", {})
                if resolution.get("committed"):
                    data["commits"][i] = None if resolution["operation"] == "clear" else proposal
                after, plants = frame(row["observation"], plants)
                receipt = action_record(action, before, row["events"])
                data["steps"].append([i, row["executed_ticks"], receipt, legal, after])
                if i == last:
                    if last == result["steps"]:
                        data["ending"] = dict(outcome=result["outcome"], reason=result["reason"],
                                              terminal=row["observation"]["terminal"])
                    break
    check(len(data["steps"]) == last - first + 1, "Incomplete step range")
    return data


def lineup(obs):
    board = {}
    for plant in living(obs):
        board.setdefault(plant["type"], []).append(
            [plant["row"], plant["col"], plant["occupied_layer"], plant["hp"]])
    return dict(board=board, available=[m["row"] for m in obs["mowers"] if m["state"] == "available"])


def overview(path, windows, *, chain_report=None):
    """Aggregate the entire branch and expand only the requested action intervals."""
    in_chain = chain_report is not None
    report = chain_report if in_chain else summarize(path, details=True)
    result = report["result"]
    experience = report["config"].get("action_experience")
    check("memory" in report, "Expected recorded stage plans")
    scope = dict(run_id=result["run_id"], episode_id=result["episode_id"], mode=report["mode"],
                 source_checkpoint=(report.get("resumed_from") or {}).get("id"),
                 start_flags=report.get("start_flags", 0), confirmed_steps=result["steps"], windows=windows,
                 experience_version=experience["version"] if experience else None, trajectory_sha256=report["sha256"])
    ending = dict(outcome=result["outcome"], reason=result["reason"], flags=report["flags"],
                  terminal=report["last_snapshot"]["terminal"], calls=result["model_calls"])
    stages = [{k: s[k] for k in ("stage", "start_tick", "end_tick", "start_sun", "end_sun", "wave",
              "steps", "ticks", "actions", "observed", "paid", "absent", "remaining", "mowers", "mower_changes") if k in s}
              for s in report["stages"]]
    loads = [{k: s[k] for k in ("stage", "tick", "plants", "enemy_preview", "previous", "chosen")}
             for s in report["loadouts"]]
    memory = report["memory"]
    plans = {c["step"]: c["plan"] for c in memory["changes"] if c["action"]["type"] == "select_seeds"}
    formation = report["config"].get("formation_review")
    segment = 0
    if formation or in_chain:
        for stage in stages:
            stage.update(collected=0, spent=sum(map(sum, stage.get("paid", {}).values())))
    timeline, losses, plant_cells = [], [], {}
    snapshot = {}
    with path.open(encoding="utf8") as stream:
        for row in map(json.loads, stream):
            if row["kind"] == "episode_start" and in_chain:
                check(full(row["initial"]), "Expected full49")
                snapshot["opening"] = lineup(row["initial"])
            elif row["kind"] == "episode_start" and not result["steps"]:
                # No confirmed action window exists. Keep the one public observation.
                snapshot["opening"] = frame(row["initial"], {})[0]
            elif not in_chain and row["kind"] == "model_call" and "formation_input_version" in row["input"]:
                loads[segment].update(call=row["call"], previous_stage=json.loads(row["input"]["prompt"])["previous_stage"])
            elif row["kind"] == "decision":
                before, action = row["before"], row["action"]
                if any(a <= row["index"] <= b for a, b in windows):
                    cells = plant_cells[row["index"]] = {}
                    for option in row["legal_actions"]:
                        if option["type"] == "plant":
                            cells.setdefault(option["slot"], []).append([option["row"], option["col"]])
            elif row["kind"] == "transition":
                if in_chain and (row["stop_reason"] == "seed_selection" or row["index"] == result["steps"]):
                    stages[segment].update(lineup(row["observation"]))
                if formation or in_chain:
                    if action["type"] == "collect_sun":
                        stages[segment]["collected"] += action_record(action, before, row["events"])[-1]
                    if row["stop_reason"] == "seed_selection":
                        segment += 1
                if action["type"] in ("plant", "shovel", "fire_cob"):
                    receipt = action_record(action, before, row["events"])
                    if in_chain and action["type"] == "shovel":
                        target = entities(before)[receipt[1]]
                        receipt.extend([target["type"], target["row"], target["col"]])
                    timeline.append([row["index"], before["tick"], row["executed_ticks"], receipt,
                                     before["sun"]["balance"] + before["sun"]["pending"]])
                lost, _, _ = combat_changes(before, row["observation"], action)
                if lost:
                    after = entities(row["observation"])
                    for p in lost:
                        key = uid(p["id"])
                        losses.append([row["index"], key, p["type"], p["row"], p["col"],
                                       after.get(key, {}).get("state")])
    return dict(scope=scope, ending=ending, action_experience=experience["text"] if experience else None,
                stages=stages, loadouts=loads, **snapshot,
                **(dict(formation_review=formation) if formation else {}),
                initial_plan=memory.get("initial_plan"), selection_plans=plans, final_plan=memory["final_plan"],
                timeline=timeline, losses=losses, plant_cells=plant_cells,
                windows=[records(path, a, b, verified=result) for a, b in windows])


def chain(paths, facts=None):
    """Only join direct checkpoint continuations at the preceding run's final observation."""
    runs, sources = [], []
    previous = None
    for path in paths:
        report = summarize(path, details=True)
        check(report["result"]["steps"] and not report["engineering"], "Expected a confirmed natural run")
        if previous is not None:
            last = previous["last_snapshot"]
            check(last["phase"] == "seed_selection" and previous.get("checkpoints")
                  and equal(previous["checkpoints"][-1], report.get("resumed_from"))
                  and last["tick"] == report.get("initial_tick"), "Not a direct continuation of the final checkpoint")
        data = overview(path, [], chain_report=report)
        sources.append(dict(source=path.parent.name, **data.pop("scope")))
        # A final chooser with no confirmed selection belongs to the next run.
        data["stages"] = [s for s in data["stages"] if s["steps"]]
        data["loadouts"] = [s for s in data["loadouts"] if s["chosen"]]
        for key in ("plant_cells", "windows", "formation_review"):
            data.pop(key, None)
        runs.append(data)
        previous = report
    return dict(scope=dict(sources=sources), runs=runs,
                fact_checks=facts.read_text(encoding="utf8") if facts else None)


def save(path, content):
    with path.open("xb") as stream:
        stream.write(content if isinstance(content, bytes) else compact(content).encode())


def distillation(source, version, facts=None, prior_experience=None):
    """Use the archived model text, never a developer's summary of it."""
    check(version.strip(), "Expected an experience version")
    original = source / "first_review.txt"
    text = original.read_bytes()
    response = (source / "first_response.json").read_bytes()
    result = cli.strict_json((source / "result.json").read_text(encoding="utf8"))
    digest = sha256(text).hexdigest()
    check(result["success"] and digest == result["text_sha256"]
          and sha256(response).hexdigest() == result["response_sha256"]
          and cli.strict_json(response.decode())["review"] == text.decode(), "Review archive mismatch")
    scope = dict(version=version, source_review=original.resolve().relative_to(cli.PROJECT).as_posix(),
                 source_sha256=digest)
    data = dict(scope=scope, review=text.decode(), fact_checks=facts.read_text(encoding="utf8") if facts else None)
    if prior_experience is not None:
        prior = cli.load_experience(prior_experience)
        data["prior_text"] = prior["text"]
        # Keep lineage in the request archive, outside both the model payload and the game artifact.
        data["prior_source"] = dict(path=prior_experience.resolve().relative_to(cli.PROJECT).as_posix(),
                                    version=prior["version"], text_sha256=prior["text_sha256"],
                                    input_sha256=prior["input_sha256"])
    return data


def prepare(data, folder, timeout, send=False, mechanics=None):
    # One read binds the version, hash, archive and model payload to the very same bytes.
    guide = (cli.PROJECT / GUIDE).read_bytes()
    versions = re.findall(r"^方法版本 `(review-method-v[1-9][0-9]*)`\r?$", guide.decode(), re.MULTILINE)
    check(len(versions) == 1, "Expected one method version in the retrospective guide")
    distill = "review" in data
    if distill:
        check("## 行动经验提炼" in guide.decode().splitlines(), "Missing distillation method")
        materials = dict(review=data["review"], fact_checks=data["fact_checks"])
        body = DISTILL
        if "prior_text" in data:
            materials["prior_experience"] = data["prior_text"]
            body += "prior_experience 是上一版经验正文。请自主决定保留、修订、合并、删除或新增哪些认识，返回一份完整的短经验。无需刻意改动。\n"
        body += compact(materials)
    elif "runs" in data:
        body = CHAIN + compact(data)
    else:
        body = LAYOUT
        if "windows" in data:
            if "opening" in data:
                body += ("本段没有确认步骤或连续行动窗口。opening 是起点的公开观察，initial_plan 和 previous 是已有意图和上一组卡。"
                         "请区分继承状态与本段结果，自主分析可见风险与证据边界，不假设发生过建设或损失，不代替本段选卡。"
                         "action_experience 为 null 时表示未加载旧行动经验。阵型评估资料仅为历史输入。\n")
            else:
                body += WITH_EXPERIENCE if data["action_experience"] is not None else WITHOUT_EXPERIENCE
            body += OVERVIEW
        if "formation_review" in data and "opening" not in data:
            body += FORMATION.format(materials="指南、计划和旧经验" if data.get("action_experience") else "指南和计划")
        body += compact(data)
    payload = guide + b"\n\n" + body.encode()
    schema = compact(SCHEMA).encode()
    meta = dict(task="distill" if distill else "review", method_path=GUIDE.as_posix(),
                method_version=versions[0], method_sha256=sha256(guide).hexdigest(),
                method_bytes=len(guide), input_sha256=sha256(payload).hexdigest(), schema_sha256=sha256(schema).hexdigest(),
                scope=data["scope"], model=cli.MODEL, reasoning_effort=cli.EFFORT,
                timeout_seconds=timeout, max_requests=int(send), application_retries=0)
    if mechanics is not None:
        from knowledge.integration import assemble
        profile, contexts = mechanics
        receipt = assemble(profile, contexts, len(payload), review=True)
        payload += receipt["fragment"].encode()
        meta.update(mechanics=receipt, frozen_mechanics=profile, input_sha256=sha256(payload).hexdigest())
    if "prior_source" in data:
        meta["prior_experience"] = data["prior_source"]
    check(timeout > 0, "Expected a positive timeout")
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / "input.txt", payload)
    save(folder / "schema.json", schema)
    save(folder / "request.json", meta)
    return meta, payload, schema


class ReviewTrace(cli.CallTrace):
    """Preserve the first visible message even if the process subsequently fails."""

    def __init__(self, folder, timeout, deadline):
        super().__init__(timeout, deadline)
        self.folder = folder

    def event(self, line):
        event = super().event(line)
        if event and event["type"] == "item.completed" and event["item"]["type"] == "agent_message":
            text = event["item"].get("text")
            path = self.folder / "first_response.json"
            if not isinstance(text, str) or path.exists():
                raise cli.BackendError("cli_events")
            save(path, text.encode())
            if not self.session_hash or "turn_completed" in self.times:
                raise cli.BackendError("cli_events")
        return event


def submit(folder, meta, payload, schema):
    check(meta["max_requests"] == 1, "Offline preparation cannot be submitted")
    check(sha256(payload).hexdigest() == meta["input_sha256"] and
          sha256(schema).hexdigest() == meta["schema_sha256"], "Request changed after preparation")
    check(not any((folder / name).exists() for name in ("attempt.json", "result.json", "first_response.json")),
          "Retrospective already attempted")
    start = time.monotonic()
    timeout = meta["timeout_seconds"]
    deadline = start + timeout
    result = dict(attempts=0, success=False, usage=None, input_sha256=meta["input_sha256"])
    trace = None
    try:
        runtime = cli.check_runtime(timeout, deadline)
        result["cli_version"] = runtime.version
        with tempfile.TemporaryDirectory(prefix="review-") as temp:
            check(cli.PROJECT not in Path(temp).resolve().parents, "Expected isolated working directory")
            path = Path(temp) / "response.json"
            save(path, schema)
            argv = cli.command(runtime.executable, path)
            trace = ReviewTrace(folder, timeout, deadline)
            trace.remaining()
            save(folder / "attempt.json", result | {"attempts": 1})
            result["attempts"] = 1
            status, _, _ = cli.run(argv, temp, trace, payload)
            trace.remaining()
            if trace.failure:
                raise cli.BackendError(trace.failure["category"])
            if status or not trace.session_hash or not {"response", "turn_completed"} <= trace.times.keys():
                raise cli.BackendError("cli_response_not_confirmed")
            raw = (folder / "first_response.json").read_bytes()
            answer = cli.strict_json(raw.decode())
            check(isinstance(answer, dict) and set(answer) == {"review"} and
                  isinstance(answer["review"], str) and answer["review"].strip(), "Missing review text")
            text = answer["review"].encode()
            save(folder / "first_review.txt", text)
            if meta["task"] == "distill":
                experience = dict(**meta["scope"], method_version=meta["method_version"], model=meta["model"],
                                  reasoning_effort=meta["reasoning_effort"], input_sha256=meta["input_sha256"],
                                  text_sha256=sha256(text).hexdigest(), text=answer["review"])
                save(folder / "experience.json", (json.dumps(experience, ensure_ascii=False, indent=2) + "\n").encode())
            result.update(success=True, response_sha256=sha256(raw).hexdigest(), text_sha256=sha256(text).hexdigest())
    except Exception as exc:
        result["error"] = str(exc) if isinstance(exc, cli.BackendError) else type(exc).__name__
        raise
    finally:
        if trace is not None:
            result.update(usage=trace.usage, timing=trace.times, session_hash=trace.session_hash,
                          diagnostics=trace.details(result.get("error")))
        result["elapsed_s"] = round(time.monotonic() - start, 6)
        save(folder / "result.json", result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path, help="Single full49 episode JSONL or an archived review directory")
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--steps", nargs=2, type=int, metavar=("FIRST", "LAST"), help="Confirmed steps, inclusive")
    task.add_argument("--distill", metavar="VERSION", help="Distill a review into one versioned experience.json")
    task.add_argument("--overview", action="store_true", help="Summarize a stage-planned run with optional experience")
    task.add_argument("--chain", type=Path, nargs="+", help="Direct continuations of source in checkpoint order")
    parser.add_argument("--window", nargs=2, action="append", type=int, metavar=("FIRST", "LAST"),
                        help="Include this confirmed step range in --overview, repeat for other intervals")
    parser.add_argument("--facts", type=Path, help="Optional evidence and corrections for --chain or --distill")
    parser.add_argument("--prior-experience", type=Path, help="One previous project experience file for --distill")
    parser.add_argument("--out", type=Path, help="New directory under logs/ (default: logs/retrospectives/TIMESTAMP)")
    parser.add_argument("--timeout", type=int, default=120, help="Seconds including local preflight")
    parser.add_argument("--mechanics-version", choices=("legacy", "decision"), default="legacy")
    parser.add_argument("--mechanics", nargs="?", const=1600, type=int, metavar="BYTES")
    parser.add_argument("--send", action="store_true", help="Send one new request, no application retries")
    args = parser.parse_args(argv)
    folder = (args.out or cli.PROJECT / "logs/retrospectives" / str(time.time_ns())).resolve()
    check(cli.PROJECT / "logs" in folder.parents, "Output must be under logs/")
    check(not folder.exists(), "Use a new retrospective directory")
    check(args.overview or not args.window, "--window requires --overview")
    if args.distill is not None:
        data = distillation(args.source, args.distill, args.facts, args.prior_experience)
    else:
        check(args.facts is None or args.chain, "--facts requires --distill or --chain")
        check(args.prior_experience is None, "--prior-experience requires --distill")
        if args.chain:
            data = chain([args.source, *args.chain], args.facts)
        else:
            data = overview(args.source, args.window or []) if args.overview else records(args.source, *args.steps)
    mechanics = None
    if args.mechanics is not None:
        from knowledge.integration import freeze, review_contexts
        check(args.steps or args.overview, "--mechanics requires --steps or --overview")
        windows = [args.steps] if args.steps else args.window
        mechanics = freeze(args.mechanics, args.mechanics_version), review_contexts(args.source, windows, args.mechanics_version)
    request = prepare(data, folder, args.timeout, args.send, mechanics)
    print(folder, request[0]["method_version"], len(request[1]), "bytes", flush=True)
    if args.send:
        submit(folder, *request)


if __name__ == "__main__":
    main()
