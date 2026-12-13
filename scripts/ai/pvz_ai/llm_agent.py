"""A stateless-per-turn language policy with bounded, observable attempts."""

import time

from .agents import AgentError, AgentLimit, Decision
from .llm_backend import Backend, BackendError, strict_json
from .llm_prompt import VERSION, MIN_TICKS, MAX_TICKS, build_input
from .transport import ProtocolError


def parse_output(text, choices, actions):
    try:
        answer = strict_json(text)
    except (ValueError, ProtocolError, RecursionError) as exc:
        raise AgentError("invalid_json") from exc
    if not isinstance(answer, dict) or set(answer) != {"choice", "n_ticks"}:
        raise AgentError("invalid_shape")
    if answer["choice"] not in choices:
        raise AgentError("invalid_choice")
    ticks = answer["n_ticks"]
    if type(ticks) is not int or not MIN_TICKS <= ticks <= MAX_TICKS:
        raise AgentError("invalid_ticks")
    return Decision(actions[choices.index(answer["choice"])], ticks)


class LLMAgent:
    name = "llm"

    def __init__(self, backend: Backend, max_calls=90, max_retries=1):
        if type(max_calls) is not int or max_calls < 1:
            raise ValueError("max_calls must be a positive integer")
        if type(max_retries) is not int or not 0 <= max_retries <= 2:
            raise ValueError("max_retries must be 0, 1 or 2")
        self.backend = backend
        self.config = {**backend.config, "prompt_version": VERSION, "max_calls": max_calls,
                       "max_retries": max_retries, "min_ticks": MIN_TICKS, "max_ticks": MAX_TICKS}
        self.reset(1)

    def reset(self, episode_index):
        self.calls = 0
        self._records = []

    def drain_calls(self):
        records, self._records = self._records, []
        return records

    def decide(self, observation, legal_actions):
        for attempt in range(1, self.config["max_retries"] + 2):
            remaining = self.config["max_calls"] - self.calls
            if remaining <= 0:
                raise AgentLimit("call_limit")
            inputs = build_input(observation, legal_actions, remaining)
            self.calls += 1
            record = {"call": self.calls, "attempt": attempt, "input": inputs,
                      "output": None, "usage": None, "error": "interrupted"}
            start = time.perf_counter_ns()
            try:
                response = self.backend.generate(inputs)
                record["output"] = response["output"]
                usage = response.get("usage")
                if isinstance(usage, dict):
                    record["usage"] = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")
                                       if type(usage.get(k)) is int and usage[k] >= 0} or None
                decision = parse_output(response["output"], inputs["choices"], legal_actions)
                record["error"] = None
                return decision
            except (BackendError, AgentError) as exc:
                code = str(exc)
                record["error"] = code
                retryable = isinstance(exc, AgentError) or code in (
                    "api_timeout", "api_transport", "api_error", "decoding_failure")
                if not retryable or attempt > self.config["max_retries"]:
                    raise AgentError(code) from exc
            finally:
                record["elapsed_ns"] = time.perf_counter_ns() - start
                self._records.append(record)
