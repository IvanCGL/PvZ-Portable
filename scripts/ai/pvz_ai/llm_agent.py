"""One indexed action per request, with an optional confirmation-bound plan."""

import time

from .agents import AgentError, AgentLimit, Decision
from .llm_backend import BackendError, Backend, strict_json
from .llm_prompt import VERSIONS, ENCODING, MIN_TICKS, SHOVEL_MIN_TICKS, MAX_TICKS, PLAN_LIMIT, build_input
from .stage_plan import CONFIG, StageMemory, validate_update
from .transport import ProtocolError
from .protocol import select_action, valid_deck


def parse_output(text, actions, planning=False, *, seed_ids=None, stage_planning=False, journal=False):
    try:
        answer = strict_json(text)
    except (ValueError, ProtocolError, RecursionError) as exc:
        raise AgentError("invalid_json") from exc
    if not isinstance(answer, dict):
        raise AgentError("invalid_shape")
    if journal:
        from journal_contract import valid
        if not stage_planning or "journal" not in answer or not valid(answer.pop("journal")):
            raise AgentError("invalid_journal")
    if stage_planning:
        if planning or "stage_plan" not in answer:
            raise AgentError("invalid_shape")
        update = answer.pop("stage_plan")
        validate_update(update, seed_ids is not None)
    if seed_ids is not None:
        if set(answer) != {"seeds", "n_ticks"} or planning:
            raise AgentError("invalid_shape")
        if not valid_deck(answer["seeds"], full=True) or not set(answer["seeds"]) <= set(seed_ids):
            raise AgentError("invalid_seeds")
        if type(answer["n_ticks"]) is not int or not MIN_TICKS <= answer["n_ticks"] <= MAX_TICKS:
            raise AgentError("invalid_ticks")
        return Decision(select_action(answer["seeds"]), answer["n_ticks"]), update if stage_planning else None
    if planning and "plan" not in answer:
        raise AgentError("missing_plan")
    if set(answer) != ({"choice", "n_ticks", "plan"} if planning else {"choice", "n_ticks"}):
        raise AgentError("invalid_shape")
    choice = answer["choice"]
    if type(choice) is not int or not 0 <= choice < len(actions):
        raise AgentError("invalid_choice")
    ticks = answer["n_ticks"]
    minimum = SHOVEL_MIN_TICKS if actions[choice]["type"] == "shovel" else MIN_TICKS
    if type(ticks) is not int or not minimum <= ticks <= MAX_TICKS:
        raise AgentError("invalid_ticks")
    plan = answer.get("plan")
    if planning:
        if not isinstance(plan, str) or not plan.isprintable():
            raise AgentError("invalid_plan")
        if len(plan) > PLAN_LIMIT:
            raise AgentError("plan_too_long")
    return Decision(actions[choice], ticks), update if stage_planning else plan


