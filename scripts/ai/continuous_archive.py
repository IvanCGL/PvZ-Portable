"""Offline, read-only reconstruction of the fresh continuous strategy pilot."""
from collections import Counter
import json

from agent_memory import build, companion, seal
from continuous_pilot import OUT, ROOT, check, compact, save
from pilot_record import steps, stage_stats, layout
from read_trajectory import read_episodes
from strategy_memory import StrategyMemory
from spatial_history import History


def archive(path, *, start=None, by_source=None):
    state = StrategyMemory()
    history = History()
    reviews, ledger, waits = [], [], []
    income = Counter(by_source)
    if start:
        data = start["agent_memory"]["data"]
        state = StrategyMemory.restore(data,start["initial"])
        history = History.restore(data["history"],start["initial"])
    offset = history.steps
    departed = len(history.departures)
    removed = len(state.ledger.removed) if state.ledger else 0
    interval = None
    for m,d,t in steps(path):
        i = t["index"]
        o, n, a = d["before"],t["observation"],d["action"]
        reply = json.loads(m["output"])
        sent = json.loads(m["input"]["prompt"])
        check(sent.get("strategy_memory")==state.memory,"Strategy drift")
        trigger = state.reason(o)
        if trigger:
            reviews.append(dict(step=i, tick=o["tick"], stage=o["survival_stage"], wave=o["wave"]["spawned"],
                                flags=o["wave"]["flags_completed"], context=sent["review_context"],
                                resources=sent["resources"], board=layout(o), prior=state.memory,
                                prior_plan=m["plan_before"], reply=reply))
        history.confirm(o,t)
        state.confirm(o,a,t,reply,t["plan_resolution"])
        if trigger:
            reviews[-1].update(confirmed=state.memory, effective_tick=n["tick"])
        if a["type"]=="collect_sun":
            token = next(s for s in o["collectible_sun"] if s["id"]==a["id"])
            income[token["source"]] += token["value_sun"]
        if a["type"] in ("collect_sun","wait") and o["phase"]=="playing":
            if not interval:
                interval = dict(first=i, tick=o["tick"], offers=[], waits=0)
                waits.append(interval)
            interval.update(last=i, end=n["tick"])
            interval["waits"] += int(a["type"]=="wait")
            slots = sorted({x["slot"] for x in d["legal_actions"] if x["type"]=="plant"})
            plants = [o["seed_packets"][slot] for slot in slots]
            options = [p["imitates"] or p["seed"] for p in plants]
            if set(options) & {"sunflower","twin_sunflower","sun_shroom"}:
                interval["offers"].append(i)
        else:
            interval = None
        r = state.ledger.snapshot()
        item = dict(step=i, tick=n["tick"], version=state.version, action=a["type"],
                    by_source=dict(income), watch=state.hit, **{k:v for k,v in r.items() if k!="tick"})
        if a["type"]=="plant":
            packet = o["seed_packets"][a["slot"]]
            item.update(seed=packet["imitates"] or packet["seed"],row=a["row"],col=a["col"])
        if start:
            item["global_step"] = i + offset
            if trigger:
                reviews[-1]["global_step"] = i + offset
        ledger.append(item)
    return dict(reviews=reviews, waits=waits, ledger=ledger, departures=history.departures[departed:],
                removed=state.ledger.removed[removed:] if state.ledger else [])


def verify(path):
    from observe_mechanics import integrity
    errors = []
    headers = integrity(path.with_name("native.jsonl"), errors)
    with path.open() as stream:
        start = json.loads(next(stream))
    check(not errors and len(headers)==1 and headers[0]["run"]==start["run_id"]
          and headers[0]["build"]==start["engine"]["engine_build"]
          and headers[0]["episode"]==start["episode_id"], "Observer does not match the run")
    with path.open() as f:
        result, = read_episodes(f)
    with path.open() as stream:
        receipts = [json.loads(line) for line in stream if '"checkpoint_saved"' in line]
    for row in receipts:
        if row["kind"]!="checkpoint_saved":
            continue
        receipt = row["checkpoint"]
        original = json.loads(companion(path.parent/"checkpoints"/receipt["id"]).read_text())
        rebuilt = build(path,receipt)
        check(seal(dict(rebuilt["data"],rebuilt=False)) == original, "Sidecar mismatch")
        print(receipt["id"],original["data"]["strategy"]["memory"]["version"])
    return result


def timeline(data):
    rows = [dict(i=p["step"],t=p["tick"],v=p["version"],a=p.get("seed",p["action"]),
                 sun=p["available"],prod=p["equivalent"],inc=p["total"]["income"],spent=p["total"]["spent"])
            for p in data["ledger"]]
    source = compact(dict(rows=rows,reviews=data["reviews"])).replace("<",r"\u003c")
    return """<!doctype html><html lang=zh><meta charset=utf-8><title>046 · 战略时间线</title>
<style>body{font:16px/1.6 system-ui;max-width:1000px;margin:3vw auto;color:#183e3c;background:#f4f6f5}
section,header{background:white;padding:18px;margin:10px;border-radius:10px}input{width:100%}
button,a{color:#067665;margin:4px;padding:6px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.6 system-ui}</style>
<header><a href="review.html">打开真实棋盘回放</a><h2>046 · 战略时间线</h2>
<div id="links"></div><input id="step" type="range" min="1" value="1"><p id="facts"></p></header>
<section><h3>当前有效战略 · 模型声明</h3><pre id="active"></pre></section>
<section><h3>最近复查原文 · 计划不代表已执行</h3><pre id="review"></pre></section>
<script>const {rows,reviews}="""+source+""";
const el=id=>document.getElementById(id);
function show(i){
 el('step').value=i;
 const r=rows[i-1], rev=reviews.filter(x=>x.step<=i).at(-1);
 el('facts').textContent=`#${i} 已执行 ${r.a} · tick ${r.t} · v${r.v} · 可付 ${r.sun} · 等效产能 ${r.prod} · 累计收 ${r.inc} / 付 ${r.spent}`;
 el('active').textContent=JSON.stringify(rev?.confirmed,null,2);
 el('review').textContent=rev?'#'+rev.step+' '+rev.context.trigger+'\\n'+JSON.stringify(rev.reply,null,2):'';
}
for(const x of reviews){const b=document.createElement('button');b.textContent='#'+x.step+' '+x.context.trigger;b.onclick=()=>show(x.step);el('links').append(b)}
el('step').max=rows.length;el('step').oninput=e=>show(+e.target.value);if(rows.length)show(1)
</script></html>"""


def publish(name,raw):
    path = OUT/name
    if path.exists():
        check(path.read_bytes()==raw,"Derived file changed: "+name)
    else:
        save(path,raw)


if __name__=="__main__":
    from review_loadouts import attach_research, collect, render
    from decision_journal import generate
    path = OUT/"game.jsonl"
    result = verify(path)
    data = archive(path)
    for key,value in dict(data, stages=stage_stats(path)).items():
        publish(key+".json",compact(value).encode())
    publish("timeline.html",timeline(data).encode())
    # The journal reader is portable across versions of the local replay UI.
    if not (OUT/"review.html").exists():
        replay = collect(ROOT, (("Journal", "task046/game.jsonl"),))
        run, = replay["runs"]
        run.update(task="046",journal=generate(path))
        check(run["sha256"]==run["journal"]["sha256"],"Journal mismatch")
        publish("review.html",render(attach_research(replay,OUT/"native.jsonl")).encode())
    print(result["steps"],"confirmed",len(data["reviews"]),"reviews")
