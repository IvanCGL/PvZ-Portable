"""Single-worker episodes and optional streaming JSONL decision records."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
import math
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional, TextIO
from uuid import uuid4

from . import checkpoints
from .agents import Agent, AgentError, AgentLimit, Decision
from .environment import CommandError, Environment
from .protocol import ENDLESS, SURVIVAL_MODES, MIN_COB_TICKS, allowed
from .transport import ProtocolError


@dataclass(frozen=True)
class Budgets:
    max_decisions: int = 1000
    max_ticks: int = 30000
    max_seconds: float = 60
    evaluation_flag_cap: Optional[int] = None

    def __post_init__(self):
        cap = self.evaluation_flag_cap
        if cap is not None and (type(cap) is not int or cap < 2 or cap % 2):
            raise ValueError("Endless evaluation cap must be a positive even flag count")
        if any(type(n) is not int or n <= 0 for n in (self.max_decisions, self.max_ticks)):
            raise ValueError("Decision and tick limits must be positive integers")
        if (type(self.max_seconds) not in (float, int) or not math.isfinite(self.max_seconds)
                or self.max_seconds <= 0):
            raise ValueError("Wall limit must be positive and finite")


@dataclass
class EpisodeResult:
    run_id: str
    episode_index: int
    episode_id: Optional[str] = None
    outcome: str = "interrupted"
    reason: str = ""
    decisions: int = 0
    steps: int = 0
    ticks: int = 0
    decision_ns: int = 0
    elapsed_s: float = 0
    detail: str = ""
    model_calls: int = 0
    model_retries: int = 0
    model_errors: dict = field(default_factory=dict)
    token_usage: dict = field(default_factory=dict)
    checkpoint_warnings: list = field(default_factory=list)

    def count_call(self, call):
        self.model_calls += 1
        self.model_retries += int(call["attempt"] > 1)
        error = call["error"]
        if error:
            self.model_errors[error] = self.model_errors.get(error, 0) + 1
        for key in ("input_tokens", "output_tokens", "total_tokens"):
            current = (call["usage"] or {}).get(key)
            previous = self.token_usage.get(key, 0)
            self.token_usage[key] = (previous + current
                                     if previous is not None and current is not None else None)


@contextmanager
def agent_deadline(deadline):
    """Bound even a blocked Python policy on the macOS main thread."""
    def expired(*_):
        raise AgentLimit("wall_limit")

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        expired()
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise RuntimeError("Agent deadline requires a free real-time timer")
    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


class CheckpointError(Exception):
    def __init__(self, operation, cause):
        self.reason = f"checkpoint_{operation}_error"
        super().__init__(str(cause))


@contextmanager
def checkpoint_operation(operation):
    """Keep transport and budget failures distinct from local bundle and native failures."""
    try:
        yield
    except (TimeoutError, ConnectionError):
        raise
    except (checkpoints.ValidationError, KeyError, TypeError, ValueError) as error:
        raise CheckpointError("validation", error) from error
    except (OSError, CommandError, RuntimeError) as error:
        raise CheckpointError(operation, error) from error


class Runner:
    def __init__(self, env: Environment, agent: Agent, budgets=Budgets(),
                 trajectory: Optional[TextIO] = None, on_step=None, *,
                 checkpoint_dir=None, resume_checkpoint=None, resume_agent_memory=None,
                 resume_memory_mode="auto"):
        if resume_agent_memory and resume_memory_mode == "game-only":
            raise ValueError("Explicit memory conflicts with game-only")
        if resume_agent_memory:
            resume_memory_mode = "required"
        if resume_memory_mode not in ("auto", "required", "game-only") or (
                resume_memory_mode != "auto" and not resume_checkpoint):
            raise ValueError("Invalid memory restore mode or missing checkpoint")
        self.memory_path = resume_agent_memory
        self.memory_mode = resume_memory_mode
        self.checkpoint_dir = checkpoint_dir
        self.resume_checkpoint = resume_checkpoint
        if checkpoint_dir or resume_checkpoint:
            if agent.config.get("stage_planning") != checkpoints.CONFIG:
                raise ValueError("Checkpointing requires stage planning")
            for path in (checkpoint_dir, resume_checkpoint):
                if path:
                    checkpoints.check_path(path, env.resources)
        if budgets.evaluation_flag_cap is not None and env.config["fixture"]["mode"] != ENDLESS:
            raise ValueError("Only Endless supports an evaluation flag cap")
        self.env, self.agent, self.budgets = env, agent, budgets
        self.trajectory = trajectory
        self.on_step = on_step
        self.run_id = None
        self.observer_path = None

    def _record(self, kind, episode, **fields):
        if self.trajectory is not None:
            record = {"kind": kind, "run_id": episode.run_id, "episode_index": episode.episode_index,
                      "episode_id": episode.episode_id, **fields}
            self.trajectory.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
            self.trajectory.flush()

    def run(self, episodes=1, on_result=None):
        """Reuse this worker across resets. Stop the batch on error or lost connection."""
        if type(episodes) is not int or episodes < 1:
            raise ValueError("Expected a positive episode count")
        if self.resume_checkpoint and episodes != 1:
            raise ValueError("One branch per restore")
        self.run_id = uuid4().hex
        results = []
        try:
            for index in range(1, episodes + 1):
                result = self.run_episode(index)
                results.append(result)
                if on_result:
                    on_result(result)
                if result.outcome == "error" or result.reason == "keyboard_interrupt" or not self.env.running:
                    break
        finally:
            self.env.close()
        return results

    def run_episode(self, index):
        """Run one episode, leaving a healthy worker open for the caller."""
        if self.run_id is None:
            self.run_id = uuid4().hex
        if self.observer_path:
            self.env.observer = (self.observer_path, self.run_id)
        result = EpisodeResult(self.run_id, index)
        started = time.monotonic()
        deadline = None
        hello = obs = None
        checkpoint_info = {}
        if self.checkpoint_dir or self.resume_checkpoint:
            checkpoint_info["checkpointing"] = dict(autosave=bool(self.checkpoint_dir),
                                                    restore_requested=bool(self.resume_checkpoint))

        def record_start():
            self._record("episode_start", result, agent=self.agent.name, config=self.agent.config,
                         budgets=asdict(self.budgets), engine=hello, initial=obs, **self.env.config, **checkpoint_info)

        try:
            hello = self.env.start()
            # The pre-reset lifecycle in hello belongs to the preceding episode.
            hello.pop("state")
            started = time.monotonic()  # Exclude process startup from the episode budget.
            deadline = started + self.budgets.max_seconds
            self._parent = None
            if checkpoint_info:
                with checkpoint_operation("validation"):
                    self._compat = checkpoints.compatibility(self.env, hello)
            if self.resume_checkpoint:
                with agent_deadline(deadline):
                    self.agent.reset(index)
                imported = {}
                with checkpoint_operation("load"):
                    restored_obs, self._parent = checkpoints.restore(
                        self.resume_checkpoint, self.env, self._compat, self.agent.stage_memory,
                        result.run_id, deadline, import_log=imported)
                    if getattr(self.agent, "history", None) is not None or self.memory_mode == "required":
                        from agent_memory import companion, install
                        path = self.memory_path or companion(self.resume_checkpoint)
                        checkpoint_info["memory_status"] = "FAILED"
                        checkpoint_info.update(install(self.agent, restored_obs, self._parent, path, self.memory_mode))
                    obs = restored_obs
                checkpoint_info.update(resumed_from=self._parent, checkpoint_import=imported)
                if imported["warnings"]:
                    result.checkpoint_warnings.append(dict(operation="load", id=self._parent["id"],
                                                           warnings=imported["warnings"]))
            else:
                obs = self.env.reset(deadline=deadline)
            result.episode_id = obs["episode_id"]
            record_start()
            with agent_deadline(deadline):
                if not self.resume_checkpoint:
                    self.agent.reset(index)
                set_deadline = getattr(self.agent, "set_deadline", None)
                if set_deadline:
                    set_deadline(deadline)
            self._continuous = not self._parent or "agent_memory" in checkpoint_info
            self._play(obs, result, deadline, hello["max_step_ticks"])
        except CheckpointError as error:
            result.outcome, result.reason, result.detail = "error", error.reason, str(error)
        except KeyboardInterrupt:
            result.reason = "keyboard_interrupt"
        except AgentLimit as limit:
            result.reason = str(limit)
        except AgentError as error:
            if str(error) == "api_timeout" and deadline and time.monotonic() >= deadline:
                result.reason = "wall_limit"
            else:
                result.outcome, result.reason = "error", str(error)
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            result.reason = "wall_limit" if deadline and time.monotonic() >= deadline else "timeout"
            result.detail = str(error)
        except Exception as error:
            result.outcome = "error"
            if isinstance(error, CommandError):
                result.reason = error.code
            elif isinstance(error, (ConnectionError, ProtocolError)):
                result.reason = "communication_error"
            else:
                result.reason = type(error).__name__
            result.detail = str(error)
        finally:
            discard = getattr(self.agent, "discard_pending", None)
            if discard:
                discard()
        result.elapsed_s = time.monotonic() - started
        if obs is None:
            record_start()
        self._record("episode_end", result, result=asdict(result))
        return result

    def _play(self, obs, result, deadline, max_step_ticks):
        start_flags = obs["wave"]["flags_completed"] if self.checkpoint_dir else None
        while True:
            if result.decisions >= self.budgets.max_decisions:
                result.reason = "decision_limit"
                return
            remaining = self.budgets.max_ticks - result.ticks
            if remaining <= 0:
                result.reason = "tick_limit"
                return
            if time.monotonic() >= deadline:
                result.reason = "wall_limit"
                return
            cap = self.budgets.evaluation_flag_cap
            if cap is not None and obs["phase"] == "seed_selection" and obs["wave"]["flags_completed"] >= cap:
                if (obs["survival_stage"] * 2 != cap or obs["wave"]["spawned"] or obs["terminal"]["done"]
                        or obs["wave"]["flags_completed"] != cap):
                    raise ProtocolError("Invalid Endless cap boundary")
                result.reason = "flag_limit"
                return
            actions = self.env.get_legal_actions(deadline=deadline)
            inputs = deepcopy(obs), deepcopy(actions)
            try:
                with agent_deadline(deadline):
                    start_ns = time.perf_counter_ns()
                    decision = self.agent.decide(*inputs)
                    elapsed_ns = time.perf_counter_ns() - start_ns
            finally:
                # Include failed or interrupted attempts even without a valid decision.
                drain = getattr(self.agent, "drain_calls", None)
                if drain:
                    for call in drain():
                        result.count_call(call)
                        self._record("model_call", result, index=result.decisions + 1, **call)
            if (not isinstance(decision, Decision) or type(decision.n_ticks) is not int
                    or not 1 <= decision.n_ticks <= max_step_ticks
                    or not allowed(obs, actions, decision.action)):
                raise ValueError("Agent returned an invalid decision")
            requested = min(remaining, decision.n_ticks)
            result.decisions += 1
            result.decision_ns += elapsed_ns
            # Write before dispatch. A missing transition means no confirmed execution.
            self._record("decision", result, index=result.decisions, before=obs, legal_actions=actions,
                         action=decision.action, agent_ticks=decision.n_ticks,
                         requested_ticks=requested, decision_ns=elapsed_ns)
            if time.monotonic() >= deadline:
                result.reason = "wall_limit"
                return
            if decision.action["type"] == "fire_cob" and requested < MIN_COB_TICKS:
                if decision.n_ticks < MIN_COB_TICKS:
                    raise ValueError("Insufficient cannon aim budget")
                result.reason = "tick_limit"
                return
            step = self.env.step(decision.action, requested, deadline=deadline)
            # Environment has confirmed identity, revision and executed ticks.
            confirm = getattr(self.agent, "confirm_step", None)
            staged = bool(self.agent.config.get("stage_planning"))
            commit = (confirm(step) if staged else confirm()) if confirm else None
            result.steps += 1
            result.ticks += step["executed_ticks"]
            metadata = {}
            if commit is not None:
                metadata["plan_resolution" if staged else "plan_commit"] = commit
            if obs.get("mode") in SURVIVAL_MODES:
                metadata["episode_elapsed_s"] = time.monotonic() - (deadline - self.budgets.max_seconds)
            self._record("transition", result, index=result.steps, **step, **metadata)
            if self.on_step:
                self.on_step(obs, decision.action, step)
            obs = step["observation"]
            # Publish a newly confirmed handoff before flag_limit or any next decision.
            if self.checkpoint_dir and obs["phase"] == "seed_selection":
                started = deadline - self.budgets.max_seconds
                with checkpoint_operation("save"):
                    saved = checkpoints.save(self.checkpoint_dir, self.env, self._compat, obs,
                                             self.agent.stage_memory, result, start_flags, self._parent,
                                             started, deadline)
                if saved["manifest"].get("warnings"):
                    result.checkpoint_warnings.append(dict(operation="save", id=saved["id"],
                                                           warnings=saved["manifest"]["warnings"]))
                self._record("checkpoint_saved", result, checkpoint=saved,
                             episode_elapsed_s=time.monotonic()-started)
                if self._continuous and getattr(self.agent, "history", None) is not None:
                    from agent_memory import build, companion, publish
                    with checkpoint_operation("save"):
                        envelope = build(Path(self.trajectory.name), saved, live=self.agent.history)
                        publish(companion(self.checkpoint_dir / saved["id"]), envelope)
            if obs["terminal"]["done"]:
                result.outcome = obs["terminal"]["outcome"]
                result.reason = "terminal"
                return
