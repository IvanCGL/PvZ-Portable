"""Replay the unchanged historical stdin. Score recorded actions only after selection."""
import argparse
from collections import Counter, defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import mean, median

from knowledge.integration import compact, freeze, inject, replay, size
from read_trajectory import preview_at


def rebuild(path):
    profiles = {v: freeze(version=v) for v in ("legacy", "decision")}
    with path.open() as stream:
        for row in map(json.loads, stream):
            kind = row["kind"]
            if kind == "episode_start":
                state, events, previous, preview = row["initial"], (), None, None
            elif kind == "model_call":
                base = row["input"]
                if "mechanics" in base or row["attempt"] != 1:
                    raise ValueError("Expected unaugmented calls without retries")
                preview = preview_at(state, preview)
                assert preview == row["seen_preview"]
                receipts = {}
                for version, profile in profiles.items():
                    args = state, events, preview, row["legal_actions"], previous
                    result = inject(base, profile, *args)
                    assert replay(result, profile, *args)
                    receipt = result["mechanics"]
                    assert receipt["after_bytes"] == size(result["instructions"] + "\n\n" + result["prompt"])
                    assert receipt["bytes"] <= profile["budget"]
                    receipts[version] = receipt
                ready = {p["id"] for p in state["plants"] if p["state"] == "cobcannon_ready"}
                prior = {p["id"] for p in previous[0]["plants"] if p["state"] == "cobcannon_ready"} if previous else set()
                yield dict(index=row["index"], stage=state["survival_stage"],
                           became_ready=bool(ready - prior),
                           arming=any(p["state"] == "cobcannon_arming" for p in state["plants"]),
                           episode=[row["run_id"], row["episode_id"]], **receipts)
            elif kind == "transition":
                previous = state, row["plan_resolution"]["committed"]
                state, events = row["observation"], row["events"]


def score(path, records):
    # Second pass, deliberately separate from retrieval.
    actions = defaultdict(list)
    with path.open() as stream:
        for row in map(json.loads, stream):
            if row["kind"] != "decision":
                continue
            a, state = row["action"], row["before"]
            key = row["run_id"], row["episode_id"], row["index"]
            if a["type"] == "plant":
                p = state["seed_packets"][a["slot"]]
                name = p["imitates"] or p["seed"]
                if a["row"] in (2, 3):
                    actions[key].append(("water", "spawn.pool"))
                if name in ("kernel_pult", "cob_cannon"):
                    actions[key].append((name, "build.cob"))
                    actions[key].append(("cob_price", "economy.price"))
                if name == "sunflower":
                    actions[key].append(("income", "economy.break_even"))
                if name == "umbrella_leaf":
                    actions[key].append(("umbrella", "interaction.umbrella"))
            if a["type"] == "fire_cob":
                actions[key].append(("fire", "timing.cob"))
            if a["type"] == "shovel":
                actions[key].append(("shovel", "economy.shovel"))
    for i, r in enumerate(records):
        r["evaluation"] = actions[(*r["episode"], r["index"])]


def summarize(records, version):
    sizes, raw = [], []
    counts, omitted, repeats, scenes = Counter(), Counter(), Counter(), Counter()
    groups, group_bytes, rules = Counter(), Counter(), Counter()
    scene_mix, coverage = defaultdict(Counter), defaultdict(Counter)
    prior, plan, last = set(), set(), set()
    # Compute later availability only after freezing every input.
    later = [set() for _ in records]
    for i in range(len(records) - 2, -1, -1):
        a, b = records[i:i+2]
        if (a["episode"], a["stage"]) == (b["episode"], b["stage"]):
            later[i] = later[i+1].union(b[version]["selected"])
    segment = None
    cannon = defaultdict(Counter)
    exact_repeat = 0
    last_fragment = ""
    for i, r in enumerate(records):
        report = r[version]
        boundary = r["episode"], r["stage"]
        if segment != boundary:
            prior, plan, last = set(), set(), set()
            segment = boundary
            last_fragment = ""
        if report["fragment"] and last_fragment == report["fragment"]:
            exact_repeat += 1
        last_fragment = report["fragment"]
        modes = r["decision"]["scenes"]
        c = r["decision"]["contexts"][0]
        for label, condition in (("became_ready", r["became_ready"]), ("arming", r["arming"]),
                                 ("arming_without_fire", r["arming"] and not c["fire"]),
                                 ("can_fire", c["fire"]), ("post_fire", "cob_fired" in c["events"])):
            if condition:
                cannon[label]["calls"] += 1
                cannon[label]["supplied"] += "timing.cob" in report["selected"]
        scenes.update(modes)
        counts.update(c["phase"] for c in report["contexts"])
        sizes.append(report["bytes"])
        raw.append(report["before_bytes"])
        omitted.update(report["omitted_budget"])
        facts = json.loads(report["fragment"].split(":", 1)[1])["facts"] if report["fragment"] else {}
        assert sorted(facts) == sorted(report["selected"])
        repeats.update(last & facts.keys())
        for key, text in facts.items():
            rules[key] += 1
            for group in (key.split(".")[0], report.get("used", {}).get(key, "unclassified")):
                groups[group] += 1
                group_bytes[group] += size(compact({key: text})) - 2
                for mode in modes:
                    scene_mix[mode][group] += 1
        after = records[i+1] if i+1 < len(records) and records[i+1]["episode"] == r["episode"] else None
        following = after[version]["selected"] if after else []
        for label, key in r["evaluation"]:
            available = coverage[label]
            available["n"] += 1
            available["prior_plan"] += key in plan
            available["prior_stage_calls"] += key in prior
            available["next"] += key in following
            status = ("current" if key in facts else "earlier_only" if key in prior else
                      "later_only" if key in later[i] else "absent")
            available[status] += 1
        prior.update(facts)
        if set(modes) & {"initial", "selection", "stage"}:
            plan.update(facts)
        last = set(facts)
    ordered = sorted(sizes)
    return dict(n=len(records), raw_mean=mean(raw), mean=mean(sizes), median=median(sizes),
                p90=ordered[ceil(len(sizes)*.9)-1], p95=ordered[ceil(len(sizes)*.95)-1], maximum=max(sizes),
                empty=sizes.count(0), cannon=cannon, exact_repeat=exact_repeat, scenes=scenes, phases=counts, by_scene=scene_mix, rules=rules,
                groups={k: [n, round(group_bytes[k]/n, 1)] for k, n in groups.items()},
                omissions=omitted, repeated=repeats, coverage=coverage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if Path(__file__).resolve().parents[2] / "logs" not in args.out.resolve().parents:
        parser.error("use a new directory under logs/")
    rows = list(rebuild(args.path))
    score(args.path, rows)
    summary = {v: summarize(rows, v) for v in ("legacy", "decision")}
    args.out.mkdir(parents=True)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    with (args.out / "receipts.jsonl").open("x") as out:
        for row in rows:
            print(compact(row), file=out)
