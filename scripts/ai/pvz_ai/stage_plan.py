"""Bounded controller memory, separate from the game and CLI session."""

from copy import deepcopy
import re

from .agents import AgentError


FIELDS = ("target_lineup", "stage_goal", "build_order", "rethink_if")
FIELD_LIMIT = 300
PROMPT_VERSION = "pool-stage-memory-v1"
SCHEMA_VERSION = "stage-plan-v1"
CONFIG = dict(prompt_version=PROMPT_VERSION, schema_version=SCHEMA_VERSION,
              field_limit=FIELD_LIMIT, total_limit=FIELD_LIMIT * len(FIELDS))
# The per-field caps also enforce the total without a cross-property constraint.
TEXT_PATTERN = rf"^[^\x00-\x1f\x7f-\x9f]{{1,{FIELD_LIMIT}}}$"
TEMP_REFERENCE = re.compile(r"\b(?:choices?|slots?)\s*(?:#|:|=|index)?\s*\d|(?:卡槽|槽位|选项)\s*\d", re.I)


def update_schema(choosing):
    plan = {"type": "object", "additionalProperties": False, "required": list(FIELDS),
            "properties": {k: {"type": "string", "pattern": TEXT_PATTERN} for k in FIELDS}}
    if choosing:
        return plan
    return {"anyOf": [{"type": "null"}, {"type": "string", "enum": ["clear"]}, plan]}


def validate_update(value, choosing):
    if not choosing and (value is None or value == "clear"):
        return
    if not isinstance(value, dict) or value.keys() != set(FIELDS):
        raise AgentError("invalid_stage_plan")
    for text in value.values():
        if not isinstance(text, str) or not text.strip():
            raise AgentError("invalid_stage_plan")
        if len(text) > FIELD_LIMIT:
            raise AgentError("stage_plan_too_long")
        if (not re.fullmatch(TEXT_PATTERN, text) or not text.isprintable()
                or TEMP_REFERENCE.search(text)):
            raise AgentError("invalid_stage_plan")


class StageMemory:
    """One public chooser record and at most one committed intention per episode."""

    def __init__(self):
        self.episode = None
        self.preview = None
        self.plan = None
        self.plan_stage = None
        self.pending = None

    def observe(self, obs):
        episode, stage = obs["episode_id"], obs["survival_stage"]
        if episode != self.episode:
            self.episode = episode
            self.plan = self.plan_stage = self.preview = self.pending = None
        if self.preview and self.preview["stage"] != stage:
            self.preview = None
        if obs["phase"] == "seed_selection":
            self.preview = dict(episode_id=episode, stage=stage, source="seed_selection",
                                tick=obs["tick"], revision=obs["revision"],
                                enemy_preview=deepcopy(obs["seed_selection"]["enemy_preview"]))

    def context(self):
        prior = None if self.plan is None else dict(stage=self.plan_stage, intent=self.plan)
        return deepcopy(dict(seen_preview=self.preview, prior_plan=prior))

    def propose(self, obs, call, value):
        self.pending = (obs["episode_id"], obs["revision"], obs["survival_stage"], call, deepcopy(value))

    def confirm(self, step):
        """Resolve exactly once, only after Environment has checked this reply."""
        if self.pending is None:
            return None
        episode, revision, stage, call, value = self.pending
        self.pending = None
        obs = step["observation"]
        if episode != self.episode or obs["episode_id"] != episode or obs["revision"] != revision + 1:
            raise ValueError("Plan confirmation mismatched the pending decision")
        cancelled = any(e["type"] == "cob_cancelled" for e in step["events"])
        operation = "keep" if value is None else "clear" if value == "clear" else "replace"
        committed = not cancelled and operation != "keep"
        if committed:
            self.plan = value if operation == "replace" else None
            self.plan_stage = stage if operation == "replace" else None
        self.observe(obs)
        return dict(call=call, operation=operation, committed=committed, cancelled=cancelled,
                    stage=stage, revision=obs["revision"], tick=obs["tick"])
