"""Offline prefix migration and optional read-only verification of a copied Task043 bundle."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
from unittest.mock import patch

from agent_memory import build, publish, unpack
from formation_review import FormationReview, make_profile
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.checkpoints import canonical, read_bundle, require
from pvz_ai.codex_cli import CodexAgent, CodexCLI
from spatial_history import History, LEGACY, fragment, size

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "logs/task043"
OUT = ROOT / "logs/task043b"
TEN = "7ba83b68455085451bff0bb9d6a78c12daffccd2589823f860cba16f7f3f115f"


def losses(summary, kind, cell):
    return sum(group[2][0] for group in summary["changes"] if group[0] == kind and tuple(cell) in map(tuple, group[1]))


def verify():
    path = SOURCE / "game.jsonl"
    old, sequential = History(LEGACY), History()
    results = []
    resumed = None
    with path.open() as source:
        for r in map(json.loads, source):
            if r["kind"] == "episode_start":
                obs = r["initial"]
                feedback = FormationReview(r["config"]["formation_review"])
            if r["kind"] == "decision":
                action = r["action"]
            if r["kind"] == "transition":
                feedback.confirm(obs, action, r)
                if resumed:
                    resumed.confirm(obs, r)
                old.confirm(obs, r)
                sequential.confirm(obs, r)
                obs = r["observation"]
            if r["kind"] == "model_call" and r["call"] == 1165:
                sent = json.loads(r["input"]["prompt"])["spatial_history"]
                require(sent == json.loads(canonical(old.summary(obs))), "Old prompt mismatch")
                require(losses(sent, "spikeweed", [1, 6]) == 2, "Unexpected original count")
            if r["kind"] != "checkpoint_saved":
                continue
            key = r["checkpoint"]["id"]
            receipt, saved, _ = read_bundle(SOURCE/"checkpoints"/key, r["checkpoint"]["manifest"]["compat"])
            require(obs == saved, "Boundary mismatch")
            dest = OUT/"migrated"/(key+".json")
            env = build(path, receipt)
            if not dest.exists():
                publish(dest, env)
            stored = json.loads(dest.read_bytes())
            require(stored == env, "Existing migration differs")
            if resumed:
                require(canonical(resumed.export()) == canonical(sequential.export()), "Segment mismatch")
            imported = FormationReview(make_profile())
            restored, _, _ = unpack(stored, receipt, saved, imported)
            require(imported.feedback(saved) == feedback.feedback(obs), "Stage feedback mismatch")
            resumed = restored
            require(canonical(sequential.export()) == canonical(restored.export())
                    and fragment(sequential.summary(obs)) == fragment(restored.summary(saved)), "History diverged")
            legacy = json.loads((SOURCE/"sidecars"/(key+".json")).read_bytes())
            audit = stored["data"]["audit"]
            current = [dict((k,v) for k,v in c.items() if k != "ids")
                       for c in audit["conditions"] if "until" not in c]
            require(legacy["plan"] == audit["versions"][-1] and legacy["conditions"] == current
                    and legacy["open"] == [d for d in audit["deviations"] if not d.get("end")]
                    and legacy["history"] == json.loads(canonical(old.full())), "Parent journal or legacy mismatch")
            a, b = old.summary(obs), restored.summary(saved)
            result = dict(flags=obs["wave"]["flags_completed"], step=restored.steps, tick=obs["tick"],
                          version=len(audit["versions"])-1, bytes=size(fragment(b)), pending=len(restored.pending),
                          spikeweed=[losses(x,"spikeweed",[1,6]) for x in (a,b)],
                          twin=[losses(x,"twin_sunflower",[2,0]) for x in (a,b)])
            print(result, flush=True)
            results.append(result)
    require([r["flags"] for r in results] == [2,4,6,8,10] and results[3]["spikeweed"] == [2,3]
            and results[-1]["twin"] == [0,1], "Task043 regression")
    (OUT/"boundaries.json").write_bytes(canonical(results))
    (OUT/"departures.json").write_bytes(canonical(sequential.departures))


class Inspect(Runner):
    """Replace the play loop, after the normal restore and before the first call."""
    def _play(self, obs, result, deadline, max_step_ticks):
        from decision_journal import index
        from pvz_ai.codex_cli import schema
        self.agent.stage_memory.observe(obs)
        inputs = self.agent.prepare_input(obs, self.env.get_legal_actions(), self.agent.config["max_calls"], None)
        with Path(self.trajectory.name).open() as stream:
            audit = index(map(json.loads, stream))
        payload = json.loads(inputs["prompt"])
        counts = Counter(p["type"] for p in obs["plants"] if p["occupied_layer"] is not None)
        summary = payload["spatial_history"]
        report = dict(flags=obs["wave"]["flags_completed"], phase=obs["phase"], sun=obs["sun"]["balance"],
                      mowers=sum(m["state"] == "available" for m in obs["mowers"]), counts=counts,
                      version=len(audit["versions"])-1, receipt=inputs["history_receipt"],
                      watch=audit["conditions"][-1]["rule"], preview=payload["seen_preview"],
                      calls=self.agent.calls, steps=result.steps)
        require((report["flags"], report["phase"], report["sun"], report["mowers"]) ==
                (10, "seed_selection", 1225, 5), "Wrong native boundary")
        require([counts[k] for k in ("cob_cannon","winter_melon","cattail","sunflower","twin_sunflower")]
                == [4,6,2,4,4] and all(p["row"] in (0,1,4,5) for p in obs["plants"]
                                      if p["type"] == "cob_cannon"), "Wrong board")
        require(report["version"] == 18 and payload["prior_plan"]["intent"] == audit["versions"][-1]["plan"]
                and report["watch"].startswith("gone:"+obs["episode_id"]+"-plant-")
                and payload["previous_stage"]["stage"] == 4, "Wrong planning context")
        require(summary["step"] == 1404 and losses(summary,"spikeweed",[1,6]) == 3
                and losses(summary,"twin_sunflower",[2,0]) == 1 and size(fragment(summary)) <= 3072
                and self.agent.calls == result.steps == 0, "Wrong history or side effects")
        (OUT/"next-input.json").write_bytes(canonical(inputs))
        (OUT/"next-schema.json").write_bytes(canonical(schema(inputs)))
        (OUT/"native.json").write_bytes(canonical(report))
        print(report)
        result.reason = "inspection_only"


def native():
    from pvz_ai.codex_cli import Runtime
    replica = OUT/"copy"/TEN
    if not replica.exists():
        shutil.copytree(SOURCE/"checkpoints"/TEN, replica)
    with patch("pvz_ai.codex_cli.check_runtime", return_value=Runtime("disabled", "0.180.0-alpha.5.1")), \
            patch.object(CodexCLI, "generate", side_effect=AssertionError("No model")), \
            patch.object(Environment, "step", side_effect=AssertionError("No game action")), \
            (OUT/"inspection.jsonl").open("w") as trace:
        agent = CodexAgent(2000, stage_planning=True, mechanics=1600, mechanics_version="decision",
                           spatial_history=True, melon_range=True, spatial_knowledge=True, decision_journal=True,
                           formation=FormationReview(make_profile()),
                           experience_path=ROOT/"scripts/ai/experiences/task037-v1.json")
        env = Environment(SOURCE/"build-release/pvz-portable", ROOT/"assets", mode="pool_survival_endless",
                          loadout="agent", catalog="full49")
        runner = Inspect(env, agent, Budgets(2000,300000,90,20), trajectory=trace,
                         resume_checkpoint=replica, resume_agent_memory=OUT/"migrated"/(TEN+".json"),
                         resume_memory_mode="required")
        result, = runner.run()
        require(result.reason == "inspection_only", str(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="Load the migrated copy without playing")
    if parser.parse_args().native:
        native()
    else:
        verify()
