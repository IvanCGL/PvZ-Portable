"""Offline evidence extraction. Never imported by the runner or prompt builder."""
import argparse
from collections import Counter
import json
from pathlib import Path

from knowledge import Knowledge


def records(path):
    with path.open("rb") as stream:
        for line, raw in enumerate(stream, 1):
            try:
                row = json.loads(raw)
            except (ValueError, UnicodeError):
                row = None
            yield line, row if isinstance(row, dict) else {}


def snapshots(path, errors):
    pending = None
    for line, row in records(path):
        kind = row.get("kind")
        key = row.get("run_id"), row.get("episode_id"), row.get("index")
        if not kind:
            errors.append([line, "invalid record"])
        if kind == "decision":
            if pending:
                errors.append([pending[0], "missing transition"])
            pending = line, key, row
        if kind != "transition":
            continue
        if not pending or pending[1] != key:
            errors.append([line, "missing decision"])
            continue
        start, _, decision = pending
        pending = None
        a, b = decision["before"], row["observation"]
        base = dict(run=key[0], episode=key[1], index=key[2], lines=[start, line],
                    tick=b["tick"], since=a["tick"], action=decision["action"],
                    verdict="insufficient", alternatives=["间隔内单次作用", "多次作用或状态自然转移"])
        for event in row.get("events", []):
            if event["type"] in ("cob_fired", "cob_cancelled"):
                yield dict(base, event=event["type"], rule="timing.cob", public=event, types=["cob_cannon"])
        threats = {z["type"] for o in (a, b) for z in o["zombies"]}
        winter = any(p["type"] == "winter_melon" for o in (a, b) for p in o["plants"])
        for group in ("zombies", "plants"):
            after = {item["id"]: item for item in b[group]}
            for old in a[group]:
                new = after.get(old["id"])
                name = old["type"]
                sample = dict(base, before=old, after=new, types=[name])
                if group == "zombies":
                    if not new:
                        continue
                    if old.get("health") != new.get("health"):
                        yield dict(sample, event="health", rule="attack.winter" if winter else "snapshot")
                    if any(old.get(x) != new.get(x) for x in ("chilled", "frozen")):
                        yield dict(sample, event="temperature", rule="interaction.chill")
                    if any(old.get(x) != new.get(x) for x in ("state", "space", "facing", "eating")):
                        rule = {"bungee": "movement.bungee", "catapult": "attack.ball",
                                "zamboni": "attack.drive"}.get(name, "snapshot")
                        yield dict(sample, event="behavior", rule=rule)
                    continue
                if not new or new.get("hp") != old.get("hp") or old.get("working") and not new.get("working"):
                    event = "disappeared" if not new else "plant_change"
                    candidates = set()
                    if threats & {"zamboni", "catapult"}:
                        candidates.add("attack.drive")
                    if "catapult" in threats:
                        candidates.add("attack.ball")
                    if "bungee" in threats or old.get("bungee_state", "none") != "none":
                        candidates.add("movement.bungee")
                    for rule in sorted(candidates or {"snapshot"}):
                        yield dict(sample, event=event, rule=rule)
                if new and old.get("bungee_state") != new.get("bungee_state"):
                    yield dict(sample, event="grab_change", rule="movement.bungee")
                if new and name == "cob_cannon" and old["state"] != new["state"] == "cobcannon_ready":
                    yield dict(sample, event="ready", rule="timing.cob")
    if pending:
        errors.append([pending[0], "missing transition"])


def integrity(path, errors):
    headers = []
    ended = False
    seq = tick = 0
    for line, row in records(path):
        if ended or row.get("seq") != seq + 1 or not isinstance(row.get("tick"), int) or not isinstance(row.get("event"), str):
            errors.append([line, "sequence gap or invalid record"])
        seq = row.get("seq") if type(row.get("seq")) is int else seq
        if row.get("event") == "begin":
            headers.append(row)
            tick = 0
            if row.get("observer") != "native-v1" or not all(row.get(k) for k in ("run", "episode", "pid", "build", "kb")):
                errors.append([line, "unknown or incomplete header"])
        if not headers or row.get("episode") != headers[-1].get("episode") or type(row.get("tick")) is not int or row["tick"] < tick:
            errors.append([line, "episode or tick discontinuity"])
        tick = row.get("tick") if type(row.get("tick")) is int else 0
        if row.get("event") == "end":
            ended = True
            if row.get("lost") != 0:
                errors.append([line, "lost events", row.get("lost")])
    if not headers:
        errors.append([None, "missing begin"])
    if not ended:
        errors.append([None, "missing end"])
    return headers


