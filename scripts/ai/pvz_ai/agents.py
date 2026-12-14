"""Policies only see the current public snapshot and the worker's legal choices."""

from collections import Counter, defaultdict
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
        self.config = {"wait_ticks": 80, "finishing_ticks": 1000, "sunflower_columns": 1}

    def reset(self, episode_index):
        pass

    def decide(self, observation, legal_actions):
        for action in legal_actions:
            if action["type"] == "collect_sun":
                return Decision(action, 1)
        plants = [a for a in legal_actions if a["type"] == "plant"]
        if plants:
            choice = plants[0] if observation["adventure_level"] == 1 else self._defend(observation, plants)
            if choice:
                return Decision(choice, 1)
        key = "finishing_ticks" if observation["phase"] == "finishing" else "wait_ticks"
        return Decision(next(a for a in legal_actions if a["type"] == "wait"), self.config[key])

    def _defend(self, obs, plants):
        seeds = {p["slot"]: p["seed"] for p in obs["seed_packets"]}
        options = defaultdict(list)
        for action in plants:
            options[seeds[action["slot"]]].append(action)
        enemies = sorted((z for z in obs["zombies"] if z["state"] in ("walking", "eating")),
                         key=lambda z: z["x_px"])
        shooters = Counter(p["row"] for p in obs["plants"] if p["type"] == "peashooter")
        peas = options["peashooter"]
        exposed = next((z for z in enemies if not shooters[z["row"]]), None)
        if exposed:
            # Reserve sun for the first defender in the most exposed lane.
            return next((a for a in peas if a["row"] == exposed["row"]), None)

        flowers = [a for a in options["sunflower"] if a["col"] < self.config["sunflower_columns"]]
        if flowers:
            return min(flowers, key=lambda a: a["col"])

        # Rank legal cells by the nearby visible crowd on the 80-pixel day grid.
        def crowd(a):
            return sum(abs(z["row"] - a["row"]) <= 1 and abs(z["x_px"] - (80 * a["col"] + 40)) < 90
                       for z in enemies)

        cherry = max(options["cherry_bomb"], key=crowd, default=None)
        if cherry and crowd(cherry) >= 2:
            return cherry
        for enemy in enemies:
            if enemy["x_px"] < 440:
                wall = next((a for a in options["wall_nut"] if a["row"] == enemy["row"]
                             and a["col"] == 4), None)
                if wall:
                    return wall
        if peas:
            pressure = Counter(z["row"] for z in enemies)
            return min(peas, key=lambda a: (shooters[a["row"]], -pressure[a["row"]], a["col"]))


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
