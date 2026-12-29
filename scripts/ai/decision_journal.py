"""Derive a compact research index from validated public trajectories. Never called by a policy."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from read_trajectory import check, read_episodes, seed_action
from spatial_inputs import mechanics
from summarize_survival import combat_changes

PLANTS = mechanics()["plants"]
ALIASES = {"冬瓜": "winter_melon", "冰西瓜": "winter_melon", "香蒲": "cattail", "保护伞": "umbrella_leaf",
           "伞叶": "umbrella_leaf", "炮": "cob_cannon", "玉米炮": "cob_cannon", "双子向日葵": "twin_sunflower"}
ROWS = {"陆路": (0, 1, 4, 5), "水路": (2, 3), "各行": range(6), "六行": range(6)}
# Conservative grammar for affirmative, explicit placement clauses in target_lineup only.
AREA = r"(陆路|水路|各行|六行)(?:各行|两行)?([0-8](?:、[0-8])*)列"
CLAUSE = re.compile(r"(?:保留|逐步在)?"+AREA+r"(?:和"+AREA+r")?(?:预留|保留|建|留作|各建|逐步升级|逐步补齐|增建)?"
                    r"(?:一株|一门|各一|两门|双|四)?([a-z_]+|冰西瓜|冬瓜|香蒲|保护伞|伞叶|玉米炮|炮|双子向日葵)(?:位置)?$")


def sites(plan, declared=()):
    if not plan:
        return []
    result = []
    for p in declared:
        if p["type"] != "imitater" and p["type"] in PLANTS and (p["type"] != "cob_cannon" or p["col"] < 8):
            result.append([p["type"], p["row"], p["col"]])
    if declared:
        return result
    for clause in re.split("[，。；]", plan["target_lineup"]):
        match = CLAUSE.fullmatch(clause.strip())
        if not match:
            continue
        name = match[5]
        seed = ALIASES.get(name, name)
        if seed not in PLANTS or seed == "imitater":
            continue
        for area, columns in (match.group(1, 2), match.group(3, 4)):
            if not area:
                continue
            cols = list(map(int, columns.split("、")))
            if seed == "cob_cannon":
                if len(cols) != 2 or cols[1] != cols[0]+1:
                    continue
                cols = cols[:1]
            result.extend([seed, r, c] for r in ROWS[area] for c in cols)
    return result


def layer(seed):
    if seed in ("lily_pad", "flower_pot"):
        return "base"
    return {"pumpkin": "armor", "coffee_bean": "overlay"}.get(seed, "main")


def cells(site):
    t, r, c = site
    return {(r, c+d) for d in range(2 if t == "cob_cannon" else 1)}


def incompatible(a, b):
    if a == b or not cells(a) & cells(b):
        return False
    t, u = a[0], b[0]
    if PLANTS[t][1] == u or PLANTS[u][1] == t:
        return False
    if layer(t) == layer(u):
        return True
    pair = {t, u}
    return (pair == {"pumpkin", "cob_cannon"} or
            bool(pair & {"flower_pot", "lily_pad"} and pair & {"spikeweed", "spikerock", "tangle_kelp", "sea_shroom"}))


def site_of(event):
    if event["type"] in ("planted", "shoveled"):
        return [event.get("imitates") or event["seed"], event["row"], event["col"]]


def overlaps(old, action):
    if not action or action[0] not in PLANTS:
        return []
    return [p for p in old if cells(p) & cells(action)]


def evidence(rule, obs, initial_ids):
    if not rule:
        return None
    if re.fullmatch(r"sun>=[0-9]+", rule):
        amount = sum(obs["sun"].values())
        if amount >= int(rule[5:]):
            return {"sun": amount}
    if rule.startswith("seen:"):
        for z in obs["zombies"]:
            if z["type"] == rule[5:] and z["side"] == "hostile":
                return {"enemy": z["id"]}
    if rule.startswith("gone:") and rule[5:] in initial_ids and not any(p["id"] == rule[5:] for p in obs["plants"]):
        return {"absent": rule[5:]}
    return None


def declaration(row):
    if row["error"]:
        return None, None
    out = json.loads(row["output"])
    j = out.get("journal")
    if j == "FOLLOW":
        j = dict(relation=j)
    return j, out


def track(trail, entry, obs, action, new):
    """Maintain separate episodes of deviation, without treating every plan edit as resolution."""
    j = entry["declared"] or {}
    changed = "target_lineup" in entry["changed"] or "sites" in entry["changed"]
    for d in trail:
        if d["status"] != "OPEN":
            continue
        target = d["goal"]
        if overlaps([target], action):
            d["related"].append(entry["step"])
        if any([p["type"], p["row"], p["col"]] == target and p.get("working")
               for p in obs["plants"]):
            d["status"] = "RESTORED"
        elif changed and j.get("relation") == "REPLAN" and (
                not new["plan"] or (target not in new["sites"] and
                any(incompatible(target, p) for p in new["sites"]))):
            d["status"] = "REVISED"
        if d["status"] != "OPEN":
            d["end"] = entry["step"]
    if j.get("relation") == "DEVIATE":
        for goal in entry["conflicts"] or [None]:
            trail.append(dict(start=entry["step"], version=entry["before"], goal=goal, temporary=action,
                              reason=j.get("reason"), resume_when=j.get("resume_when"),
                              status="OPEN" if goal else "UNKNOWN", related=[]))


def watch(log, entry, after, current):
    j = entry["declared"] or {}
    step = entry["step"]
    if current and j.get("review"):
        current["reviews"].append(dict(step=step, decision=j["review"]))
        entry["review"] = current["start"]
    if entry["committed"]:
        new = log["versions"][entry["after"]]
        text = (new["plan"] or {}).get("rethink_if")
        if not text or not current or text != current["text"] or (j.get("watch") and j["watch"] != current["rule"]):
            if current:
                current["until"] = step
            current = None
            if text:
                current = dict(start=step, version=entry["after"], text=text, rule=j.get("watch"),
                               state="UNKNOWN", reviews=[], ids=[p["id"] for p in after["plants"]])
                log["conditions"].append(current)
        new["condition"] = current["start"] if current else None
    return current


def index(rows, *, keep_ids=False):
    """One staged episode, after read_episodes validation. Version and audit step IDs follow the confirmed chain."""
    log = dict(versions=[], entries=[], deviations=[], conditions=[])
    offset = 0
    versions = log["versions"]
    current = pending = None
    for line, row in enumerate(rows, 1):
        kind = row["kind"]
        if kind == "episode_start":
            check(not versions and "run" not in log, "Expected a single episode")
            obs = row["initial"]
            if row.get("agent_memory"):
                from agent_memory import audit_seed
                seed, offset = audit_seed(row["agent_memory"], obs)
                log.update(seed, offset=offset, parent=row["agent_memory"]["data"].get("checkpoint"))
                if row.get("resumed_from"):
                    manifest = row["resumed_from"]["manifest"]
                    log["ancestors"] = manifest["history"] + [dict(id=log["parent"],
                        run_id=manifest["run_id"], spent=manifest["spent"])]
                versions = log["versions"]
                current = next((c for c in log["conditions"] if "until" not in c), None)
            log.update(run=row["run_id"], episode=row["episode_id"], contract=row["config"].get("journal"))
        elif kind == "model_call":
            check("plan_stage" in row, "Expected staged calls")
            plan = row["plan_before"]
            if not versions or versions[-1]["plan"] != plan:
                versions.append(dict(step=None, stage=row["plan_stage"], plan=plan, sites=sites(plan), condition=None))
                current = None
            j, out = declaration(row)
            proposed = None
            if out:
                proposed = (seed_action(obs, out["seeds"]) if "seeds" in out
                            else row["legal_actions"][out["choice"]])
            v = len(versions)-1
            entry = dict(call=row["call"], line=line, before=v, after=v, tick=obs["tick"], revision=obs["revision"],
                         stage=obs["survival_stage"], flags=obs["wave"]["flags_completed"], declared=j,
                         proposed=proposed, status=row["error"] or "UNCONFIRMED", committed=False,
                         knowledge=row["input"].get("mechanics", {}).get("selected", []))
            log["entries"].append(entry)
            update = row["plan_proposed"]
            if update is not None:
                entry["pending_plan"] = update
            pending = None
        elif kind == "decision":
            pending = row["action"]
        elif kind == "transition":
            after, resolution, step = row["observation"], row["plan_resolution"], offset + row["index"]
            if offset:
                entry["local_step"] = row["index"]
            check(pending == entry["proposed"] and resolution["call"] == entry["call"], "action linkage")
            old = versions[-1]
            entry.update(step=step, end_tick=after["tick"], end_revision=after["revision"], events=row["events"],
                         funds=[sum(x["sun"].values()) for x in (obs, after)], operation=resolution["operation"],
                         changed=[], conflicts=[], overlaps=[], paid=0, stop=row["stop_reason"])
            if current and current["state"] == "UNKNOWN":
                proof = evidence(current["rule"], after, current["ids"])
                if proof:
                    current.update(state="MET", evidence=proof, observed=step)
                    entry["trigger"] = current["start"]
            if resolution["cancelled"]:
                entry["status"] = "CANCELLED"
                obs = after
                continue
            entry.update(status="CONFIRMED", actual=pending)
            event = next((e for e in row["events"] if e["type"] in ("planted", "shoveled")), None)
            action = site_of(event) if event else None
            if event:
                entry.update(site=action, paid=event.get("cost_sun", 0), overlaps=overlaps(old["sites"], action))
                entry["conflicts"] = [p for p in entry["overlaps"] if
                                      (action == p if event["type"] == "shoveled" else incompatible(action, p))]
                entry["space_check"] = ("conflict" if entry["conflicts"] else
                                        "compatible" if entry["overlaps"] else "not_evaluable")
                if entry["conflicts"] and (entry["declared"] or {}).get("relation") == "FOLLOW":
                    entry["mismatch"] = True
            lost, _, _ = combat_changes(obs, after, pending)
            if lost:
                entry["departures"] = [[p["type"], p["row"], p["col"], p["id"]] for p in lost]
            if resolution["committed"]:
                plan = update if isinstance(update, dict) else None
                previous = old["plan"] or {}
                fields = [k for k in set(previous) | set(plan or {}) if previous.get(k) != (plan or {}).get(k)]
                explicit = (entry["declared"] or {}).get("sites")
                anchors = old["sites"] if not explicit and "target_lineup" not in fields else sites(plan, explicit or [])
                if old["sites"] != anchors:
                    fields.append("sites")
                entry.update(after=len(versions), committed=True, changed=sorted(fields))
                entry.pop("pending_plan")
                versions.append(dict(step=step, stage=resolution["stage"] if plan else None, plan=plan, sites=anchors))
            track(log["deviations"], entry, after, action, versions[-1])
            current = watch(log, entry, after, current)
            obs = after
        elif kind == "episode_end":
            log["end"] = row["result"]["reason"]
    if not keep_ids:
        for c in log["conditions"]:
            c.pop("ids", None)
    return log


def generate(path):
    def verified_lines(digest):
        with path.open("rb") as stream:
            for raw in stream:
                digest.update(raw)
                yield raw.decode("utf-8")

    original, digest = sha256(), sha256()
    result, = read_episodes(verified_lines(original))
    log = index(map(json.loads, verified_lines(digest)))
    check(original.digest() == digest.digest(), "Trajectory changed during indexing")
    check(result["model_calls"] == len(log["entries"]), "call count")
    return dict(log, sha256=digest.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    journal = generate(args.trajectory)
    raw = json.dumps(journal, ensure_ascii=False, separators=(",", ":")).encode()
    with args.output.open("xb") as dest:
        dest.write(gzip.compress(raw, mtime=0))
    print(len(raw), len(journal["entries"]), len(journal["versions"]), len(journal["conditions"]))
