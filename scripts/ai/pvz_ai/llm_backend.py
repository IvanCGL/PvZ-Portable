"""Local API transport. Only the Swift helper knows Apple's model SDK."""

from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Protocol

from .transport import ProtocolError, finite_number, unique_object


class Backend(Protocol):
    config: dict

    def generate(self, inputs: dict) -> dict:
        """Return visible output and optional usage, or raise BackendError."""
        ...


class BackendError(Exception):
    """A stable public code plus optional SDK preflight diagnostics."""

    def __init__(self, code, budget=None, *, error_details=None):
        super().__init__(code)
        self.budget = budget
        self.error_details = error_details


def strict_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=finite_number,
                      parse_float=finite_number)


@dataclass(frozen=True)
class FoundationModels:
    api_address: str
    model: str
    timeout_seconds: float
    temperature: float
    max_output_tokens: int

    @classmethod
    def load(cls, path):
        try:
            return cls(**strict_json(Path(path).read_text(encoding="utf-8")))
        except (TypeError, ProtocolError, json.JSONDecodeError) as exc:
            raise ValueError("Expected the five fields in llm.example.json") from exc

    def __post_init__(self):
        if self.model != "SystemLanguageModel.default":
            raise ValueError("This adapter supports SystemLanguageModel.default")
        if (not isinstance(self.api_address, str) or not Path(self.api_address).is_file()
                or not os.access(self.api_address, os.X_OK)):
            raise ValueError("Build the local Foundation Models helper and check api_address")
        for value, limit in ((self.timeout_seconds, 120), (self.temperature, 1)):
            if type(value) not in (int, float) or not 0 < value <= limit or not math.isfinite(value):
                raise ValueError("Expected timeout in (0,120] and temperature in (0,1]")
        if type(self.max_output_tokens) is not int or not 1 <= self.max_output_tokens <= 256:
            raise ValueError("max_output_tokens must be an integer in [1,256]")

    @property
    def config(self):
        return {"backend": "apple_foundation_models", **asdict(self)}

    def generate(self, inputs):
        return self._request(inputs, measure_only=False)

    def measure(self, inputs):
        """Count a prospective request without invoking generation."""
        return self._request(inputs, measure_only=True)["budget"]

    def _request(self, inputs, measure_only):
        request = dict(inputs, measure_only=measure_only, model=self.model, temperature=self.temperature,
                       max_output_tokens=self.max_output_tokens)
        try:
            process = subprocess.run(
                [str(Path(self.api_address).resolve())],
                input=json.dumps(request, allow_nan=False).encode(),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=self.timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise BackendError("api_timeout") from exc
        except OSError as exc:
            raise BackendError("api_transport") from exc
        if process.returncode:
            raise BackendError("api_process_exit")
        if len(process.stdout) > 16384:
            raise BackendError("api_response_size")
        try:
            response = strict_json(process.stdout.decode())
        except (ValueError, ProtocolError, RecursionError) as exc:
            raise BackendError("api_invalid_response") from exc
        if not isinstance(response, dict):
            raise BackendError("api_invalid_response")
        if "error" in response:
            code = response["error"]
            if code not in ("unsupported_model", "model_unavailable", "invalid_request", "context_limit",
                            "context_budget", "context_unavailable", "rate_limited", "refusal", "decoding_failure",
                            "unsupported_guide", "unsupported_locale", "api_error"):
                code = "api_error"
            raise BackendError(code, response.get("budget"))
        if not isinstance(response.get("budget"), dict):
            raise BackendError("missing_context_budget")
        if not measure_only and not isinstance(response.get("output"), str):
            raise BackendError("api_invalid_response")
        return response
