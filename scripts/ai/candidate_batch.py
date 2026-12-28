"""Balanced independent planning calls. Preparation is offline, submission is explicit and single-use."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import time

import counterfactual as cf
from counterfactual import HERE, check, encode, digest, save, obj, enum, array, TEXT
from knowledge.integration import freeze, assemble
from knowledge.spatial import planning_input
from spatial_inputs import mechanics

BOUNDARIES = {232:194, 1210:1210}
INTENTS = ("BUILD_NOW","BUILD_LATER","KEEP","REPLACE","REMOVE","REBUILD_IF_LOST","TEMPORARY","DEFER")
TASK = """简述当前目标、问题与 prior_plan 中明确的关键空间用途。
自主提出值得考虑的未来建设方案，通常2至4项，按出现顺序从1编号，不足可少列。可延续原计划，也可调整，不要求改变布局。
每项简述当前建设目标、未来阵型、相对原计划的关系（沿用/局部调整/暂离/改长期目标/未知）、理由、代价、过渡与需要复查的风险条件。各字段一两句。
targets仅列已确定的重要位置，英文种名、零基原点、用途及时机。未定位置留在文字中，可空数组。
BUILD_NOW当前拟建，BUILD_LATER以后建，KEEP保留，REPLACE换成所列植物，REMOVE清除所列植物，REBUILD_IF_LOST仅现有植物损失后重建，TEMPORARY临时用，DEFER暂缓。
最后给出偏好编号或保留原计划、暂缓、拒绝，并简述依据。"""
NOTE = """公开累计记录，截止本快照。occupied为逐行逐列任一层占用的近似ticks（按区间起点），非受攻击时间。
changes仅列有变化的[种名,完整占格,独立损失列表,存续实体降血区间数,可见降血合计]。每次损失为[零基阶段,确认步,压=见压扁或离=其他离场]，原因未定，多格只计一次。
排除已知铲除、升级消耗及一次性或变身类离场，端点间可漏记，无记录不证明安全。"""


def schema():
    target = obj(type=enum(k for k in mechanics()["plants"] if k!="imitater"),
                 row=dict(type="integer",minimum=0,maximum=5), col=dict(type="integer",minimum=0,maximum=8),
                 intent=enum(INTENTS), use=TEXT)
    option = obj(goal=TEXT, lineup=TEXT, plan_relation=enum(["FOLLOW","ADAPT","DEVIATE","REPLAN","UNKNOWN"]),
                 targets=array(target,12), reason=TEXT, tradeoff=TEXT, transition=TEXT, rethink_if=TEXT)
    return obj(goal=TEXT,problem=TEXT,planned_use=TEXT,options=array(option,4),
               choice=enum(["1","2","3","4","保留原计划","暂缓","拒绝"]),basis=TEXT)


def schedule():
    return [f"{i}{arm}{sample}" for i in BOUNDARIES
            for sample, order in enumerate(("ABC","BCA","CAB"),1) for arm in order]


def history(run,i):
    prefix = cf.public_prefix(i,run)
    check(len(prefix["frames"])==i+1 and prefix["frames"][-1]["revision"]==i,"prefix")
    payload = encode(dict(run=prefix,mechanics=mechanics()))
    return json.loads(subprocess.check_output(["node",str(HERE/"candidate_history.js")],input=payload))


def requests(node):
    original = node["snapshot"]
    public = dict(original["public"], mechanics=node["enhanced"])
    a = cf.base(original,TASK)
    b = cf.base(dict(original,public=public),TASK)
    return dict(A=a,B=b,C=b+("\n"+NOTE+"\n").encode()+encode(node["history"]))


def build():
    baseline = {x["step"]:x["snapshot"] for x in json.loads(gzip.decompress(
        (HERE/"diagnostics/formation_042b.json.gz").read_bytes()))}
    run, = json.loads(gzip.decompress(cf.REPLAY.read_bytes()))["runs"]
    old = freeze(1600,"decision")
    spatial = freeze(1600,"decision",spatial=True)
    nodes = {}
    step = 0
    with cf.TRACE.open() as stream:
        for row in map(json.loads,stream):
            if row["kind"]=="transition":
                step += 1
                check(step==row["index"],"step gap")
            if row["kind"]!="model_call" or step not in BOUNDARIES:
                continue
            check(row["call"]==step+1 and step not in nodes,"call boundary")
            # Deliberately take only input, never model output, proposed plan or decision.
            inp = row["input"]
            public = json.loads(inp["prompt"])
            snapshot = dict(reference=inp["instructions"],public=public)
            check(snapshot==baseline[step],"042B snapshot")
            frame = run["frames"][step]
            prior = [v for v in run["stage_memory"]["changes"] if v["frame"]<=step][-1]
            check(prior["frame"]==BOUNDARIES[step] and public["prior_plan"]["intent"]==prior["intent"]
                  and frame["tick"]==public["state"]["tick"] and frame["sun"]==public["state"]["sun"]
                  and public["action_experience"],"plan or state")
            receipt = inp["mechanics"]
            check(receipt==json.loads(encode(assemble(old,receipt["contexts"],receipt["before_bytes"],
                                                      "formation_input_version" in inp))),"receipt")
            major = planning_input(inp,spatial)
            changed = json.loads(major["prompt"])
            check(changed==dict(public,mechanics=changed["mechanics"]) and
                  all(changed["mechanics"]["facts"][k]==v for k,v in spatial["spatial"]["facts"].items()),"delta")
            nodes[step] = dict(snapshot=snapshot,enhanced=changed["mechanics"],history=history(run,step),
                               version=spatial["spatial"]["version"],receipts=[receipt,major["mechanics"]])
            if step==max(BOUNDARIES):
                break
    check(list(nodes)==list(BOUNDARIES),"missing node")
    return nodes


def manifest(nodes):
    result = {}
    for i,node in nodes.items():
        payloads = requests(node)
        for arm,p in payloads.items():
            result[str(i)+arm] = dict(bytes=len(p),sha256=digest(p),delta=len(p)-len(payloads["A"]))
    return dict(payloads=result,schedule=schedule(),schema_sha256=digest(encode(schema())))


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--send",action="store_true")
    args = parser.parse_args()
    out = args.folder
    nodes = build()
    spec = schema()
    info = manifest(nodes)
    if not args.send:
        out.mkdir(parents=True,exist_ok=False)
        save(out/"nodes.json",encode(nodes))
        save(out/"schema.json",encode(spec))
        save(out/"manifest.json",encode(info))
        print(info)
        return
    check((out/"nodes.json").read_bytes()==encode(nodes) and (out/"schema.json").read_bytes()==encode(spec)
          and (out/"manifest.json").read_bytes()==encode(info),"preflight changed")
    runtime = cf.cli.check_runtime(90,time.monotonic()+90)
    save(out/"started.json",info)
    sessions = set()
    for key in schedule():
        p = requests(nodes[int(key[:-2])])[key[-2]]
        cf.request(out/key,p,spec,info["payloads"][key[:-1]]["delta"],runtime)
        record = json.loads((out/key/"result.json").read_bytes())
        session = record.get("session_hash")
        if session:
            check(session not in sessions,"session reuse")
            sessions.add(session)


if __name__=="__main__":
    main()
