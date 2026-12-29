#!/usr/bin/env python3
"""Evaluate an agent in an isolated Adventure or Pool Survival worker."""

import argparse
from contextlib import nullcontext
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys

from formation_review import FormationReview, make_profile
from pvz_ai import (Budgets, CommandError, Environment, FoundationModels, LLMAgent, ProtocolError,
                    RandomAgent, RuleAgent, Runner, evaluate)
from pvz_ai.llm_prompt import VERSIONS
from pvz_ai.protocol import ENDLESS, TWO_FLAGS, SURVIVAL_MODES
from pvz_ai.codex_cli import CodexAgent, MIN_VERSION
from pvz_ai.llm_backend import BackendError


def report(result):
    print(json.dumps({"kind": "episode", **asdict(result)}, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("resources", type=Path)
    parser.add_argument("--mode", choices=("adventure", *SURVIVAL_MODES), default="adventure")
    parser.add_argument("--catalog", choices=("legacy16", "full49"), default="legacy16")
    parser.add_argument("--loadout", choices=("fixed", "agent"), default="fixed",
                        help="Agent chooses ten ordered cards at each Pool Survival chooser")
    parser.add_argument("--level", type=int, choices=(1, 4, 21), help="First-time Adventure level")
    parser.add_argument("--agent", choices=("rule", "random", "llm"), default="rule")
    parser.add_argument("--backend", choices=("apple", "codex"), help="LLM backend (default apple)")
    parser.add_argument("--episodes", type=int, default=1)
    parser.add_argument("--seed", type=int, help="Random policy base seed only (engine RNG unchanged)")
    parser.add_argument("--max-decisions", type=int, help="Per episode (LLM 80, otherwise 1000)")
    parser.add_argument("--max-ticks", type=int, help="Per episode, excluding intro")
    parser.add_argument("--max-seconds", type=float, help="Including reset (LLM 300, otherwise 60)")
    parser.add_argument("--llm-config", type=Path, help="Trusted API settings (default llm.example.json)")
    parser.add_argument("--plan", action="store_true", help="Enable the LLM's bounded, single-turn plan update")
    parser.add_argument("--stage-plan", action="store_true",
                        help="Remember public previews and confirmed model plans in full49 Codex Endless")
    parser.add_argument("--observer", type=Path, help="Separate new native evidence JSONL under logs/")
    parser.add_argument("--strategy-memo", type=Path, help="Frozen independent strategy at staged selection only")
    parser.add_argument("--decision-journal", action="store_true", help="Request optional plan declarations in staged trajectories")
    parser.add_argument("--spatial-history", action="store_true", help="Confirmed public losses at repicks")
    parser.add_argument("--melon-range", action="store_true", help="Pool melon splash limits when relevant")
    parser.add_argument("--spatial-knowledge", action="store_true", help="Reserve strategic facts within decision mechanics budget")
    parser.add_argument("--mechanics-version", choices=("legacy", "decision"), default="legacy")
    parser.add_argument("--mechanics", nargs="?", const=1600, type=int, metavar="BYTES",
                        help="Enable frozen mechanics for staged Codex requests (default 1600 UTF-8 bytes)")
    parser.add_argument("--formation-review", action="store_true",
                        help="Add formation guide, space rules and confirmed stage changes at selection")
    parser.add_argument("--experience", type=Path, action="append", metavar="FILE",
                        help="Use one versioned action experience file for this Codex run")
    parser.add_argument("--prompt", choices=VERSIONS, default="baseline", help="Pool LLM prompt (default baseline)")
    parser.add_argument("--evaluation-flag-cap", type=int, help="Endless only, stop at next chooser (default 20)")
    parser.add_argument("--max-calls", type=int, help="LLM attempts per episode including retries (default 90)")
    parser.add_argument("--max-retries", type=int, help="LLM retries per decision, 0 to 2 (default 1)")
    parser.add_argument("--trajectory", type=Path, help="Create a new JSONL file (default off)")
    parser.add_argument("--checkpoint-dir", type=Path, help="Publish each completed full49 repick below logs/")
    parser.add_argument("--resume-checkpoint", type=Path, help="Start a new branch from a trusted local bundle")
    parser.add_argument("--resume-agent-memory", type=Path, help="Explicit trusted migrated sidecar")
    parser.add_argument("--resume-memory-mode", choices=("auto", "required", "game-only"), default="auto")
    args = parser.parse_args()
    if args.resume_agent_memory:
        if args.resume_memory_mode == "game-only":
            parser.error("Explicit memory conflicts with game-only")
        args.resume_memory_mode = "required"
    if args.resume_memory_mode != "auto" and not args.resume_checkpoint:
        parser.error("Memory restore requires --resume-checkpoint")
    if args.resume_memory_mode == "required" and not args.spatial_history:
        parser.error("Required memory needs --spatial-history")
    if args.checkpoint_dir or args.resume_checkpoint:
        if not args.stage_plan or args.episodes != 1 or not args.trajectory:
            parser.error("Checkpointing needs --stage-plan, --trajectory and one episode")
        if args.resume_checkpoint:
            source = args.resume_checkpoint.resolve()
            for output in (args.trajectory, args.checkpoint_dir):
                if output and source in (output.resolve(), *output.resolve().parents):
                    parser.error("Keep new outputs outside the source checkpoint")
        if args.resume_checkpoint and None in (args.max_calls, args.max_decisions, args.max_ticks,
                                                args.max_seconds, args.evaluation_flag_cap):
            parser.error("Resume requires explicit calls, decisions, ticks, seconds and cumulative flag cap")
    if args.max_ticks is None:
        args.max_ticks = Budgets.max_ticks
    llm = args.agent == "llm"
    if args.strategy_memo and (not args.formation_review or not args.decision_journal
                               or args.experience):
        parser.error("--strategy-memo needs formation review and journal without experience")
    if args.observer:
        path = args.observer.resolve()
        if (Path(__file__).resolve().parents[2] / "logs" not in path.parents or path.exists()
                or args.resources.resolve() in path.parents or any(output and
                (path == output.resolve() or output.resolve() in path.parents)
                for output in (args.trajectory, args.checkpoint_dir, args.resume_checkpoint))):
            parser.error("--observer requires a new independent file under logs/")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            print(f"Observer disabled: {error}", file=sys.stderr)
            args.observer = None
    if (args.spatial_history or args.melon_range) and not (args.stage_plan and args.trajectory):
        parser.error("Spatial history and melon range require staged trajectories")
    if args.decision_journal and not (args.stage_plan and args.trajectory):
        parser.error("--decision-journal requires --stage-plan and --trajectory")
    if args.spatial_knowledge and not (args.mechanics and args.mechanics_version == "decision"):
        parser.error("--spatial-knowledge requires --mechanics and --mechanics-version decision")
    if args.mechanics is not None and not (args.stage_plan and args.trajectory and 1 <= args.mechanics <= 8192):
        parser.error("--mechanics requires --stage-plan, --trajectory and 1..8192 bytes")
    if args.formation_review and not args.stage_plan:
        parser.error("--formation-review requires --stage-plan")
    if args.experience and not (llm and args.backend == "codex" and len(args.experience) == 1):
        parser.error("--experience accepts one file and requires --agent llm --backend codex")
    if args.stage_plan and not (llm and args.backend == "codex" and args.mode == ENDLESS
                                and args.catalog == "full49" and args.loadout == "agent" and not args.plan):
        parser.error("--stage-plan requires --agent llm --backend codex --mode pool_survival_endless "
                     "--loadout agent --catalog full49 without --plan")
    if args.catalog == "full49" and args.loadout != "agent":
        parser.error("--catalog full49 requires --loadout agent")
    if args.mode in TWO_FLAGS and args.loadout != "agent":
        parser.error("Pool Hard and Endless require --loadout agent")
    if args.mode == ENDLESS and args.evaluation_flag_cap is None:
        args.evaluation_flag_cap = 20
    if args.mode != ENDLESS and args.evaluation_flag_cap is not None:
        parser.error("The evaluation flag cap is for Endless only")
    if args.mode in SURVIVAL_MODES and (args.level is not None or args.plan or args.prompt != "baseline"):
        parser.error("Survival uses baseline, no --level and no --plan")
    if args.loadout == "agent" and (args.mode not in SURVIVAL_MODES or llm and args.backend != "codex"):
        parser.error("--loadout agent requires Pool Survival and, for LLM, --backend codex")
    if args.prompt != "baseline" and (not llm or args.level != 21 or args.plan):
        parser.error("Pool prompt variants require --agent llm --level 21 without --plan")
    if args.plan and not llm:
        parser.error("--plan requires --agent llm")
    if args.agent != "random" and args.seed is not None:
        parser.error("--seed applies only to the random policy")
    if not llm and any(x is not None for x in (args.backend, args.llm_config, args.max_calls, args.max_retries)):
        parser.error("Model settings require --agent llm")
    if args.backend == "codex" and (args.llm_config or args.prompt != "baseline" or args.plan
                                    or args.max_retries not in (None, 0)):
        parser.error("Codex uses the fixed baseline, no Apple config, no --plan and no retries")
    if llm and args.episodes > 3:
        parser.error("LLM validation is limited to three episodes")
    if args.episodes <= 0:
        parser.error("--episodes must be positive")
    try:
        if args.max_decisions is None:
            args.max_decisions = 80 if llm else Budgets.max_decisions
        if args.max_seconds is None:
            args.max_seconds = 300 if llm else Budgets.max_seconds
        limits = Budgets(args.max_decisions, args.max_ticks, args.max_seconds, args.evaluation_flag_cap)
        if args.backend == "codex":
            profile = make_profile() if args.formation_review else None
            if args.strategy_memo:
                from strategy_memo import with_strategy
                profile = with_strategy(profile, args.strategy_memo)
            agent = CodexAgent(max_calls=90 if args.max_calls is None else args.max_calls,
                               stage_planning=args.stage_plan, mechanics=args.mechanics,
                               mechanics_version=args.mechanics_version, decision_journal=args.decision_journal,
                               spatial_knowledge=args.spatial_knowledge, spatial_history=args.spatial_history,
                               melon_range=args.melon_range,
                               formation=FormationReview(profile) if profile else None,
                               experience_path=args.experience[0] if args.experience else None)
            print(json.dumps(dict(kind="preflight_ok", cli_min_version=agent.config["cli_min_version"],
                                  cli_version=agent.config["cli_version"])), file=sys.stderr, flush=True)
            if args.experience and not args.trajectory:
                print(json.dumps(dict(kind="action_experience", **agent.config["action_experience"]),
                                 ensure_ascii=False), file=sys.stderr, flush=True)
            if args.formation_review and not args.trajectory:
                print(json.dumps(dict(kind="formation_review", **agent.config["formation_review"]),
                                 ensure_ascii=False), file=sys.stderr, flush=True)
        elif llm:
            backend = FoundationModels.load(args.llm_config or Path(__file__).with_name("llm.example.json"))
            agent = LLMAgent(backend, planning=args.plan, variant=args.prompt,
                             max_calls=90 if args.max_calls is None else args.max_calls,
                             max_retries=1 if args.max_retries is None else args.max_retries)
        else:
            agent = RuleAgent() if args.agent == "rule" else RandomAgent(args.seed)
    except BackendError as error:
        print(json.dumps(dict(kind="preflight_error", reason=str(error), episodes=0, model_calls=0,
                              cli_min_version=MIN_VERSION, cli_version=getattr(error, "cli_version", None))),
              file=sys.stderr)
        return 3
    except (ValueError, OSError) as error:
        parser.error(str(error))

    env = Environment(args.executable, args.resources, level=args.level, mode=args.mode, loadout=args.loadout, catalog=args.catalog)
    try:
        stream = nullcontext()
        if args.trajectory:
            if env.resources in args.trajectory.resolve().parents:
                parser.error("Choose a trajectory path outside the resource directory")
            args.trajectory.parent.mkdir(parents=True, exist_ok=True)
            stream = args.trajectory.open("x", encoding="utf-8")
        with stream as output:
            runner = Runner(env, agent, limits, trajectory=output, checkpoint_dir=args.checkpoint_dir,
                            resume_checkpoint=args.resume_checkpoint, resume_agent_memory=args.resume_agent_memory,
                            resume_memory_mode=args.resume_memory_mode)
            runner.observer_path = args.observer.resolve() if args.observer else None
            _, summary = evaluate(runner, args.episodes, on_result=report)
            if runner.observer_path and not runner.observer_path.is_file():
                print("Observer missing. Check worker build and output permissions.", file=sys.stderr)
        print(json.dumps({"kind": "summary", **summary}, allow_nan=False))
        if summary["error"]:
            return 3
        return 2 if summary["interrupted"] else 0
    except KeyboardInterrupt:
        return 2
    except (OSError, ValueError, CommandError, ProtocolError, subprocess.TimeoutExpired) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