def compare_door(hit, after, values):
    before = hit["target"]
    if (before["type"] != 6 or before["dead"] or before["state"] or before["friendly"]
            or before["helmet"] or before["flying"] or before["shield"] <= 0 or before["ice"]):
        return "insufficient"
    total = values["splash"] * hit["others"]
    amount = values["primary"] if hit["primary"] else values["splash"]
    if not hit["primary"] and total > values["splash_threshold"]:
        amount = max(1, values["primary"] * values["splash_threshold"] // (3 * total))
    if before["body"] <= amount:
        return "insufficient"
    expected = (values["flags"], amount, max(0, before["shield"] - amount),
                before["body"] - amount, max(values["chill_ticks"], before["chill"]))
    actual = hit["flags"], hit["amount"], after["shield"], after["body"], after["chill"]
    return "consistent" if actual == expected else "conflict"


def native(path, kb, errors):
    names = {(e["category"], e["values"]["enum"]): key.split(".")[1]
             for key, e in kb.entries.items() if e["category"] in ("plant", "zombie")}
    impact = drive = None
    header = {}
    shots, hits, cannons, shells, last = {}, {}, {}, {}, {}
    for line, row in records(path):
        event, rule = row.get("event"), row.get("rule")
        if event in ("begin", "end") or not row:
            for item in [*hits.values(), *cannons.values(), *shots.values()]:
                yield dict(item, incomplete=True)
            shots.clear()
            hits.clear()
            cannons.clear()
            shells.clear()
            last.clear()
            header = row if event == "begin" else {}
            impact = drive = None
            continue
        if not header.get("run") or not header.get("seq") or not isinstance(rule, str) or not event:
            errors.append([line, "outside segment or missing event fields"])
            continue
        types = sorted({names.get((kind, obj.get("type")), "unknown")
                        for obj in row.values() if isinstance(obj, dict)
                        for kind in ("plant", "zombie") if kind in obj})
        sample = dict(row, lines=[line], types=types, run=header["run"], segment=header["seq"],
                      verdict="insufficient")
        shot = row.get("shot")
        source = row.get("source") or {}
        try:
            if rule == "squish" and event == "special" and drive and drive["tick"] == row["tick"] and (
                    drive["target"]["plant"] == row["target"]["plant"]):
                sample.update(rule="attack.drive", source=drive["source"], lines=drive["lines"] + [line],
                              types=sorted(set(types + drive["types"])))
            if rule == "attack.drive":
                drive = sample if event == "drive" else None
            if rule == "attack.winter":
                if event == "created":
                    shots[shot] = sample
                    continue
                elif event == "impact":
                    origin = shots.pop(shot, None)
                    if origin:
                        sample.update(source=origin["source"], lines=origin["lines"] + [line])
                        sample["types"] = sorted(set(types + ["winter_melon"]))
                        yield origin
                    else:
                        sample["incomplete"] = True
                    impact = sample
                elif event in ("damage", "settled"):
                    key = shot, row["target"]["zombie"]
                    if event == "damage":
                        if impact and impact["shot"] == shot and impact["tick"] == row["tick"] and "source" in impact:
                            sample.update(source=impact["source"], lines=impact["lines"] + [line],
                                          types=sorted(set(types + ["winter_melon"])))
                        else:
                            sample["incomplete"] = True
                        hits[key] = sample
                        continue
                    hit = hits.pop(key, None)
                    if hit:
                        hit.update(after=row["target"], lines=hit["lines"] + [line])
                        if hit["tick"] != row["tick"]:
                            hit["incomplete"] = True
                        if not hit.get("incomplete") and header["kb"] == kb.manifest["version"]:
                            hit["verdict"] = compare_door(hit, row["target"], kb.facets[rule]["values"])
                        yield hit
                    else:
                        sample["incomplete"] = True
            if rule == "timing.cob":
                plant = source.get("plant")
                if event == "accepted":
                    if plant in cannons:
                        yield dict(cannons[plant], incomplete=True)
                    cannons[plant] = dict(sample, event="cycle", stages={"accepted": row["tick"]}, lines=[line])
                if event == "created":
                    shells[shot] = plant
                if event == "blast":
                    plant = shells.pop(shot, None)
                cycle = cannons.get(plant)
                if event == "blast" and cycle and cycle.get("shot") != shot:
                    cycle = None
                if cycle and event in ("created", "reload", "blast", "ready"):
                    cycle["lines"].append(line)
                    cycle["stages"][event] = row["tick"]
                    if event == "created":
                        cycle["shot"] = shot
                    if event == "blast":
                        cycle.update(blast=row, flight_total=row["tick"] - cycle["tick"])
                    if event == "ready":
                        cycle.update(incomplete=len(cycle["stages"]) != 5, total=row["tick"] - cycle["tick"])
                        yield cannons.pop(plant)
                elif event in ("created", "reload", "blast"):
                    sample["incomplete"] = True
            if event in ("deflected", "repelled"):
                leaf = row["umbrella"]["plant"]
                prev = last.get(leaf)
                last[leaf] = sample
                if prev and 0 <= row["tick"] - prev["tick"] <= 5:
                    yield dict(sample, rule="interaction.concurrent", event="nearby", previous=prev,
                               gap=row["tick"] - prev["tick"], lines=prev["lines"] + [line])
            yield sample
        except (KeyError, TypeError, ValueError):
            errors.append([line, "invalid event payload"])
            yield dict(sample, incomplete=True)
    for item in [*hits.values(), *cannons.values(), *shots.values()]:
        yield dict(item, incomplete=True)


def analyze(path, out, direct=False, rule=None, entity=None, event=None):
    kb = Knowledge()
    errors = []
    headers = integrity(path, errors) if direct else []
    stream = native(path, kb, errors) if direct else snapshots(path, errors)
    out.mkdir(parents=True, exist_ok=False)
    stats = {}

    def bucket(key):
        return stats.setdefault(key, dict(source=kb.entries.get(key, {}).get("status"), observed=False,
                                          valid=0, incomplete=0, consistent=0, conflict=0, insufficient=0,
                                          events=Counter(), examples=[], distributions={}))

    for key in [rule] if rule else kb.facets:
        bucket(key)
    with (out / "samples.jsonl").open("x") as samples, (out / "investigate.jsonl").open("x") as investigate:
        for item in stream:
            if ((rule and item["rule"] != rule) or (entity and entity not in item["types"])
                    or (event and item["event"] != event)):
                continue
            if (direct and errors) or item.get("incomplete"):
                item.update(incomplete=True, verdict="insufficient")
            group = bucket(item["rule"])
            group["observed"] = True
            group["incomplete" if item.get("incomplete") else "valid"] += 1
            group[item["verdict"]] += 1
            group["events"][item["event"]] += 1
            if len(group["examples"]) < 3:
                group["examples"].append(item["lines"])
            for field in ("amount", "gap", "flight_total", "total", "duration"):
                if field in item:
                    group["distributions"].setdefault(field, Counter())[item[field]] += 1
            item.update(file=str(path), level="native" if direct else "snapshot")
            data = json.dumps(item, ensure_ascii=False) + "\n"
            samples.write(data)
            if item["verdict"] == "conflict":
                investigate.write(data)
    result = dict(file=str(path), kb=kb.manifest["version"], headers=headers, errors=errors, rules=stats,
                  level="native" if direct else "snapshot", filters=dict(rule=rule, entity=entity, event=event))
    (out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--native", action="store_true")
    for name in ("rule", "entity", "event"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    if (Path(__file__).resolve().parents[2] / "logs" not in args.out.resolve().parents
            or args.out.exists() or not args.path.is_file()):
        parser.error("choose an existing input and an unused directory under logs/")
    summary = analyze(args.path, args.out, args.native, args.rule, args.entity, args.event)
    print(args.out / "summary.json", "errors:", len(summary["errors"]))
    raise SystemExit(2 if summary["errors"] else 0)
