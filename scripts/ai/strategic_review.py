"""Isolated strategic review of pre-action public snapshots. Never starts a game."""
import argparse
import json
from pathlib import Path
import tempfile
import time

from journal_contract import valid
from resource_experiment import (ROOT, ReviewTrace, check, cli, compact, decide, digest,
                                 payload, reconstruct, save, summary)

OUT = ROOT / "task045c"
NODES = {376: "select_seeds", 452: "collect_sun", 628: "twin_sunflower"}
ORDER = [(step, arm, sample) for sample in (1, 2) for j, step in enumerate(NODES)
         for arm in ("AB" if (j+sample) % 2 else "BA")]
PROMPT = """本次同时做战略复查，另填 strategy。既有目标和计划仅代表先前意图，可以维持、调整执行方式、暂缓、放弃或替换。依据当前公开事实、进展、资源竞争和原假设是否仍成立，自主判断优先级。局势变化时可重新排序。紧急行动可以暂时偏离，说明影响及何时恢复或复查。
ACTIVE 表示愿主动创造条件并为之取舍，OPPORTUNISTIC 表示条件自然满足且不妨碍更高目标时执行，DEFERRED 表示暂不投入，UNCERTAIN 表示尚不承诺。最多一个主动目标。
primary_goal 和 goal_status 写当前首要目标及状态，supporting_evidence 写选择依据，tradeoff 写可推迟的投入或代价，progress_indicator 写可观察的进展，reconsider_when 写复查条件，secondary_goals 列至多两个其他目标及状态，plan_update 表示对原计划的判断，action_relation 写本次选择与目标的关系。证据不足可直说。每项只写简短结论，勿展开思维过程。
原动作和 stage_plan 更新协议不变，strategy 不代替提交计划。FOLLOW 仅简写 journal，仍须填 strategy。"""


def attach(inputs, enabled=False):
    if not enabled:
        return inputs
    text = inputs["instructions"].replace("只在原有四个计划字段中写简短结论", "在四个计划字段中写简短结论")
    for clause in ("No explanations.", "No explanation."):
        text = text.replace(clause, "")
    return dict(inputs, instructions=text+"\n\n"+PROMPT)


def spec(inputs):
    base = cli.schema(inputs)
    if not inputs["instructions"].endswith(PROMPT):
        return base

    base["properties"]["strategy"] = strategy_schema()
    base["required"].append("strategy")
    return base


def strategy_schema():
    def obj(**fields):
        return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)

    def enum(*values):
        return dict(type="string", enum=list(values))

    text = dict(type="string", pattern=r"^[^\x00-\x1f\x7f-\x9f]{1,90}$")
    secondary = enum("OPPORTUNISTIC", "DEFERRED", "UNCERTAIN")
    strategy = obj(primary_goal=text, goal_status=enum("ACTIVE", *secondary["enum"]),
                   supporting_evidence=text, tradeoff=text, progress_indicator=text,
                   reconsider_when=text, secondary_goals=dict(type="array", maxItems=2,
                   items=obj(goal=text, status=secondary)),
                   plan_update=enum("KEEP", "ADJUST", "DEFER", "DROP", "REPLACE", "UNCERTAIN"),
                   action_relation=text)
    return strategy


def prepare(points, cases, step):
    arms, legal, obs = cases[step]
    p = points[step-1]
    extra = summary(p["resources"], p["goal"])
    extra["objective"]["source"] = "此前模型计划，供复查，可重新分类或放弃"
    a = attach(arms["A"], True)
    b = dict(a, prompt=a["prompt"][:-2]+",\n"+compact(extra)[1:])
    check(json.loads(b["prompt"]) == dict(json.loads(a["prompt"]), **extra)
          and spec(a) == spec(b), "Different conditions")
    return dict(A=a, B=b), legal, obs


def material():
    points, cases = reconstruct(NODES)
    return {i:prepare(points, cases, i) for i in NODES}


def files(inputs):
    return {"input.txt":payload(inputs), "schema.json":json.dumps(spec(inputs)).encode()}


