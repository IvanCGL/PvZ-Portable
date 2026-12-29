"""Public chain projection, one-shot native-loss review and offline playback."""
from collections import deque
import json
import sys

from continuous_archive import archive, timeline, verify
from continuous_pilot import PROMPTS, archived, compact, run_study
from pilot_record import project, steps, stage_stats
from read_trajectory import read_episodes
from resume_continuous import OUT, PARENT, ROOT, RUN, HASH, KEY, check, digest, save, canonical
from spatial_history import History

PATH = OUT/"game.jsonl"
OFFSET = 666


def read(path):
    return json.loads(path.read_bytes())


def start_record():
    with PATH.open() as stream:
        start = json.loads(next(stream))
        first = json.loads(next(stream))
    check(digest((PARENT/"game.jsonl").read_bytes())==HASH and
          start["resumed_from"]["id"]==KEY and start["resumed_from"]["manifest"]["run_id"]==RUN
          and start["initial"]["revision"]==OFFSET and start["agent_memory"]==read(OUT/"import.json")
          and canonical(first["input"])==(OUT/"first-input.json").read_bytes(),"Chain mismatch")
    return start


def restored(start):
    return History.restore(start["agent_memory"]["data"]["history"],start["initial"])


def segment(path, start=None):
    data = project(path,history=restored(start) if start else None)
    reviews = []
    tail = deque(maxlen=13)
    for call,d,t in steps(path):
        o = d["before"]
        if call["input"].get("strategic_review"):
            reviews.append(dict(step=t["index"],tick=o["tick"],strategy=json.loads(call["output"])["strategy"]))
        tail.append(o)
        last = t["observation"]
    tail.append(last)
    data.update(strategicReviews=reviews, outcome=last["phase"])
    if start:
        data["finalWindow"] = [dict(tick=o["tick"],stepCompleted=o["revision"]-OFFSET,
                                   phase=o["phase"],sun=o["sun"],cars=o["mowers"],
                                   enemies=[[z["row"],z["type"],round(z["body_col"],2),z["health"]["body"]]
                                            for z in o["zombies"] if z["side"]=="hostile"])
                               for o in tail]
    return data


def materials(_):
    start = start_record()
    with PATH.open() as stream:
        result, = read_episodes(stream)
    check(result["outcome"]=="lost" and result["reason"]=="terminal","No natural loss")
    a, b = segment(PARENT/"game.jsonl"), segment(PATH,start)
    check(b["outcome"]=="lost","Missing native loss")
    data = dict(initialStrategy=archived(PARENT/"selection")[1],first=a,continued=b,
                link="同一局，first 第666步后四旗选卡前原档接续，continued 步号重新从1算，tick连续。"
                     "末段窗口敌人按[行,类型,身体中心列,本体血]记录。")
    if len(compact(data).encode())>300000:
        # Same reduction at every stage. Preserve every confirmed plan and action.
        for part in (a,b):
            for g in part["stages"]:
                for action in g["actions"]:
                    del action[10:]
                g["changes"] = [c for c in g["changes"] if "confirmed" in c]
        data["compression"]="全程省略开炮附加事件及未同时更新阶段计划的单步日志，保留战略复查。"
    return data


def publish(name,value):
    path = OUT/name
    raw = (value if isinstance(value,str) else compact(value)).encode()
    if path.exists():
        check(path.read_bytes()==raw,"Changed file: "+name)
    else:
        save(path,raw)


def reload_windows(start):
    """Intersect six reload → ready intervals, excluding any inherited open intervals."""
    from observe_mechanics import records
    sources = {int(p["id"].split("-")[-1]) for p in start["initial"]["plants"]
               if p["type"]=="cob_cannon"}
    busy, spans = set(), []
    for _, e in records(OUT/"native.jsonl"):
        if e["rule"]!="timing.cob" or e["event"] not in ("ready","reload"):
            continue
        key = e["source"]["plant"]
        if key not in sources:
            continue
        if e["event"]=="reload":
            busy.add(key)
            if busy==sources:
                since = e["tick"]
        elif key in busy:
            if busy==sources:
                spans.append([since,e["tick"]])
            busy.remove(key)
    return spans


def export():
    from decision_journal import generate
    from review_loadouts import collect, attach_research, render
    start = start_record()
    result = verify(PATH)
    publish("reload-windows.json",reload_windows(start))
    parent = read(PARENT/"ledger.json")
    data = archive(PATH,start=start,by_source=parent[-1]["by_source"])
    groups = stage_stats(PATH,limit=4000,history=restored(start))
    for key,value in dict(data, stages=groups).items():
        publish(key+".json",value)
    joint = {}
    for k, prefix in (("ledger",parent),("reviews",read(PARENT/"reviews.json"))):
        joint[k] = prefix + [dict(x,local_step=x["step"],step=x["global_step"]) for x in data[k]]
    check(len(parent)==OFFSET and len(joint["ledger"])==OFFSET+result["steps"],"Wrong length")
    for g in groups:
        item = data["ledger"][g["last"]-1]
        check(item["stage"]["income"]==g["received"] and item["stage"]["spent"]==sum(g["spent"].values())
              and item["available"]==g["end"], "Stage cash mismatch")
    publish("chain.json",dict(parent=RUN,parent_sha256=HASH,checkpoint=KEY,offset=OFFSET,
                              child=start["run_id"],child_sha256=digest(PATH.read_bytes()),
                              tick=start["initial"]["tick"],result=result))
    publish("timeline.html",timeline(joint).replace("046 ·","046 → 046A ·").replace(
        '<a href="review.html">打开真实棋盘回放',
        '<a href="../task046/review.html">前段 #1–666</a><a href="review.html">续段 #667 起（全局步减 666）'))
    if not (OUT/"review.html").exists():
        replay = collect(ROOT,(("Journal","task046a/game.jsonl"),))
        run, = replay["runs"]
        run.update(task="046A",journal=generate(PATH))
        check(run["sha256"]==run["journal"]["sha256"],"Journal mismatch")
        publish("review.html",render(attach_research(replay,OUT/"native.jsonl")))


if __name__=="__main__":
    if sys.argv[1:]==["export"]:
        export()
    else:
        run_study(OUT,{"review":PROMPTS["review"]+
                       "\n请回顾从开局到最终失守的战略演变、重要转折和失守过程。区分有证据的因果关系、推测和未知。"},materials)
