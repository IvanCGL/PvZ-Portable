"""Audit one replay chain. Loss review uses public projections only."""
import json
import sys
from hashlib import sha256
from collections import Counter

from continuation_archive import (PARENT, PATH, read, restored, segment, compact, PROMPTS,
                                  run_study, archived, start_record)
from continuous_archive import verify, archive, timeline
from pilot_record import stage_stats
from recover_continuous import (OUT, ROOT, OFFSET, REPLAY, check, save, prefix, equivalent,
                                KEY, read_episodes)

GAME = OUT/"game.jsonl"


def chain():
    parent, original = prefix()
    start_record()
    with GAME.open() as f:
        first = json.loads(next(f))
        check(first["resumed_from"]["id"]==KEY and first["resumed_from"]["manifest"]["run_id"]==parent["run_id"],
              "Wrong parent")
        rows = [json.loads(next(f)) for _ in original]
    for old,new in zip(original,rows):
        check(old["kind"]==new["kind"] and old["index"]==new["index"]+1025,"Replay order")
        if old["kind"]=="model_call":
            equivalent(new["input"],old,new["episode_id"])
            if old["output"]:
                check(old["output"]==new["output"],"Different historical answer")
            else:
                check(new["wire_input"]==old["input"],"Pending request changed")
    with GAME.open() as f:
        result, = read_episodes(f)
    return first,result


def projection(first, continuation=None):
    sections=[]
    sources=[(PARENT/"game.jsonl",None,0),(PATH,start_record(),666),(GAME,first,OFFSET)]
    if continuation:
        sources.append(continuation)
    for path,start,offset in sources:
        part = segment(path,start)
        part["stepOffset"] = offset
        if path!=sources[-1][0]:
            part.pop("finalWindow",None)
        if path==PATH:
            part["stages"] = [g for g in part["stages"] if g["end"]<=1025]
            part["strategicReviews"] = [r for r in part["strategicReviews"] if r["step"]<=1025]
            part["outcome"]="seed_selection"
        for stage in part["stages"]:
            stage["received"] = sum(w[5] for w in stage["waves"])
            stage["paid"] = sum(w[6] for w in stage["waves"])
            for action in stage["actions"]:
                del action[10:]
        sections.append(part)
    data = dict(initialStrategy=archived(PARENT/"selection")[1],sections=sections,
                link="同一局按时间接续。各段步号加stepOffset为全局步，tick连续。四旗和十二旗选卡前交接。"
                     "第三段头六步为原有效行动的核验重放，只出现一次。省略开炮附加事件。"
                     "末段窗口敌人为[行,类型,身体中心列,本体血]。")
    if continuation:
        data["link"]+="第四段从二十二旗选卡前存档直接接续。"
    if len(compact(data).encode())>300000:
        for part in sections:
            for g in part["stages"]:
                g["changes"] = [c for c in g["changes"] if "confirmed" in c]
        data["compression"]="全程省略没有更新阶段计划的单步日志，保留战略复查。"
    if len(compact(data).encode())>380000:
        for part in sections:
            for g in part["stages"]:
                for a in g["actions"]:
                    del a[9:]
        data["compression"]+="省略每动作六路最近敌人列，保留各波聚合。"
    return data


def materials(_):
    first,result=chain()
    check((result["reason"],result["outcome"])==("terminal","lost"),"Not a natural loss")
    data=projection(first)
    check(data["sections"][-1]["outcome"]=="lost" and len(compact(data).encode())<490000,"Check input size")
    return data


def write(name,obj):
    raw = (obj if isinstance(obj,str) else compact(obj)).encode()
    path=OUT/name
    if path.exists():
        check(path.read_bytes()==raw,"Derived data changed "+name)
    else:
        save(path,raw)


def transport_summary(game=GAME,offset=OFFSET,replay=REPLAY):
    """Join pre-dispatch receipts to actual dispatch and confirmation evidence."""
    facts = []
    usage = Counter()
    unknown = 0
    with game.open() as stream:
        for row in map(json.loads,stream):
            if row.get("index",0)<=replay:
                continue
            if row["kind"]=="model_call":
                for a in row["transport"]:
                    if a["usage"] is None:
                        unknown += 1
                    else:
                        usage.update(a["usage"])
                    facts.append(dict(logical=a["logical_decision_id"], attempt=a["transport_attempt"],
                                      status=a["error"] or row["error"] or "unconfirmed",
                                      received=a["received_response"], confirmed=False))
            elif row["kind"]=="transition":
                check(facts[-1]["logical"]==offset+row["index"] and
                      facts[-1]["status"]=="unconfirmed","Invalid dispatch")
                facts[-1].update(status="confirmed", confirmed=True,tick=row["observation"]["tick"])
    return dict(attempts=facts, known_usage=dict(usage), unknown_usage=unknown,
                statuses=dict(Counter(a["status"] for a in facts)))


def export():
    from decision_journal import generate
    from review_loadouts import collect, render, attach_research
    first,result=chain()
    check(verify(GAME)==result,"Result mismatch")
    parent=read(PATH.parent/"ledger.json")
    data=archive(GAME,start=first,by_source=parent[1024]["by_source"])
    stages=stage_stats(GAME,limit=4000,history=restored(first))
    check(data["ledger"][5]["total"]==parent[-1]["total"],"Replay cash mismatch")
    for k,v in dict(data,stages=stages).items():
        write(k+".json",v)
    union={}
    for k in ("reviews","ledger"):
        union[k]=read(PARENT/(k+".json"))
        for seq,offset,limit in ((read(PATH.parent/(k+".json")),666,1025),(data[k],OFFSET,result["steps"])):
            union[k].extend(dict(x,step=x["step"]+offset) for x in seq if x["step"]<=limit)
    check(len(union["ledger"])==OFFSET+result["steps"],"Duplicate steps")
    with GAME.open() as f:
        attempts=[x for row in map(json.loads,f) if row["kind"]=="model_call" for x in row["transport"]]
    with (OUT/"transport.jsonl").open() as f:
        check(attempts==list(map(json.loads,f)),"Diagnostic mismatch")
    write("dispatch.json",transport_summary())
    write("chain.json",dict(parent=read(PATH.parent/"chain.json"),run=first["run_id"],
          game_sha256=sha256(GAME.read_bytes()).hexdigest(),boundary=read(OUT/"verified.json"),
          new_actions=result["steps"]-REPLAY,new_ticks=result["ticks"]-1408,
          physical=attempts[-1]["physical_count"],offset=OFFSET))
    write("timeline.html",timeline(union).replace("046 ·","046 → 046A → R ·").replace(
        '<a href="review.html">打开真实棋盘回放',
        '<a href="../task046/review.html">#1–666</a><a href="../task046a/review.html">#667–1697（减666）</a>'
        '<a href="review.html">#1698 起（减1691，头六步重放）'))
    if not (OUT/"review.html").exists():
        replay=collect(ROOT,(("Journal","task046a-r/game.jsonl"),))
        run,=replay["runs"]
        run.update(task="046A-R · 前六步为重放",journal=generate(GAME))
        check(run["sha256"]==run["journal"]["sha256"],"Journal mismatch")
        write("review.html",render(attach_research(replay,OUT/"native.jsonl")))


if __name__=="__main__":
    if sys.argv[1:]==["export"]:
        export()
    else:
        run_study(OUT,{"review":PROMPTS["review"]+
                       "\n请回顾从开局到最终失守的战略演变、重要转折和失守过程。区分有证据的因果关系、推测和未知。"},materials)