def freeze(cases):
    OUT.mkdir()
    save(OUT/"protocol.json", dict(order=ORDER, prompt=PROMPT, model=cli.MODEL, effort=cli.EFFORT,
                                    timeout=90, retries=0))
    for i, arms in cases.items():
        for key, inputs in arms[0].items():
            folder = OUT/f"{i}{key}"
            folder.mkdir()
            data = files(inputs)
            for name, raw in data.items():
                save(folder/name, raw)
            context = json.loads(inputs["prompt"])
            save(folder/"meta.json", dict(hashes={k:digest(v) for k,v in data.items()},
                 size=len(data["input.txt"]), tick=arms[2]["tick"], resources=context.get("resources"),
                 objective=context.get("objective")))
            print(folder.name, len(data["input.txt"]), digest(data["input.txt"])[:12])


def verify(cases):
    for i, arms in cases.items():
        for key, inputs in arms[0].items():
            folder = OUT/f"{i}{key}"
            for name, raw in files(inputs).items():
                check((folder/name).read_bytes()==raw, "Frozen input changed")


def validate(inputs, legal, obs, raw):
    reply = cli.strict_json(raw.decode())
    check(valid(reply.pop("strategy"), spec(inputs)["properties"]["strategy"]), "Bad strategy")
    return decide(inputs, legal, obs, compact(reply))


def run_one(runtime, cases, idx, i, arm, sample):
    arms, legal, obs = cases[i]
    inputs = arms[arm]
    root = OUT/f"{i}{arm}"
    folder = root/str(sample)
    folder.mkdir()
    save(folder/"attempt.json", dict(order=idx, time=time.time(), version=runtime.version))
    result = dict(success=False)
    start = time.monotonic()
    trace = ReviewTrace(folder, 90, start+90)
    try:
        with tempfile.TemporaryDirectory(prefix="snapshot-") as temp:
            check(cli.PROJECT not in Path(temp).resolve().parents, "Isolation")
            path = Path(temp)/"response.json"
            save(path, (root/"schema.json").read_bytes())
            response = cli.run(cli.command(runtime.executable, path), temp, trace, payload(inputs))
            answer = cli.decode(*response, spec(inputs), trace=trace,
                                first_shovel_choice=inputs.get("first_shovel_choice"))
            trace.remaining()
            raw = (folder/"first_response.json").read_bytes()
            check(json.loads(raw) == json.loads(answer["output"]), "Response mismatch")
            result.update(success=True, action=validate(inputs,legal,obs,raw), output_sha256=digest(raw))
    except Exception as error:
        result.update(error=str(error) if isinstance(error, cli.BackendError) else type(error).__name__)
    finally:
        output = folder/"first_response.json"
        result.update(elapsed=round(time.monotonic()-start,3), usage=trace.usage, timing=trace.times,
                      session=trace.session_hash, diagnostics=trace.details(result.get("error")),
                      input_bytes=len(payload(inputs)), output_bytes=output.stat().st_size if output.exists() else 0)
        save(folder/"result.json",result)
        print(idx,i,arm,sample,result["success"],result.get("error"),result["elapsed"],flush=True)


def audit(cases):
    sessions = set()
    for idx,(i,arm,sample) in enumerate(ORDER,1):
        folder = OUT/f"{i}{arm}"/str(sample)
        r = json.loads((folder/"result.json").read_text())
        check(json.loads((folder/"attempt.json").read_text())["order"]==idx, "Order")
        raw = (folder/"first_response.json").read_bytes()
        arms,legal,o = cases[i]
        check(r["success"] and r["session"] and r["session"] not in sessions
              and r["output_sha256"]==digest(raw) and r["action"]==validate(arms[arm],legal,o,raw),
              "Unverified sample")
        sessions.add(r["session"])
    print(len(sessions),"verified independent sessions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["freeze","send","audit"])
    args = parser.parse_args()
    cases = material()
    if args.mode=="freeze":
        freeze(cases)
    else:
        verify(cases)
        if args.mode=="audit":
            audit(cases)
        else:
            runtime = cli.check_runtime(90,float("inf"))
            save(OUT/"started.json",dict(order=ORDER,version=runtime.version))
            for idx, item in enumerate(ORDER,1):
                run_one(runtime,cases,idx,*item)
