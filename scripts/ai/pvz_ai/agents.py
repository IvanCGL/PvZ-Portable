"""Policies only see the current public snapshot and the worker's legal choices."""

from dataclasses import dataclass
import random
from typing import Protocol


class AgentLimit(Exception):
    """An explicit policy or runner budget ended the episode."""


class AgentError(Exception):
    """A policy could not produce a usable decision."""


@dataclass(frozen=True)
class Decision:
    action: dict
    n_ticks: int


class Agent(Protocol):
    name: str
    config: dict  # JSON-serializable policy parameters

    def reset(self, episode_index: int) -> None:
        """Clear per-episode memory. Episode indices start at one."""
        ...

    def decide(self, observation: dict, legal_actions: list) -> Decision:
        ...


class RuleAgent:
    name = "rule"

    def __init__(self):
        self.config = {"wait_ticks": 80, "finishing_ticks": 1000}

    def reset(self, episode_index):
        pass

    def decide(self, observation, legal_actions):
        for kind in ("collect_sun", "plant", "wait"):
            for action in legal_actions:
                if action["type"] == kind:
                    if kind != "wait":
                        return Decision(action, 1)
                    key = "finishing_ticks" if observation["phase"] == "finishing" else "wait_ticks"
                    return Decision(action, self.config[key])
        raise ValueError("No supported legal action")


class RandomAgent:
    name = "random"

    def __init__(self, seed=None):
        if seed is None:
            seed = random.SystemRandom().getrandbits(53)
        self.config = {"seed": seed, "wait_range": [40, 160], "action_range": [1, 10]}

    def reset(self, episode_index):
        # Only controls this policy, never engine randomness.
        self.rng = random.Random(self.config["seed"] + episode_index - 1)

    def decide(self, observation, legal_actions):
        action = self.rng.choice(legal_actions)
        key = "wait_range" if action["type"] == "wait" else "action_range"
        return Decision(action, self.rng.randint(*self.config[key]))
