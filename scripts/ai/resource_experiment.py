"""Task 045B. Reconstruct from confirmed prefixes, freeze, then submit once per arm."""
import argparse
import json
from pathlib import Path
import tempfile
import time

from pvz_ai import codex_cli as cli
from pvz_ai.llm_agent import parse_output
from pvz_ai.protocol import allowed
from read_trajectory import check, read_episodes
from resource_ledger import ResourceLedger, GoalTracker, Objective, category
from retrospective import ReviewTrace, save
from strategic_discovery import ROOT, compact, digest

PATH = ROOT / "task045/game.jsonl"
OUT = ROOT / "task045b"
HASH = "2e02a203143b6cc84ac4e7ede1ccf8d56942c92d6a83038d9a6fef0cf4504aee"
NODES = {376: "select_seeds", 422: "twin_sunflower", 445: "winter_melon",
         512: "twin_sunflower", 582: "winter_melon", 628: "twin_sunflower"}
ORDER = [(step, arm) for i, step in enumerate(NODES) for arm in ("AB" if i % 2 == 0 else "BA")]


def declared(step, plan):
    # Hand-checked annotations, applied only *after* the relevant command was confirmed.
    if step == 1:
        check("各留列0、1" in plan["target_lineup"], "Wrong reservation")
        return Objective("water-pair", 1, "target_lineup", step, 0, (2, 0), status="reserved")
    if step in (376, 452):
        check("900" in plan["build_order"] and "150" in plan["build_order"] and
              "行2列0、1" in plan["build_order"], "Wrong construction plan")
        return Objective("water-pair", 2 if step == 376 else 3, "build_order", step, 1, (2, 0), 150, 900)
    raise ValueError("Unannotated revision")


def resource_summary(r):
    def row(w):
        return [w["active"]/100, w["income"], w["spent"], w["net"]]
    resources = dict(available=r["available"], uncollected=r["uncollected"], equivalent=r["equivalent"],
                     last30=row(r["windows"][30]), last60=row(r["windows"][60]), stage=row(r["stage"]),
                     units="等效花按工作状态。近30/60游戏秒及本段[有效战斗秒,实收含天降,实付,净额]。有效秒不足为短样本。")
    return resources


def summary(r, g):
    resources = resource_summary(r)
    if "gap" not in g:
        return dict(resources=resources, objective=dict(status=g["status"], threshold=None, reserve=None, gap=None))
    objective = dict(type=g["objective"]["kind"], origin=list(g["objective"]["origin"]),
                     entry=g["objective"]["threshold"], remaining=g["remaining"], reserve=g["objective"]["reserve"],
                     gap=g["gap"], gapDelta30=g["changes"][30], gapDelta60=g["changes"][60],
                     planMinGap=g["minimum"], ageSeconds=g["age"], paidHere=g["related"], paidOther=g["other"],
                     constraints=g["constraints"], cooldownTicks=g["cards"], seconds60=g["estimates"][60],
                     units="原开工门槛entry。缺口=max(0,剩余成本+储备−可付)，变化为今减旧。自目标确认起按目标格前置及升级/其他计支出。秒数按近60秒[净速,假设无新增支出按收入速]外推，波动大，非预测；null为样本不足或速度非正。")
    return dict(resources=resources, objective=objective)


def payload(inputs):
    return (inputs["instructions"] + "\n\n" + inputs["prompt"]).encode()


def pair(m, point):
    a = m["input"]
    check(a["prompt"].endswith("\n}"), "Unexpected prompt format")
    extra = summary(point["resources"], point["goal"])
    b = dict(a, prompt=a["prompt"][:-2] + ",\n" + compact(extra)[1:])
    original = json.loads(a["prompt"])
    check(not original.keys() & extra.keys() and json.loads(b["prompt"]) == dict(original, **extra)
          and cli.schema(a) == cli.schema(b), "Unexpected arm difference")
    return {"A": a, "B": b}


