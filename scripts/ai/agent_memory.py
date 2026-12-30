"""Trusted local repick sidecars. Only the public summary crosses the model boundary."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from formation_review import FormationReview
from pvz_ai.checkpoints import canonical, digest, location, parse_file, remap, require
from spatial_history import History, VERSION

FORMAT = "agent-memory-v1"


def companion(folder):
    return folder.parent / "agent-memory" / (folder.name + ".json")


def publish(path, envelope):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / "memory"
        target.write_bytes(canonical(envelope))
        # Atomic create, never replace another run's sidecar.
        os.link(target, path)


def seal(data):
    return dict(data=data, sha256=digest(canonical(data)))


def audit_seed(envelope, obs):
    data = envelope["data"]
    seed = deepcopy(data["audit"])
    old = data["boundary"]["episode_id"]
    for c in seed["conditions"]:
        if "until" not in c:
            c["ids"] = remap(c["ids"], old, obs["episode_id"])
            if (c["rule"] or "").startswith("gone:"):
                c["rule"] = "gone:" + remap(c["rule"][5:], old, obs["episode_id"])
    return seed, data["history"]["steps"]


def check_memory(envelope, receipt, obs):
    data = envelope["data"]
    require(envelope["sha256"] == digest(canonical(data)), "Agent memory checksum mismatch")
    m = receipt["manifest"]
    b = m["boundary"]
    require(data["format"] == FORMAT and data["checkpoint"] == receipt["id"]
            and data["run"] == m["run_id"] and data["boundary"] == b
            and location(obs) == dict(b, episode_id=obs["episode_id"]), "Wrong checkpoint or branch")
    h, audit = data["history"], data["audit"]
    limit = h["steps"]
    require(h["end"] == [b["episode_id"], b["revision"], b["tick"]]
            and limit == b["revision"] == m["spent"]["steps"] + sum(a["spent"]["steps"] for a in m["history"]),
            "Agent memory extends outside confirmed chain")
    require(len(h["occupied"]) == 6 and all(len(row) == 9 and all(0 <= n <= b["tick"] for n in row)
            for row in h["occupied"]), "Invalid occupation time")
    for item in h["departures"] + h["pending"]:
        for key in ("working", "last", "detached", "latest", "confirmed"):
            if item.get(key) is not None:
                point = item[key]
                require(0 <= point["step"] <= limit and point["tick"] <= b["tick"]
                        and point["stage"] <= b["stage"], "Future departure")
    for _, _, losses, count, hp in h["changes"]:
        require(0 <= count <= limit and hp >= 0 and all(0 < step <= limit and stage <= b["stage"]
                for stage, step, _ in losses), "Future history event")
    require(sum(len(g[2]) for g in h["changes"]) == len(h["departures"]), "Incomplete loss ledger")
    active = [c for c in audit["conditions"] if "until" not in c]
    require(len(active) <= 1, "Ambiguous active watch")
    for c in active:
        require(all(uid.startswith(b["episode_id"]+"-plant-") for uid in c["ids"]),
                "Watch references another episode")
    v = audit["versions"][-1]
    require(v["condition"] == (active[0]["start"] if active else None), "Broken condition link")
    prior = receipt["memory"]["prior_plan"]
    require((dict(stage=v["stage"], intent=v["plan"]) if v["plan"] else None) == prior,
            "Agent plan differs from confirmed checkpoint")
    for record in audit["versions"] + audit["conditions"] + audit["deviations"]:
        steps = [record.get(k) for k in ("step", "start", "observed", "until", "end")]
        steps.extend(r["step"] for r in record.get("reviews", []))
        steps.extend(record.get("related", []))
        require(all(s is None or 0 < s <= limit for s in steps), "Future journal reference")
    require(data["feedback"] is None or data["feedback"]["stage"] == b["stage"]-1,
            "Wrong formation stage")


def unpack(envelope, receipt, obs, formation):
    check_memory(envelope, receipt, obs)
    data = envelope["data"]
    history = History.restore(data["history"], obs)
    if formation:
        require(data["feedback"] is not None, "Missing previous stage feedback")
        formation.restore(obs, data["feedback"])
    previous = dict(data["previous"], episode_id=obs["episode_id"])
    return history, data["events"], (previous, data["committed"])


def replay_state(start, formation):
    require(start["config"].get("spatial_history") == VERSION and start.get("resumed_from"),
            "Unexpected agent memory")
    return unpack(start["agent_memory"], start["resumed_from"], start["initial"], formation)


def install(agent, obs, receipt, path, mode):
    if agent.config.get("continuous_strategy"):
        require(mode != "game-only" and path.exists(), "Continuous strategy needs full memory")
    if mode == "game-only" or not path.exists() and mode == "auto":
        return dict(memory_status="GAME_ONLY")
    require(path.is_file() and not path.is_symlink(), "Missing agent memory. Migrate the parent prefix first")
    envelope = parse_file(path.read_bytes(), "agent memory")
    require("data" in envelope and "sha256" in envelope, "Legacy sidecar: rebuild from parent trajectory")
    require(agent.config.get("spatial_history") == VERSION, "Agent memory requires spatial history")
    agent.history, agent._last_events, agent._previous = unpack(envelope, receipt, obs, agent.formation)
    if agent.config.get("continuous_strategy"):
        from strategy_memory import StrategyMemory
        agent.strategy = StrategyMemory.restore(envelope["data"], obs)
        from milestones import LEGACY
        targets = agent.strategy.milestones
        require(bool(targets)==bool(agent.config.get("milestone")) and
                (not targets or (targets.initial==agent.config["milestone"]["initial"] and
                 targets.measurement==agent.config["milestone"].get("measurement",LEGACY))),
                "Milestone continuity mismatch")
    return dict(agent_memory=envelope, memory_status="REBUILT" if envelope["data"].get("rebuilt") else "FULL")


def build(path, receipt, *, live=None, include_runtime=False):
    """Consume only a single branch up to this receipt. No later output is parsed."""
    from decision_journal import index
    from read_trajectory import read_episodes

    def bounded_lines():
        # Even a mismatched receipt must not scan into a later stage.
        with path.open() as stream:
            for line in stream:
                yield line
                if '"checkpoint_saved"' not in line:
                    continue
                row = json.loads(line)
                if (row["kind"] == "checkpoint_saved" and row["checkpoint"]["manifest"]["boundary"]["revision"]
                        >= receipt["manifest"]["boundary"]["revision"]):
                    return

    if live is None:
        proof, = read_episodes(bounded_lines(), through=receipt["id"])
        require(proof == receipt, "Missing or mismatched parent checkpoint")

    strategy = None
    def prefix():
        nonlocal strategy
        nonlocal obs, history, formation, previous, action, committed, events, config
        for row in map(json.loads, bounded_lines()):
            kind = row["kind"]
            if kind == "episode_start":
                config, obs = row["config"], row["initial"]
                if config.get("continuous_strategy"):
                    from strategy_memory import StrategyMemory
                    strategy = (StrategyMemory.restore(row["agent_memory"]["data"], obs)
                                if row.get("agent_memory") else StrategyMemory(config.get("milestone")))
                formation = FormationReview(config["formation_review"]) if "formation_review" in config else None
                if row.get("agent_memory"):
                    history, _, _ = replay_state(row, formation)
                else:
                    require(not row.get("resumed_from"), "Missing ancestor memory, cannot claim full continuity")
                    history = History()
            elif kind == "model_call" and strategy:
                reply = json.loads(row["output"])
            elif kind == "decision":
                action = row["action"]
            elif kind == "transition":
                if strategy:
                    strategy.confirm(obs,action,row,reply,row["plan_resolution"])
                previous = obs
                history.confirm(obs, row)
                if formation:
                    formation.confirm(obs, action, row)
                obs, events = row["observation"], row["events"]
                committed = row["plan_resolution"]["committed"]
            elif kind == "checkpoint_saved" and row["checkpoint"]["id"] == receipt["id"]:
                require(row["checkpoint"] == receipt, "Mismatched receipt")
                return
            yield row
        raise ValueError("Parent checkpoint not in prefix")

    obs = history = formation = previous = action = committed = events = config = None
    journal = index(prefix(), keep_ids=True)
    require(journal["run"] == receipt["manifest"]["run_id"], "Wrong parent run")
    if live is not None:
        require(history.export() == live.export(), "Live and recorded histories disagree")
    for c in journal["conditions"]:
        if "until" in c:
            c.pop("ids", None)
    audit = {k: journal[k] for k in ("versions", "conditions", "deviations")}
    # Retain only fields read by knowledge.decision.public at the next chooser.
    old = dict(plants=[dict(type=p["type"]) for p in previous["plants"]],
               seed_packets=[{k: p[k] for k in ("active", "seed", "imitates")} for p in previous["seed_packets"]])
    data = dict(format=FORMAT, checkpoint=receipt["id"], run=journal["run"], boundary=location(obs),
                history=history.export(), audit=audit, previous=old, committed=committed,
                events=[dict(type=e["type"]) for e in events],
                feedback=formation.feedback(obs) if formation else None, rebuilt=live is None,
                versions=dict(mechanics=config.get("mechanics", {}).get("digest"),
                              history=config.get("spatial_history"), journal=config.get("journal")))
    if strategy:
        data["strategy"] = strategy.export()
        if include_runtime or config.get("continuous_runtime") or strategy.milestones:
            data["strategy_runtime"] = strategy.runtime()
    envelope = json.loads(canonical(seal(data)))
    check_memory(envelope, receipt, obs)
    return envelope
