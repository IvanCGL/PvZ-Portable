"""Offline verification, static quotes and HTML for the independent generation batch."""
import argparse
from collections import Counter
import gzip
from itertools import combinations
import json
from pathlib import Path
import subprocess

import candidate_batch as batch
from candidate_batch import HERE, cf, encode, digest, check
from decision_journal import cells, incompatible

ARCHIVE = HERE/"diagnostics/candidates_042d.json.gz"
NOTES = HERE/"diagnostics/candidates_042d_notes.json"


def read(path):
    return json.loads(path.read_bytes())


def publish(folder, dest):
    nodes = read(folder/"nodes.json")
    runs = {}
    sessions = set()
    for key in batch.schedule():
        path = folder/key
        record = read(path/"result.json")
        session = record.pop("session_hash",None)
        if session:
            check(session not in sessions,"session reuse")
            sessions.add(session)
        check(not record["ok"] or session,"missing session")
        check((path/"input.txt").read_bytes()==batch.requests(nodes[key[:-2]])[key[-2]],"actual input")
        check((path/"schema.json").read_bytes()==encode(batch.schema()),"actual schema")
        check(read(path/"attempt.json")==dict(attempt=1),"attempt count")
        if record["ok"]:
            check(record.pop("diagnostics")["process"]["natural_exit_observed"],"unnatural exit")
        raw = path/"first_response.json"
        if raw.exists():
            record["raw"] = raw.read_bytes().decode()
        record.pop("output",None)
        runs[key] = record
    data = dict(nodes=nodes,manifest=read(folder/"manifest.json"),calls=runs)
    verify(data)
    cf.save(dest,gzip.compress(encode(data),mtime=0))


def verify(data):
    run, = json.loads(gzip.decompress(cf.REPLAY.read_bytes()))["runs"]
    baseline = {str(n["step"]):n["snapshot"] for n in json.loads(gzip.decompress(
        (HERE/"diagnostics/formation_042b.json.gz").read_bytes()))}
    nodes = data["nodes"]
    check(list(nodes)==list(map(str,batch.BOUNDARIES)) and batch.manifest(nodes)==data["manifest"],"manifest")
    for step,n in nodes.items():
        check(baseline[step]==n["snapshot"] and batch.history(run,int(step))==n["history"],"snapshot or history")
        for receipt,actual in zip(n["receipts"],[n["snapshot"]["public"]["mechanics"],n["enhanced"]]):
            check(json.loads("{"+receipt["fragment"][1:]+"}")["mechanics"]==actual,"knowledge")
    check(list(data["calls"])==batch.schedule(),"sample order")
    config = set()
    for key,r in data["calls"].items():
        config.add((r["cli"],r["model"],r["effort"],r["timeout"],r["retries"]))
        meta = data["manifest"]["payloads"][key[:-1]]
        check((r["input_sha256"],r["input_bytes"],r["extra_bytes"])==(meta["sha256"],meta["bytes"],meta["delta"])
              and r["schema_sha256"]==data["manifest"]["schema_sha256"],"input")
        if r["ok"]:
            raw = r["raw"].encode()
            check(digest(raw)==r["output_sha256"] and len(raw)==r["output_bytes"],"response")
            cf.validate(cf.cli.strict_json(r["raw"]),batch.schema())
    check(len(config)==1,"mixed configs")
    return run


def site(t):
    return [t["type"],t["row"],t["col"]]


def compare(option, quotes, plans, history):
    targets = option["targets"]
    for t,q in zip(targets,quotes):
        q["prior"] = [site(p) for p in plans if cells(site(t)) & cells(site(p))]
        q["past"] = [[kind,positions,len(events)] for kind,positions,events,_,_ in history["changes"]
                     if events and any(x in q["at"] for x in positions)]
    active = [(i+1,site(t)) for i,t in enumerate(targets)
              if t["intent"] not in ("DEFER","TEMPORARY","REMOVE","REBUILD_IF_LOST")]
    pairs = [[a,b] for (a,x),(b,y) in combinations(active,2) if incompatible(x,y)]
    return dict(quotes=quotes,check_pairs=pairs)


