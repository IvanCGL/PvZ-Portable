"""One independent retrospective over public evidence. Offline unless --send is explicit."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from decision_journal import index
from knowledge.integration import freeze, review_contexts
from retrospective import overview, prepare, submit, compact
from summarize_survival import combat_changes


def windows(path):
    # Same endpoint change ordering as Task041, independent of species and coordinates.
    by_stage = defaultdict(list)
    with path.open() as stream:
        for r in map(json.loads,stream):
            if r["kind"]=="decision":
                before,action = r["before"],r["action"]
            if r["kind"]=="transition":
                after = r["observation"]
                lost,hurt,mowers = combat_changes(before,after,action)
                score = len(mowers),len(lost),len(hurt),abs(before["sun"]["balance"]-after["sun"]["balance"])
                by_stage[before["survival_stage"]].append((score,r["index"]))
    chosen = []
    for items in by_stage.values():
        for score,i in sorted(items,reverse=True):
            if all(abs(i-j)>8 for j in chosen):
                chosen.append(i)
                break
    for score,i in sorted(sum(by_stage.values(),[]),reverse=True):
        if len(chosen)>=8:
            break
        if all(abs(i-j)>8 for j in chosen):
            chosen.append(i)
    return [(max(1,i-1),i) for i in sorted(chosen)]


def sample(seq,limit):
    if len(seq)<=limit:
        return seq
    return [seq[round(i*(len(seq)-1)/(limit-1))] for i in range(limit)]


def journal(path):
    with path.open() as stream:
        log = index(map(json.loads,stream))
    entries = []
    for e in log["entries"]:
        j = e.get("declared") or {}
        if e["status"]!="CONFIRMED":
            continue
        if (e["committed"] and "target_lineup" in e["changed"] or j.get("relation") not in (None,"FOLLOW")
                or j.get("review") or j.get("reason")):
            decl = {k:v for k,v in j.items() if v and k!="sites"}
            entry = [e["step"],e["before"],e["after"],e["actual"]["type"],decl]
            if "target_lineup" in e["changed"]:
                plan = log["versions"][e["after"]]["plan"] or {}
                entry += [plan.get("target_lineup"),plan.get("rethink_if")]
            entries.append(entry)
    result = dict(note="仅列已确认操作。entries 为[步,旧版,新版,动作,当时声明,仅阵型文本变化附新目标及复查条件]。"
                  "抽取有声明变化、原因、复查或阵型变化的步骤。conditions 与 deviations 分别为条件与暂离记录。"
                  "过长时各项按时间等距取样。未声明或未采样不能推定动机。证据达标不代表模型已复查。"
                  "请结合实际行动与后果，自主核对原计划、声明和后续处理。",
                  totals=[len(entries),len(log["conditions"]),len(log["deviations"])])
    if log.get("offset"):
        result["note"] += f"日志为全链步号，本段局部步号需加 {log['offset']} 才能对照。"
    for key,records,cap in zip(("entries","conditions","deviations"),(entries,log["conditions"],log["deviations"]),(24000,9000,6000)):
        limit = len(records)
        while limit>2 and len(compact(sample(records,limit)).encode())>cap:
            limit -= 1
        result[key] = sample(records,limit)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("path",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--send",action="store_true")
    args = parser.parse_args()
    chosen = windows(args.path)
    data = overview(args.path,chosen)
    data["decision_journal"] = journal(args.path)
    knowledge = freeze(1600,"decision"),review_contexts(args.path,chosen,"decision")
    request = prepare(data,args.out,180,args.send,knowledge)
    print(chosen,len(request[1]),flush=True)
    if args.send:
        submit(args.out,*request)


if __name__=="__main__":
    main()
