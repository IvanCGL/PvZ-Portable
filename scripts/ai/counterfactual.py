"""One-shot public-snapshot planning comparison. Offline unless --send is explicit."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import time

from retrospective import ReviewTrace, cli, save, check
from spatial_inputs import viewer_inputs

HERE = Path(__file__).resolve().parent
TRACE = cli.PROJECT / "logs/task041/game.jsonl"
REPLAY = HERE / "diagnostics/pool_review_041.json.gz"
STEPS = (232, 707, 967, 1210)
TEXT = {"type": "string"}
COMMON = """只用所附快照做泳池无尽阵型规划，中文简答，按指定 JSON 返回可核查的结论，不展开思维过程，不执行动作。
下附游戏资料只供参考，原游戏的动作、选卡和输出格式要求在这里不适用。行列从零起算，多格用左端原点。"""
PROPOSE = """简述阵型目标、眼下问题和 prior_plan 明确的未来空间用途（引用对应原句，无则写未指定）。
自主提出少量有实际差异的方案，通常 2–4 个，可维持、调整、替换、延后或重排，按出现次序编号，从 1 开始。无需排名。
每项写简短目的和安排。targets 按设想次序列关键拟建设目标的实际英文种名与行列，含替换后的目标。没有具体落点则留空，不为填表臆造。"""
JUDGE = """独立比较给定方案，逐项简述取舍，选择一项（从 1 开始），也可暂缓或拒绝。说明具体依据、需承担的代价和下一阶段建设重点。
说明如何处理原计划及原因，列目标阵型与关键位置、过渡步骤和重新考虑的条件。各字段简短，提出的安排都尚未执行。"""
NOTE = """补充当前快照的分项估算。at 为占格，build 为新增阳光，remove 为清除的历史投入（≈为估算，不退还），loss 为移除功能。
threat 含列先验 prior、截至当前按种类去重的实体离场次数 lost（原因未定）与逐格近似占用 ticks，零次不等于安全。
overlap 列出与可定位旧用途的交集，plan 为旧植物和原点，quote 为原文，shared 为行、列、当前各层。重叠可兼容或调整，未列不保证无冲突。
每项独立按原棋盘报价，不能直接相加。先后依赖、重复移除、共享前置、动态加价、后续卡组与冷却需另行核对。"""


def encode(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode()


def digest(x):
    return sha256(x).hexdigest()


def obj(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def array(item, limit):
    return dict(type="array", items=item, maxItems=limit)


def enum(values):
    return dict(type="string", enum=list(values))


def proposal_schema(k):
    place = obj(type=enum(t for t in k["plants"] if t != "imitater"),
                row=dict(type="integer", minimum=0, maximum=5), col=dict(type="integer", minimum=0, maximum=8))
    return obj(goal=TEXT, problem=TEXT, planned_use=TEXT,
               options=array(obj(purpose=TEXT, plan=TEXT, targets=array(place, 10)), 4))


def judge_schema(n):
    return obj(comparison=TEXT, choice=enum([str(i+1) for i in range(n)]+["暂缓", "拒绝"]),
               basis=TEXT, cost=TEXT, priority=TEXT, revision=enum(["保留", "局部调整", "结构性调整"]),
               rationale=TEXT, lineup=TEXT, transition=TEXT, revisit=TEXT)


def validate(x, spec):
    if spec["type"] == "object":
        check(isinstance(x, dict) and x.keys() == spec["properties"].keys(), "shape")
        for key, item in x.items():
            validate(item, spec["properties"][key])
    elif spec["type"] == "array":
        check(isinstance(x, list) and len(x) <= spec["maxItems"], "array")
        for item in x:
            validate(item, spec["items"])
    elif spec["type"] == "integer":
        check(type(x) is int and spec["minimum"] <= x <= spec["maximum"], "coordinate")
    else:
        check(isinstance(x, str) and x.strip() and x in spec.get("enum", [x]), "text")


def records(path=TRACE):
    """Use only the original input of call i+1. Its output and the next decision are out of scope."""
    step = 0
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["kind"] == "transition":
                step += 1
                check(row["index"] == step, "gap")
            if row["kind"] == "model_call" and step in STEPS:
                check(row["call"] == step + 1, "wrong side of boundary")
                inp = row["input"]
                yield step, dict(reference=inp["instructions"], public=json.loads(inp["prompt"]))
                if step == STEPS[-1]:
                    return


def reservations(step, prior):
    plans = []
    for quote, plant, rows, cols in json.loads((HERE / "formation_quotes.json").read_text())[str(step)]:
        check(any(quote in line for line in prior["intent"].values()), "unsourced reservation")
        plans.extend(dict(quote=quote, type=plant, row=r, col=c) for r in rows for c in cols)
    return plans


def load_nodes():
    run, = json.loads(gzip.decompress(REPLAY.read_bytes()))["runs"]
    nodes = dict(records())
    check(tuple(nodes) == STEPS, "missing input")
    for i, data in nodes.items():
        p = data["public"]
        f = run["frames"][i]
        state = p["state"]
        check(f["revision"] == i and f["tick"] == state["tick"] and f["sun"] == state["sun"]
              and f["phase"] == state["phase"] and f["stage"] == state["survival_stage"], "snapshot")
        change = [a for a in run["stage_memory"]["changes"] if a["frame"] <= i][-1]
        check(change["intent"] == p["prior_plan"]["intent"] and p["mechanics"] and p["action_experience"], "plan")
        reservations(i, p["prior_plan"])
    return nodes, run


def public_prefix(i, run):
    keys = ("tick", "revision", "stage", "phase", "slots", "prices", "sun", "plants", "plant_state",
            "features", "residues", "held", "detached", "plant_action")
    frames = []
    for f in run["frames"][:i+1]:
        frame = {k: f[k] for k in keys if k in f}
        frame["confirmed"] = [{k: a[k] for k in ("type", "seed", "row", "col") if k in a}
                              for a in f["confirmed"]]
        frames.append(frame)
    prefix = dict(sha256=run["sha256"], terrain=run["terrain"], frames=frames,
                  shovels=[dict(after_frame=d["after_frame"], event=d["event"])
                           for d in run["shovels"] if d["after_frame"] <= i])
    return prefix


def quotes(i, prior, options, run, inputs):
    prefix = public_prefix(i, run)
    check(inputs["sha256"] == run["sha256"], "offers mismatch")
    payload = dict(run=prefix, at=i, inputs=dict(inputs, offers=inputs["offers"][:i+1]),
                   plans=reservations(i, prior), options=options)
    return json.loads(subprocess.check_output(["node", str(HERE / "formation_quotes.js")], input=encode(payload)))


def base(data, task):
    return encode(data) + ("\n\n" + COMMON + "\n" + task).encode()


def pair(data, options, spatial):
    a = base(data, JUDGE) + "\n方案（序号即 ID）\n".encode() + encode(options)
    extra = ("\n" + NOTE + "\n").encode() + encode(spatial)
    return {"A": a, "B": a + extra}, judge_schema(len(options))


def request(folder, payload, spec, extra, runtime):
    folder.mkdir()
    schema = encode(spec)
    save(folder / "input.txt", payload)
    save(folder / "schema.json", schema)
    start = time.monotonic()
    meta = dict(model=cli.MODEL, effort=cli.EFFORT, cli=runtime.version, timeout=90, retries=0,
                input_bytes=len(payload), extra_bytes=extra, input_sha256=digest(payload), schema_sha256=digest(schema))
    save(folder / "request.json", meta)
    trace = ReviewTrace(folder, 90, start+90)
    result = dict(meta, ok=False, output_bytes=0)
    try:
        with tempfile.TemporaryDirectory(prefix="snapshot-") as tmp:
            check(cli.PROJECT not in Path(tmp).resolve().parents, "isolation")
            path = Path(tmp) / "response.json"
            save(path, schema)
            argv = cli.command(runtime.executable, path)
            save(folder / "attempt.json", {"attempt": 1})
            status, _, _ = cli.run(argv, tmp, trace, payload)
            trace.remaining()
            if trace.failure:
                raise cli.BackendError(trace.failure["category"])
            if status or not trace.session_hash or not {"response", "turn_completed"} <= trace.times.keys():
                raise cli.BackendError("cli_response_not_confirmed")
            raw = (folder / "first_response.json").read_bytes()
            result.update(output_bytes=len(raw), output_sha256=digest(raw))
            output = cli.strict_json(raw.decode())
            validate(output, spec)
            result.update(ok=True, output=output)
    except Exception as exc:
        result["error"] = str(exc) if isinstance(exc, cli.BackendError) else type(exc).__name__
    finally:
        result.update(seconds=round(time.monotonic()-start, 3), usage=trace.usage)
        save(folder / "result.json", dict(result, timing=trace.times, diagnostics=trace.details(result.get("error")),
                                         session_hash=trace.session_hash))
        print(folder.name, result.get("error", "ok"), result["seconds"], flush=True)
    return result


def experiment(out, send=False):
    nodes, run = load_nodes()
    inputs = viewer_inputs([run])
    spec = proposal_schema(inputs["mechanics"])
    out.mkdir(parents=True, exist_ok=False)
    save(out / "inputs.json", nodes)
    save(out / "proposal.json", spec)
    for step, data in nodes.items():
        # Exercise the pipeline with no injected candidate before any real request.
        check(quotes(step, data["public"]["prior_plan"], [], run, inputs) == [], "empty")
    if not send:
        return
    runtime = cli.check_runtime(90, time.monotonic()+90)
    for j, (i, data) in enumerate(nodes.items()):
        node = dict(step=i, order="P"+("AB" if j%2==0 else "BA"))
        p = request(out / f"{i}P", base(data, PROPOSE), spec, 0, runtime)
        node["P"] = p
        if p["ok"]:
            options = p["output"]["options"]
            save(out / f"{i}-options.json", options)
            spatial = quotes(i, data["public"]["prior_plan"], options, run, inputs)
            node["spatial"] = spatial
            payloads, schema = pair(data, options, spatial)
            for arm in node["order"][1:]:
                payload = payloads[arm]
                node[arm] = request(out / f"{i}{arm}", payload, schema, len(payload)-len(payloads["A"]), runtime)
        save(out / f"{i}.json", node)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--send", action="store_true", help="Up to twelve isolated calls, no retries")
    args = parser.parse_args()
    experiment(args.out, args.send)
