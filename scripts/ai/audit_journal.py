"""Offline receipt replay, with separate explicit major-planning probes. No backend."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from knowledge.integration import assemble, freeze, size
from knowledge.spatial import planning_input
import journal_contract as contract


def records(path):
    with path.open() as stream:
        yield from map(json.loads, stream)


def audit(path):
    snapshots = json.loads(gzip.decompress(Path(__file__).with_name("diagnostics").joinpath(
        "formation_042b.json.gz").read_bytes()))
    nodes = {n["step"]+1: n["snapshot"] for n in snapshots}
    old = freeze(1600, "decision")
    new = freeze(1600, "decision", spatial=True)
    counts = [Counter(), Counter()]
    calls = total = journal_bytes = 0

    def compare(label, a, b):
        nonlocal total
        delta = b["bytes"] - a["bytes"]
        if label.startswith("live"):
            total += delta
        print(label, a["bytes"], b["bytes"], delta, "old", *a["selected"],
              "added", *sorted(set(b["selected"])-set(a["selected"])),
              "lost", {k:b["omitted"][k] for k in a["selected"] if k not in b["selected"]})
        assert set(new["spatial"]["facts"]) <= set(b["selected"]) and b["bytes"] <= 1600

    for r in records(path):
        if r["kind"] != "model_call":
            continue
        calls += 1
        i = r["input"]
        journal_bytes += size(contract.attach(i)["instructions"]) - size(i["instructions"])
        a = i["mechanics"]
        args = a["contexts"], a["before_bytes"], "formation_input_version" in i
        assert json.loads(json.dumps(assemble(old, *args))) == a
        assert i["prompt"].endswith(a["fragment"]+"\n}")
        b = assemble(new, *args)
        for counter, receipt in zip(counts, (a,b)):
            counter.update(receipt["selected"])
        if "selection" in a["scenes"]:
            compare(f"live {calls}", a,b)
        else:
            assert b["fragment"] == a["fragment"]
        if calls in nodes:
            snapshot = nodes.pop(calls)
            assert snapshot["reference"] == i["instructions"] and snapshot["public"] == json.loads(i["prompt"])
            alt = planning_input(i,new)
            assert json.loads(alt["prompt"])["state"] == snapshot["public"]["state"]
            compare(f"major {calls-1}", a,alt["mechanics"])
    assert not nodes
    print(calls, total, new["spatial"])
    for k in ("spawn.pool","spawn.rows","spawn.giant","movement.throw","movement.digger","timing.cob"):
        print(k, *(c[k] for c in counts))
    print("journal input total", journal_bytes, "prefix",size(contract.instructions()), "schema",size(',"journal":')+size(json.dumps(
        contract.schema(), ensure_ascii=False, separators=(",",":")))+size(',"journal"'))
    for relation, reason, cost, resume in [
            ("FOLLOW",None,None,None), ("ADAPT","先处理当前损伤，后续再继续建设。",None,None),
            ("DEVIATE","暂时占用预留位置以补足当前缺口。",None,"原定建设条件满足后恢复。"),
            ("REPLAN","原目标所需的连续空间已经不足。","需要拆除并重新投入阳光。",None)]:
        value = relation if not reason else dict(relation=relation,reason=reason,tradeoff=cost,
                                                 resume_when=resume,sites=[],watch=None,review=None)
        assert contract.valid(value)
        print(relation, size(',"journal":'+json.dumps(value, ensure_ascii=False, separators=(",",":"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    audit(parser.parse_args().trajectory)
