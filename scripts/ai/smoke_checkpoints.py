#!/usr/bin/env python3
"""Offline-model handoff checks or one read-only inspection in the original game build."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from uuid import uuid4

from pvz_ai import Budgets, CommandError, Environment, ProtocolError, Runner
from pvz_ai.checkpoints import compatibility, read_bundle, remap, restore, save
from pvz_ai.protocol import ENDLESS, step_args
from pvz_ai.runner import EpisodeResult
from pvz_ai.stage_plan import StageMemory
from read_trajectory import check, equal, choices_by_seed
from summarize_survival import summarize
from smoke_full_plants import FullProbe, lab
from test_stage_planning import CodexAgent, CodexCLI, OFFLINE, decode, events, plan, reply, schema


def refuse(code, operation):
    try:
        operation()
    except CommandError as error:
        check(error.code == code and not error.fatal, str(error))
    else:
        raise ValueError(f"Expected {code}")


def fixed(env, obs):
    """Same semantic steps in three processes, including a branch-local cannon ID."""
    results = []
    chooser = choices_by_seed(obs["seed_selection"])
    for i, ticks in enumerate([100, 100, 500, 1, 100] + [500] * 12):
        legal = env.get_legal_actions()
        if i == 0:
            action = FullProbe().decide(obs, legal).action
        elif i == 3:
            uid = obs["board"]["occupancy"][0][1]["main"]
            action = dict(type="shovel", target_id=uid)
            check(uid and uid == obs["board"]["occupancy"][0][0]["main"] and action in legal,
                  "Cannon no longer addressable")
        else:
            action = dict(type="wait")
        step = env.step(action, ticks)
        obs = step["observation"]
        if step["stop_reason"] == "stage_started":
            copy, orig = (obs["seed_packets"][j] for j in (0, 8))
            check(copy["imitates"] == "tall_nut" and orig["seed"] == "wall_nut"
                  and copy["cooldown_ticks"] > orig["cooldown_ticks"] > 0, "Wrong carried identity")
            for p, name in ((copy, "imitater:tall_nut"), (orig, "wall_nut")):
                check(chooser[name]["on_install_ticks"] - 1 == p["cooldown_ticks"], "Counter changed")
            print("entry", obs["tick"], "copy/original", copy["cooldown_ticks"], orig["cooldown_ticks"])
        if i == 3:
            check(step["events"][0]["type"] == "shoveled"
                  and not any(c["main"] for c in obs["board"]["occupancy"][0][:2]), "Shovel failed")
        results.append(remap(step, obs["episode_id"], "normalized"))
    return results


def compare(first, second):
    differences = []
    for i, (a, b) in enumerate(zip(first, second), 1):
        if not equal(a, b):
            fields = [k for k in a["observation"] if not equal(a["observation"][k], b["observation"][k])]
            differences.append(dict(step=i, tick=a["observation"]["tick"], fields=fields,
                                    events_equal=equal(a["events"], b["events"])))
    print("first difference", differences[:1], "steps", len(first))
    check(not differences or differences[0]["step"] > 5, "Short continuation mismatch")


def native(root):
    start = time.monotonic()
    deadline = start + 120
    agent = FullProbe()
    agent.reset(1)
    memory = StageMemory()
    with lab() as env:
        compat = compatibility(env, env.hello())
        obs = env.reset()
        refuse("WRONG_STATE", env.save_checkpoint)
        result = EpisodeResult(uuid4().hex, 1, obs["episode_id"])
        for _ in range(140):
            memory.observe(obs)
            d = agent.decide(obs, env.get_legal_actions())
            # Retain the two-cell cannon to exercise persistent occupancy.
            action = d.action if d.action["type"] != "shovel" else dict(type="wait")
            memory.propose(obs, 0, plan("engineering") if not obs["revision"] else None)
            step = env.step(action, d.n_ticks)
            memory.confirm(step)
            result.steps += 1
            result.decisions += 1
            result.ticks += step["executed_ticks"]
            obs = step["observation"]
            if obs["phase"] == "playing" and not agent.entry:
                refuse("WRONG_STATE", env.save_checkpoint)
            if obs["phase"] == "seed_selection":
                break
        legal = env.get_legal_actions()
        files = env.save_checkpoint()
        saved = save(root, env, compat, obs, memory, result, 0, None, start, deadline)
        folder = root / saved["id"]
        check(files == env.save_checkpoint() and equal(obs, env.observe()) and legal == env.get_legal_actions(),
              "Save changed native bytes, RNG or public boundary")
        cell = obs["board"]["occupancy"][1][2]
        check(cell["main"] and cell["armor"], "Missing layered occupancy")
        print("engineering boundary", saved["manifest"]["boundary"], "plants", len(obs["plants"]))
        runs = [fixed(env, obs)]

    for _ in range(2):
        with lab() as env:
            mem = StageMemory()
            new, receipt = restore(folder, env, compatibility(env, env.hello()), mem, uuid4().hex, deadline)
            check(equal(saved, receipt) and mem.plan == memory.plan and mem.episode == new["episode_id"]
                  and mem.preview["episode_id"] == mem.episode and mem.pending is None, "Memory mismatch")
            refuse("STALE_STATE", lambda: env._request("step", step_args(obs, dict(type="wait"), 100)))
            print("V4 roundtrip identical", files["boundary.v4"] == env.save_checkpoint()["boundary.v4"])
            runs.append(fixed(env, new))
    check(read_bundle(folder, compat)[2] == files, "Source mutated")
    compare(runs[0], runs[1])
    compare(runs[0], runs[2])
    compare(runs[1], runs[2])

    with TemporaryDirectory(dir=root) as tmp:
        copy = Path(tmp) / folder.name
        copy.mkdir()
        for name in ("manifest.json", "controller.json", "boundary.v4"):
            (copy / name).write_bytes((folder / name).read_bytes())
        for failure in ("missing", "corrupt", "incompatible"):
            if failure == "corrupt":
                (copy / "handoff.cbor").write_bytes(b"truncated")
            try:
                if failure == "incompatible":
                    read_bundle(folder, dict(compat, engine_build="different"))
                else:
                    read_bundle(copy, compat)
            except ProtocolError as exc:
                print(failure, str(exc))
            else:
                raise ValueError("Accepted " + failure)


def simulated(root):
    """Production Runner and memory, synthetic responses, real chooser and flag cap."""
    def generate(inputs, trace):
        payload = json.loads(inputs["prompt"])
        requests.append(payload)
        choosing = "selection" in payload
        trace.session_hash = "offline-" + str(len(requests))
        state = payload["state"]
        update = plan(str(state["survival_stage"])) if choosing else None
        # The stage counter rolls over before the chooser. Commit an update
        # on a confirmed wait, then keep it through the rest of the transition.
        if not source and state["phase"] == "stage_transition" and state["survival_stage"] == 1 and not revised:
            update = plan("late handoff")
            revised.append(len(requests))
        answer = reply(update, choosing)
        return decode(0, events(answer), b"", schema(inputs))

    source = None
    revised = []
    for name, cap, ticks in (("source", 2, 10000), ("branch", 4, 1000)):
        requests = []
        path = root / (name + ".jsonl")
        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
             patch.object(CodexCLI, "_generate", side_effect=generate), path.open("x") as log:
            agent = CodexAgent(120, stage_planning=True)
            agent.config["synthetic_responses"] = True
            result, = Runner(lab(), agent, Budgets(120, ticks, 90, cap), log,
                             checkpoint_dir=root / "bundles", resume_checkpoint=source).run()
        print(name, result.reason, result.detail, result.steps, result.ticks)
        report = summarize(path)
        check(report["start_flags"] == (0 if not source else 2)
              and report["added_flags"] == (2 if not source else 0), "Incorrect branch scoring")
        if source is None:
            check(result.reason == "flag_limit" and sum("selection" in r for r in requests) == 1,
                  "Failed to publish before cap")
            receipt, = report["checkpoints"]
            source = root / "bundles" / receipt["id"]
            check(revised and revised[0] < result.steps and receipt["memory"]["prior_plan"] ==
                  dict(stage=1, intent=plan("late handoff")), "Lost late transition update")
        else:
            check(equal(report["resumed_from"], receipt), "Broken source link")
            check(result.reason == "tick_limit" and requests[0]["prior_plan"] == dict(stage=1, intent=plan("late handoff"))
                  and requests[-1]["prior_plan"]["intent"] == plan("1"), "Bad first request or reset")


def inspect_checkpoint(folder, executable, resources):
    """Load and re-observe an existing bundle without resetting, stepping or saving."""
    memory, imported = StageMemory(), {}
    with Environment(executable, resources, mode=ENDLESS, loadout="agent", catalog="full49") as env:
        obs, saved = restore(folder, env, compatibility(env, env.hello()), memory, uuid4().hex,
                             time.monotonic() + 60, import_log=imported)
        check(equal(obs, env.observe()) and equal(memory.context(), imported["memory"]),
              "Inspection disagrees with restored state")
    print(json.dumps(dict(id=saved["id"], phase=obs["phase"], stage=obs["survival_stage"],
                          flags=obs["wave"]["flags_completed"], tick=obs["tick"], revision=obs["revision"],
                          plants=len(obs["plants"]), sun=obs["sun"], plan_stage=memory.plan_stage,
                          preview=memory.preview["enemy_preview"], warnings=imported["warnings"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--handoff-only", action="store_true", help="Only run the late-plan regression")
    mode.add_argument("--inspect", type=Path, metavar="EXECUTABLE", help="Load, observe and close an existing bundle")
    parser.add_argument("--resources", type=Path, default=Path("assets"))
    args = parser.parse_args()
    if args.inspect:
        inspect_checkpoint(args.directory, args.inspect, args.resources)
    else:
        args.directory.mkdir(parents=True, exist_ok=False)
        if not args.handoff_only:
            native(args.directory / "native")
        simulated(args.directory)
