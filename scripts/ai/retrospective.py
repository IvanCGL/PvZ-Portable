#!/usr/bin/env python3
"""Prepare a retrospective from confirmed steps. Only --send starts one isolated request."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import time

from pvz_ai import codex_cli as cli
from read_trajectory import check, full, label, read_episodes
from review_losses import action_record, compact, entities, plant_state, zombie


GUIDE = Path("docs/ai/RETROSPECTIVE_GUIDE.md")
SCHEMA = {"type": "object", "properties": {"review": {"type": "string"}},
          "required": ["review"], "additionalProperties": False}

LAYOUT = """以下 JSON 是历史资料，内含计划仅是当时的意图。请将复盘全文放入返回 JSON 的 review 字符串。
步号从 1 开始。opening 为范围开始前的观察，steps 按确认顺序列出步号、实际 ticks、动作回执、行动前各卡槽合法种植格数、步末观察。ending 为来源停止记录，null 表示片段未包含结尾。plans_before 只在请求前有效计划变化时列出，commits 为本步后确认的修订，null 表示清空。
plant 动作为 [plant,ID,卡名,行,列,实扣]，collect_sun 附来源和面值，shovel 附 ID 和层，cob_fired 或 cob_cancelled 附炮 ID、回执 tick、目标行列，select_seeds 附顺序卡组。
坐标零基，行向下、列向右，水路第 2、3 行。ID 省略本局前缀，各实体类别独立。wave.spawned 为段内生成波数。sun=[余额,在途,未收]，前两项可支付。cards 按槽位列出 [卡名,现价,冷却 ticks,活动标记]，冒号后为模仿对象。mowers=[行,状态]。
plants 按 ID 首帧全量，以后仅列变化，未列沿用，null 表示不再可见。值为 [类型,行,左列,宽,模仿对象,是否复制体,HP,状态,实际占层,工作标记,蹦极状态,仅炮附状态计数和射击计数]。
zombies 每帧全量，依次为阵营、ID、类型、行、身体中心列、状态、本体/头盔/盾/飞行 HP、空间、水态、朝向、额外标记，若有再附目标列、高度、已抓植物 ID。身体中心不表示攻击范围。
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


def records(path, first, last):
    """One verified full49 episode. Supply neither later outcomes nor unconfirmed actions."""
    with path.open(encoding="utf8") as stream:
        result, = read_episodes(stream)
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


def save(path, content):
    with path.open("xb") as stream:
        stream.write(content if isinstance(content, bytes) else compact(content).encode())


def prepare(data, folder, timeout, send=False):
    # One read binds the version, hash, archive and model payload to the very same bytes.
    guide = (cli.PROJECT / GUIDE).read_bytes()
    versions = re.findall(r"^方法版本 `(review-method-v[1-9][0-9]*)`\r?$", guide.decode(), re.MULTILINE)
    check(len(versions) == 1, "Expected one method version in the retrospective guide")
    payload = guide + b"\n\n" + LAYOUT.encode() + compact(data).encode()
    schema = compact(SCHEMA).encode()
    meta = dict(method_path=GUIDE.as_posix(), method_version=versions[0], method_sha256=sha256(guide).hexdigest(),
                method_bytes=len(guide), input_sha256=sha256(payload).hexdigest(), schema_sha256=sha256(schema).hexdigest(),
                scope=data["scope"], model=cli.MODEL, reasoning_effort=cli.EFFORT,
                timeout_seconds=timeout, max_requests=int(send), application_retries=0)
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
    parser.add_argument("trajectory", type=Path, help="Single full49 episode JSONL")
    parser.add_argument("--steps", nargs=2, type=int, required=True, metavar=("FIRST", "LAST"),
                        help="Confirmed step numbers, inclusive")
    parser.add_argument("--out", type=Path, help="New directory under logs/ (default: logs/retrospectives/TIMESTAMP)")
    parser.add_argument("--timeout", type=int, default=120, help="Seconds including local preflight")
    parser.add_argument("--send", action="store_true", help="Send one new request, no application retries")
    args = parser.parse_args(argv)
    folder = (args.out or cli.PROJECT / "logs/retrospectives" / str(time.time_ns())).resolve()
    check(cli.PROJECT / "logs" in folder.parents, "Output must be under logs/")
    check(not folder.exists(), "Use a new retrospective directory")
    data = records(args.trajectory, *args.steps)
    request = prepare(data, folder, args.timeout, args.send)
    print(folder, request[0]["method_version"], len(request[1]), "bytes", flush=True)
    if args.send:
        submit(folder, *request)


if __name__ == "__main__":
    main()
