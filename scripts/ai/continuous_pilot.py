"""One fresh branch only. Selection/review use the same isolated pilot backend."""
import json
from pathlib import Path

from strategy_pilot import PROMPTS, selection
from strategic_discovery import ROOT, archived, check, compact, digest, run_study, save

OUT = ROOT / "task046"
BINARY = ROOT / "task043/build-release/pvz-portable"


def materials(label):
    if label == "selection":
        return selection()
    from pilot_record import public_record, steps
    path = OUT / "game.jsonl"
    reviews = [dict(step=m["index"], tick=d["before"]["tick"], strategy=json.loads(m["output"])["strategy"])
               for m,d,_ in steps(path) if m["input"].get("strategic_review")]
    return dict(initialStrategy=archived(OUT/"selection")[1], gameplay=public_record(path),
                strategicReviews=reviews)


def profile():
    from formation_review import make_profile
    from strategy_memo import GUIDANCE
    inputs, text, _ = archived(OUT/"selection")
    check(inputs == selection() and text.count("## 战略备忘录\n")==1, "Invalid selection")
    memo = text.split("## 战略备忘录\n")[1]
    check(bool(memo.strip()), "Missing memo")
    base = make_profile()
    guide = base["guide"].replace("只在原有四个计划字段中", "在四个计划字段中")+"\n"+GUIDANCE
    return dict(base, guide=guide, guide_sha256=digest(guide.encode()),
                initial_strategy_memo=memo, memo_sha256=digest(memo.encode()))


if __name__ == "__main__":
    run_study(OUT,PROMPTS,materials)