def analyze(data,run):
    inputs = cf.viewer_inputs([run])
    check(inputs["sha256"]==run["sha256"],"offers")
    for step,n in data["nodes"].items():
        i = int(step)
        n["plans"] = cf.reservations(i,n["snapshot"]["public"]["prior_plan"])
        options = []
        for key,r in data["calls"].items():
            if key[:-2]==step and r["ok"]:
                r["output"] = json.loads(r["raw"])
                options.extend(r["output"]["options"])
        targets = [t for option in options for t in option["targets"]]
        payload = dict(run=cf.public_prefix(i,run),inputs=dict(inputs,offers=inputs["offers"][:i+1]),targets=targets)
        quotes = json.loads(subprocess.check_output(["node",str(HERE/"candidate_costs.js")],input=encode(payload)))
        check(len(quotes)==len(targets),"quote count")
        cursor = 0
        for o in options:
            end = cursor+len(o["targets"])
            o.update(compare(o,quotes[cursor:end],n["plans"],n["history"]))
            cursor = end
    return data


def summarize(data,notes):
    """Human readings are independent of the protocol and never sent to generation."""
    groups = {}
    for key,r in data["calls"].items():
        g = groups.setdefault(key[:-1],Counter())
        if not r["ok"]:
            continue
        p = r["output"]
        n = notes[key]
        levels = n["levels"]
        check(len(levels)==len(p["options"]) and all(x in (None,0,1,2,3) for x in levels),"annotation")
        count = len(levels)
        choice = int(p["choice"])-1 if p["choice"].isdigit() else None
        selected = levels[choice] if choice is not None and choice<count else None
        check(all(1<=j<=count for j in n["structure"]),"structure index")
        g.update(valid=1,options=count,coordinates=sum(bool(o["targets"]) for o in p["options"]),
                 spatial=sum(x in (2,3) for x in levels),structure=int(bool(n["structure"])),
                 chosen_structure=int(choice is not None and choice+1 in n["structure"]),chosen_spatial=int(selected in (2,3)),
                 replace=int(n["replace"]),change=int(n["change"]),risk=int(n["risk"]),
                 errors=n["errors"], inconsistent=len(n.get("inconsistent",[])), unknown=sum(any(q["build"] is None for q in o["quotes"])
                                                for o in p["options"]),
                 replan=int(any(o["plan_relation"]=="REPLAN" for o in p["options"])),
                 **{"pref_"+p["choice"]:1})
    return groups


def render(data,notes,groups):
    template = (HERE/"pool_review.html.in").read_text()
    seeds = template[template.index("const seeds = "):template.index("const enemyNames=")]
    fields = "valid options coordinates spatial structure chosen_structure replace change risk errors inconsistent".split()
    stats = {g:[*(c[k] for k in fields), " / ".join(
        data["calls"][g+str(i)].get("output",{}).get("choice","—") for i in range(1,4))]
        for g,c in groups.items()}
    payload = dict(data,notes=notes,stats=stats,legend=batch.NOTE)
    return ((HERE/"candidate_review.html.in").read_text().replace("__SEEDS__",seeds)
            .replace("__DATA__",encode(payload).decode().replace("<","\\u003c")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=ARCHIVE)
    parser.add_argument("--publish",type=Path)
    parser.add_argument("--html",type=Path,default=Path("logs/task042d/candidates.html"))
    args = parser.parse_args()
    if args.publish:
        publish(args.publish,args.archive)
    data = json.loads(gzip.decompress(args.archive.read_bytes()))
    analyze(data,verify(data))
    notes = read(NOTES)
    groups = summarize(data,notes)
    for g,c in groups.items():
        print(g,dict(c))
    args.html.parent.mkdir(parents=True,exist_ok=True)
    args.html.write_text(render(data,notes,groups))


if __name__=="__main__":
    main()
