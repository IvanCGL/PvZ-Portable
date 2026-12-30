"""Public-only whole-game review with a separate local evidence audit."""
import json
import sys
from hashlib import sha256

from journal_continuation import (GAME, OUT, OFFSET, PREVIOUS, previous, KEY, ROOT, equivalent,
                                  check, read, fingerprint, save)
from recovery_archive import (projection, read_episodes, PATH, PARENT, compact, PROMPTS, run_study,
                              archive, restored, stage_stats, verify, transport_summary, timeline)
from journal_contract import normalize
from pvz_ai.llm_backend import strict_json


def materials(_):
    with GAME.open() as stream:
        result, = read_episodes(stream)
    check((result["reason"],result["outcome"])==("terminal","lost"),"No native defeat")
    parent,_,old=previous()
    with GAME.open() as stream:
        start,call=json.loads(next(stream)),json.loads(next(stream))
    check(start["resumed_from"]["id"]==KEY,"Parent mismatch")
    equivalent(call["input"],old,start["episode_id"])
    data=projection(parent,(GAME,start,OFFSET))
    check(data["sections"][-1]["outcome"]=="lost" and len(compact(data).encode())<490000,
          "Verify size and final state")
    return data


def write(name,obj):
    path=OUT/name
    raw=(obj if isinstance(obj,str) else compact(obj)).encode()
    if path.exists():
        check(path.read_bytes()==raw,"File differs "+name)
    else:
        save(path,raw)


def diagnostics():
    records=[]
    attempts=[]
    with GAME.open() as f:
        for r in map(json.loads,f):
            if r["kind"]=="model_call":
                attempts.extend(r["transport"])
                d=r["journal_validation"]
                check(d["request"]==fingerprint(r["input"]) and d["step"]==OFFSET+r["index"]
                      and d["core_valid"]==(r["error"] is None)
                      and d["degraded"]==(d["core_valid"] and bool(d["issues"])),"Invalid journal evidence")
                if d["core_valid"]:
                    message,=d["messages"]
                    evidence=read(OUT/"responses"/message["file"])
                    if not evidence.get("withheld"):
                        raw=evidence["text"]
                        answer,issues=normalize(strict_json(raw))
                        check(sha256(raw.encode()).hexdigest()==message["sha256"]
                              and issues==d["issues"] and answer==json.loads(r["output"])
                              and fingerprint(r["output"])==d["normalized"],"Answer mismatch")
                records.append(dict(d,error=r["error"],attempts=len(r["transport"]),confirmed=False))
            if r["kind"]=="transition":
                check(records[-1]["step"]==r["observation"]["revision"],"Wrong transition")
                records[-1].update(confirmed=True,plan_commit=r["plan_resolution"]["committed"])
    with (OUT/"transport.jsonl").open() as stream:
        check(attempts==list(map(json.loads,stream)),"Attempt mismatch")
    return records


def export():
    from decision_journal import generate
    from review_loadouts import collect, render, attach_research
    result=verify(GAME)
    with GAME.open() as stream:
        start=json.loads(next(stream))
    data=archive(GAME,start=start,by_source=read(PREVIOUS.parent/"ledger.json")[-1]["by_source"])
    groups=stage_stats(GAME,limit=2000,history=restored(start))
    records=diagnostics()
    for d in records:
        if d["confirmed"]:
            d["version"]=data["ledger"][d["step"]-OFFSET-1]["version"]
    write("journal.jsonl","".join(compact(d)+"\n" for d in records))
    write("dispatch.json",transport_summary(GAME,OFFSET,0))
    for k,v in dict(data,stages=groups).items():
        write(k+".json",v)
    union={}
    for key in ("reviews","ledger"):
        name=key+".json"
        seq=read(PARENT/name)
        for part,offset,limit in ((read(PATH.parent/name),666,1025),
                                  (read(PREVIOUS.parent/name),1691,1390),(data[key],OFFSET,result["steps"])):
            seq.extend(dict(x,step=x["step"]+offset) for x in part if x["step"]<=limit)
        union[key]=seq
    check([x["step"] for x in union["ledger"]]==list(range(1,OFFSET+result["steps"]+1)),"Missing steps")
    write("chain.json",dict(parent=read(PREVIOUS.parent/"chain.json"),run=start["run_id"],
          game_sha256=sha256(GAME.read_bytes()).hexdigest(),boundary=read(OUT/"verified.json"),result=result))
    write("timeline.html",timeline(union).replace("046 ·","046 → R2 ·").replace(
        '<a href="review.html">打开真实棋盘回放',
        '<a href="../task046/review.html">#1–666</a><a href="../task046a/review.html">#667–1697（减666）</a>'
        '<a href="../task046a-r/review.html">#1698–3081（减1691）</a>'
        '<a href="review.html">#3082 起（减3081）'))
    if not (OUT/"review.html").exists():
        replay=collect(ROOT,(("Journal","task046a-r2/game.jsonl"),))
        run,=replay["runs"]
        run.update(task="046A-R2",journal=generate(GAME))
        check(run["sha256"]==run["journal"]["sha256"],"Journal mismatch")
        write("review.html",render(attach_research(replay,OUT/"native.jsonl")))


if __name__=="__main__":
    if sys.argv[1:]==["export"]:
        export()
    else:
        run_study(OUT,{"review":PROMPTS["review"]+
                       "\n请回顾从开局到最终失守的战略演变、重要转折和失守过程。区分有证据的因果关系、推测和未知。"},materials)
