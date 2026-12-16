#!/usr/bin/env python3
"""One real, bounded engineering episode. No model calls or automatic restarts."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

from pvz_ai import Budgets, CommandError, Decision, Environment, RuleAgent, Runner
from pvz_ai.agents import AgentLimit
from pvz_ai.protocol import CANDIDATES, SURVIVAL, select_action, step_args
from pvz_ai.transport import require, same_json
from summarize_survival import summarize


class CheckedEnvironment(Environment):
    """Negative requests share the live episode and wall deadline with the Rule controller."""

    def get_legal_actions(self, *, deadline=None):
        actions = super().get_legal_actions(deadline=deadline)
        before = self._snapshot
        phase = before["phase"]
        if phase not in ("seed_selection", "starting"):
            return actions

        def reject(action, expected, stale=False):
            args = step_args(before, action, 1)
            if stale:
                args["revision"] += 1
            try:
                self._request("step", args, deadline=deadline)
            except CommandError as exc:
                require(not exc.fatal and (exc.details.get("reason") or exc.code) == expected,
                        f"Expected {expected}, got {exc.code} {exc.details}")
            else:
                raise AssertionError("Invalid request accepted")
            require(same_json(before, self.observe(deadline=deadline)) and
                    same_json(actions, super(CheckedEnvironment, self).get_legal_actions(deadline=deadline)),
                    "Rejected step changed state")

        if phase == "starting":
            reject(select_action(CANDIDATES[:10]), "WRONG_STATE")
            reject(dict(type="plant", slot=0, row=0, col=0), "WRONG_STATE")
        else:
            time.sleep(0.15)
            require(same_json(before, self.observe(deadline=deadline)), "Chooser not frozen")
            names = CANDIDATES[:10]
            reject(select_action(names), "STALE_STATE", stale=True)
            reject(dict(type="wait"), "WRONG_STATE")
            reject(select_action(names[:-1]), "selection_count")
            reject(select_action(CANDIDATES[:11]), "selection_count")
            reject(select_action(names[:-1] + names[:1]), "duplicate_seed")
            reject(select_action(names[:-1] + ("imitater",)), "unsupported_seed")
            reject(select_action(names[:-1] + ("cob_cannon",)), "unsupported_seed")
            reject(select_action(range(10)), "INVALID_ARGUMENT")
            if not before["survival_stage"]:
                reject(dict(select_action(names), accept_warnings=False), "sun_warning")
                dry = [n for n in CANDIDATES if n != "lily_pad"][:10]
                reject(dict(select_action(dry), accept_warnings=False), "pool_warning")
        print("Read-only and rejection checks passed", phase, before["survival_stage"], before["tick"], flush=True)
        return actions


class WinterCheck(RuleAgent):
    """Same A/B decks. In stage 1, exercise the melon upgrade as soon as affordable."""

    def __init__(self):
        super().__init__()
        self.config["check"] = "winter_melon"

    def decide(self, observation, legal_actions):
        if observation["survival_stage"] != 1 or observation["phase"] != "playing":
            return super().decide(observation, legal_actions)
        live = {p["type"] for p in observation["plants"]}
        if "winter_melon" in live:
            raise AgentLimit("winter_verified")
        target = "winter_melon" if "melon_pult" in live else "melon_pult"
        for a in legal_actions:
            if a["type"] == "plant" and observation["seed_packets"][a["slot"]]["seed"] == target:
                return Decision(a, 1)
        for a in legal_actions:
            if a["type"] == "collect_sun":
                return Decision(a, 1)
        return Decision(dict(type="wait"), 80)


def verify_evidence(path, winter=False):
    """Also usable offline. A clean exit or a large tick count alone cannot pass this check."""
    report = summarize(path, details=True)
    entries = report.get("loadouts", [])
    require(report["result"]["outcome"] != "error" and report.get("flags", 0) >= 1 and len(entries) >= 2,
            "Missing an actual repick")
    first, second = entries[:2]
    require(first["chosen"] == list(RuleAgent.decks[0]) and second["chosen"] == list(RuleAgent.decks[1])
            and second["previous"] == first["chosen"] and second.get("retained", 0) > 0
            and second["removed"] and second["added"] and second["moved"]
            and report["stages"][1]["planted"], "Missing changed deck, carried plants or post-entry plant")
    if winter:
        require(report["stages"][1]["planted"]["winter_melon"] > 0
                and any(p[3] == "winter_melon" for p in report["last_snapshot"]["plants"]),
                "Winter Melon replacement not observed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable")
    parser.add_argument("resources")
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--verify-winter", action="store_true",
                        help="Test Melon-pult replacement in stage 1 and stop upon observation")
    args = parser.parse_args()
    env = CheckedEnvironment(args.executable, args.resources, mode=SURVIVAL, loadout="agent")
    if env.resources in args.trajectory.resolve().parents:
        parser.error("Choose a trajectory path outside the resource directory")
    with args.trajectory.open("x", encoding="utf-8") as stream:
        controller = WinterCheck() if args.verify_winter else RuleAgent()
        result, = Runner(env, controller, Budgets(3000, 200000, 300), trajectory=stream).run()
    print(json.dumps(asdict(result)))
    verify_evidence(args.trajectory, args.verify_winter)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