def replay(lines, stop=None, nodes=NODES):
    tracker = GoalTracker()
    points, cases = [], {}
    for line in lines:
        r = json.loads(line)
        kind = r["kind"]
        if kind == "episode_start":
            ledger = ResourceLedger(r["initial"])
        elif kind == "model_call":
            i = r["index"]
            o = ledger.obs
            res = ledger.snapshot()
            goal = tracker.snapshot(o, res, r["legal_actions"])
            point = dict(step=i, resources=res, goal=goal, phase=o["phase"])
            points.append(point)
            if i in nodes:
                cases[i] = (pair(r, point), r["legal_actions"], o)
            if i == stop:
                return points, cases
            proposal = r["plan_proposed"]
        elif kind == "decision":
            check(r["before"] == o, "State differs from confirmed prefix")
            action = r["action"]
        elif kind == "transition":
            got, paid = ledger.confirm(action, r)
            tracker.confirm(o, ledger.obs, paid, r["events"])
            if r["plan_resolution"]["committed"]:
                tracker.set_goal(declared(i, proposal), ledger.obs)
            name = action["type"]
            if name == "plant":
                card = o["seed_packets"][action["slot"]]
                name = card["imitates"] or card["seed"]
            if i in nodes:
                check(name == nodes[i], "Wrong historical decision")
            if name == "shovel":
                point["removed"] = ledger.removed[-1]
            point.update(action=action, name=name, paid=paid, received=got,
                         bucket=category(name) if paid else None)
    res = ledger.snapshot()
    points.append(dict(step=i+1, resources=res, goal=tracker.snapshot(ledger.obs, res), phase=ledger.obs["phase"]))
    return points, cases


def schema(inputs):
    return json.dumps(cli.schema(inputs)).encode()


def reconstruct(nodes=NODES):
    check(digest(PATH.read_bytes()) == HASH, "Wrong trajectory")
    with PATH.open() as f:
        result, = read_episodes(f)
    check(result["steps"] == 655, "Incomplete history")
    with PATH.open() as f:
        return replay(f, nodes=nodes)


def freeze(points, cases):
    OUT.mkdir(exist_ok=True)
    save(OUT / "ledger.json", points)
    for i, arm in ORDER:
        inputs = cases[i][0][arm]
        folder = OUT / f"{i}{arm}"
        folder.mkdir()
        raw = payload(inputs)
        save(folder / "input.txt", raw)
        save(folder / "schema.json", schema(inputs))
        save(folder / "meta.json", dict(input_sha256=digest(raw), size=len(raw),
             schema_sha256=digest(schema(inputs)), step=i, arm=arm, timeout=90,
             model=cli.MODEL, effort=cli.EFFORT, retries=0))
        print(i, arm, len(raw), digest(raw)[:12])


def decide(inputs, legal, obs, output):
    decision, _ = parse_output(output, legal, seed_ids=inputs.get("seed_ids"), stage_planning=True, journal=True)
    check(allowed(obs, legal, decision.action), "Invalid action")
    return decision.action


def send(cases):
    runtime = cli.check_runtime(90, float("inf"))
    for i, arm in ORDER:
        inputs = cases[i][0][arm]
        folder = OUT / f"{i}{arm}"
        check(payload(inputs) == (folder / "input.txt").read_bytes()
              and schema(inputs) == (folder / "schema.json").read_bytes()
              and not (folder / "attempt.json").exists(), "Changed or attempted input")
    save(OUT / "started.json", dict(order=ORDER, version=runtime.version))
    for idx, (i, arm) in enumerate(ORDER, 1):
        arms, legal, obs = cases[i]
        inputs = arms[arm]
        folder = OUT / f"{i}{arm}"
        save(folder / "attempt.json", dict(order=idx, time=time.time()))
        start = time.monotonic()
        trace = ReviewTrace(folder, 90, start+90)
        result = dict(success=False)
        try:
            with tempfile.TemporaryDirectory(prefix="snapshot-") as temp:
                check(cli.PROJECT not in Path(temp).resolve().parents, "Isolation")
                spec = Path(temp) / "response.json"
                save(spec, schema(inputs))
                output = cli.run(cli.command(runtime.executable, spec), temp, trace, payload(inputs))
                answer = cli.decode(*output, cli.schema(inputs), trace=trace,
                                    first_shovel_choice=inputs.get("first_shovel_choice"))
                trace.remaining()
                raw = (folder / "first_response.json").read_bytes()
                check(json.loads(raw) == json.loads(answer["output"]), "Response mismatch")
                result.update(success=True, action=decide(inputs, legal, obs, answer["output"]),
                              output_sha256=digest(raw))
        except Exception as error:
            result.update(error=str(error) if isinstance(error, cli.BackendError) else type(error).__name__)
        finally:
            result.update(elapsed=round(time.monotonic()-start, 3), usage=trace.usage, timing=trace.times,
                          session=trace.session_hash, diagnostics=trace.details(result.get("error")))
            save(folder / "result.json", result)
            print(idx, i, arm, result["success"], result.get("error"), result["elapsed"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--send", action="store_true")
    args = parser.parse_args()
    points, cases = reconstruct()
    if args.send:
        send(cases)
    else:
        freeze(points, cases)