class LLMAgent:
    name = "llm"

    def __init__(self, backend: Backend, max_calls=90, max_retries=1, *, planning=False, variant="baseline",
                 stage_planning=False, formation=None, decision_journal=False, spatial_history=False, melon_range=False):
        if type(max_calls) is not int or max_calls < 1:
            raise ValueError("max_calls must be a positive integer")
        if type(max_retries) is not int or not 0 <= max_retries <= 2:
            raise ValueError("max_retries must be 0, 1 or 2")
        if type(planning) is not bool:
            raise ValueError("planning must be a boolean")
        if variant not in VERSIONS or (variant != "baseline" and planning):
            raise ValueError("Unknown prompt variant or unsupported planning mode")
        if type(stage_planning) is not bool or stage_planning and (
                planning or variant != "baseline" or max_retries or backend.config["backend"] != "codex_cli"):
            raise ValueError("Stage planning requires Codex, baseline and zero retries")
        self.backend = backend
        self.variant = variant
        self.config = {**backend.config, "prompt_version": VERSIONS[variant], "state_encoding": ENCODING,
                       "planning": planning, "plan_limit": PLAN_LIMIT if planning else 0,
                       "max_calls": max_calls, "max_retries": max_retries,
                       "min_ticks": MIN_TICKS, "max_ticks": MAX_TICKS}
        if stage_planning:
            self.config["stage_planning"] = dict(CONFIG)
        if decision_journal:
            from journal_contract import CONFIG as journal_config
            if not stage_planning:
                raise ValueError("journal requires stage planning")
            self.config["journal"] = dict(journal_config)
        if spatial_history or melon_range:
            from spatial_history import VERSION, RANGE
            if not stage_planning:
                raise ValueError("Public evidence requires staged play")
            if spatial_history:
                self.config["spatial_history"] = VERSION
            if melon_range:
                self.config["melon_range"] = RANGE
        self.formation = formation
        if formation is not None:
            if not stage_planning:
                raise ValueError("Formation review requires stage planning")
            self.config["formation_review"] = formation.profile
        self.reset(1)

    def reset(self, episode_index):
        if self.config.get("continuous_strategy"):
            from strategy_memory import StrategyMemory
            self.strategy = StrategyMemory(self.config.get("milestone"))
        self.history = None
        if "spatial_history" in self.config:
            from spatial_history import History
            self.history = History()
        self._last_events = ()
        self._previous = self._mechanics_pending = None
        self.calls = 0
        self._records = []
        self.stage_memory = StageMemory() if "stage_planning" in self.config else None
        if self.formation:
            self.formation.reset()
        self._review_pending = None
        self.plan = "" if self.config["planning"] else None
        self._pending = None

    def discard_pending(self):
        self._mechanics_pending = None
        self._pending = None
        self._review_pending = None
        if self.stage_memory:
            self.stage_memory.pending = None

    def confirm_step(self, step=None):
        """Only the runner calls this, after a validated step."""
        if self.stage_memory:
            pending, self._review_pending = self._review_pending, None
            resolution = self.stage_memory.confirm(step)
            if "mechanics" in self.config:
                self._last_events = step["events"]
                if resolution:
                    self._previous = self._mechanics_pending, resolution["committed"]
                self._mechanics_pending = None
            if resolution and pending and self.config.get("continuous_strategy"):
                self.strategy.confirm(*pending, step, self._strategy_reply, resolution)
            if resolution and pending and self.history:
                self.history.confirm(pending[0],step)
            if resolution and pending and self.formation:
                self.formation.confirm(*pending, step)
            return resolution
        if self._pending is None:
            return None
        self.plan, self._pending = self._pending, None
        return {"call": self.calls, "plan": self.plan}

    def drain_calls(self):
        records, self._records = self._records, []
        return records

    def prepare_input(self, observation, legal_actions, remaining, prior):
        """Build the current request without dispatching it or charging a call."""
        memory = self.stage_memory
        inputs = build_input(observation, legal_actions, remaining, prior, variant=self.variant,
                             memory=memory.context() if memory else None,
                             formation=self.formation,
                             experience=self.config.get("action_experience", {}).get("text"))
        if self.history or "melon_range" in self.config:
            from spatial_history import augment
            inputs = augment(inputs,self.config,observation,self.history)
        if "journal" in self.config:
            from journal_contract import attach
            inputs = attach(inputs)
        if self.config.get("continuous_strategy"):
            inputs = self.strategy.attach(inputs, observation, self.history)
        if "mechanics" in self.config:
            from knowledge.integration import inject
            inputs = inject(inputs, self.config["mechanics"], observation, self._last_events,
                            memory.preview, legal_actions, self._previous)
            self._mechanics_pending = observation
        if self.formation and self.formation.profile.get("experience_transfer") and observation["phase"] == "seed_selection":
            from experience_transfer import verify_selection
            verify_selection(self.config, inputs, observation)
        return inputs

    def decide(self, observation, legal_actions):
        self._pending = None
        self._review_pending = None
        planning = self.config["planning"]
        memory = self.stage_memory
        if memory is not None:
            memory.pending = None
            memory.observe(observation)
        prior = self.plan if planning else None
        for attempt in range(1, self.config["max_retries"] + 2):
            remaining = self.config["max_calls"] - self.calls
            if remaining <= 0:
                raise AgentLimit("call_limit")
            inputs = self.prepare_input(observation, legal_actions, remaining, prior)
            self.calls += 1
            record = {"call": self.calls, "attempt": attempt, "input": inputs, "legal_actions": legal_actions,
                      "plan_before": prior, "plan_proposed": None, "budget": None,
                      "output": None, "usage": None, "error": "interrupted"}
            if memory:
                record.update(plan_before=memory.plan, plan_stage=memory.plan_stage, seen_preview=memory.preview)
            start = time.perf_counter_ns()
            try:
                response = self.backend.generate(inputs)
                record["budget"] = response.get("budget")
                record["output"] = response["output"]
                usage = response.get("usage")
                if isinstance(usage, dict):
                    record["usage"] = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")
                                       if type(usage.get(k)) is int and usage[k] >= 0} or None
                action_output = response["output"]
                if self.config.get("continuous_strategy"):
                    import json
                    self._strategy_reply = strict_json(action_output)
                    auxiliary = {"strategy"}
                    if inputs.get("milestone"):
                        auxiliary.add("milestone")
                    action_output = json.dumps({k:v for k,v in self._strategy_reply.items() if k not in auxiliary})
                decision, proposal = parse_output(action_output, legal_actions, planning,
                                                  seed_ids=inputs.get("seed_ids"), stage_planning=memory is not None,
                                                  journal="journal" in self.config)
                record["plan_proposed"] = proposal
                if memory:
                    memory.propose(observation, self.calls, proposal)
                    if self.formation or self.history:
                        self._review_pending = (observation, decision.action)
                else:
                    self._pending = proposal
                record["error"] = None
                return decision
            except (BackendError, AgentError) as exc:
                code = str(exc)
                if isinstance(exc, BackendError):
                    record["budget"] = exc.budget
                    if exc.error_details:
                        record["error_details"] = exc.error_details
                record["error"] = code
                retryable = isinstance(exc, AgentError) or code in (
                    "api_timeout", "api_transport", "api_error", "decoding_failure")
                if not retryable or attempt > self.config["max_retries"]:
                    raise AgentError(code) from exc
            finally:
                record["elapsed_ns"] = time.perf_counter_ns() - start
                self._records.append(record)
