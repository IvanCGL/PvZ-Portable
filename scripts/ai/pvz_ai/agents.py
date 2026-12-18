"""Policies only see the current public snapshot and the worker's legal choices."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import random
from typing import Protocol

from .protocol import SURVIVAL_MODES, MIN_COB_TICKS, select_action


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

    # Engineering controller only. Never included in the model prompt.
    decks = (("sunflower", "peashooter", "lily_pad", "repeater", "wall_nut", "cherry_bomb",
              "torchwood", "snow_pea", "pumpkin", "melon_pult"),
             ("twin_sunflower", "pumpkin", "melon_pult", "winter_melon", "repeater",
              "snow_pea", "lily_pad", "peashooter", "torchwood", "wall_nut"))

    def __init__(self):
        self.config = {"wait_ticks": 80, "finishing_ticks": 1000, "sunflower_columns": 1}

    def reset(self, episode_index):
        pass

    def decide(self, observation, legal_actions):
        if observation["phase"] == "seed_selection":
            # Use a short first step to exercise the in-flight, wait-only boundary.
            return Decision(select_action(self.decks[observation["survival_stage"] % 2]), 1)
        for action in legal_actions:
            if action["type"] == "collect_sun":
                return Decision(action, 1)
        plants = [a for a in legal_actions if a["type"] == "plant"]
        if plants:
            choice = plants[0] if observation["adventure_level"] == 1 else self._defend(observation, plants)
            if choice:
                return Decision(choice, 1)
        key = "finishing_ticks" if observation["phase"] in ("finishing", "stage_transition", "starting") else "wait_ticks"
        return Decision(next(a for a in legal_actions if a["type"] == "wait"), self.config[key])

    def _defend(self, obs, plants):
        seeds = {p["slot"]: p["seed"] for p in obs["seed_packets"]}
        options = defaultdict(list)
        for action in plants:
            options[seeds[action["slot"]]].append(action)
        enemies = sorted((z for z in obs["zombies"] if z.get("side") != "friendly"
                          and z["state"] in ("walking", "eating", "rising")),
                         key=lambda z: z["body_col"])
        if obs["adventure_level"] == 21 or obs.get("mode") in SURVIVAL_MODES:
            return self._pool(obs, options, enemies)
        shooters = Counter(p["row"] for p in obs["plants"] if p["type"] == "peashooter")
        peas = options["peashooter"]
        exposed = next((z for z in enemies if not shooters[z["row"]]), None)
        if exposed:
            # Reserve sun for the first defender in the most exposed lane.
            return next((a for a in peas if a["row"] == exposed["row"]), None)

        flowers = [a for a in options["sunflower"] if a["col"] < self.config["sunflower_columns"]]
        if flowers:
            return min(flowers, key=lambda a: a["col"])

        # Compare cell centers with body centers on the same column axis.
        def crowd(a):
            return sum(abs(z["row"] - a["row"]) <= 1 and abs(z["body_col"] - a["col"]) < 1.125
                       for z in enemies)

        cherry = max(options["cherry_bomb"], key=crowd, default=None)
        if cherry and crowd(cherry) >= 2:
            return cherry
        for enemy in enemies:
            if 4 <= enemy["body_col"] < 5:
                wall = next((a for a in options["wall_nut"] if a["row"] == enemy["row"]
                             and a["col"] == 4), None)
                if wall:
                    return wall
        if peas:
            pressure = Counter(z["row"] for z in enemies)
            return min(peas, key=lambda a: (shooters[a["row"]], -pressure[a["row"]], a["col"]))

    def _pool(self, obs, options, enemies):
        obs = dict(obs, plants=[p for p in obs["plants"] if p.get("working", p.get("state") != "squished")])
        rows = range(obs["board"]["rows"])
        water = {r for r in rows if obs["board"]["terrain"][r][0] == "water"}
        strength = Counter()
        flowers = 0
        for p in obs["plants"]:
            if p["type"] in ("peashooter", "repeater", "gatling_pea"):
                strength[p["row"]] += {"peashooter": 1, "repeater": 2, "gatling_pea": 4}[p["type"]]
            flowers += p["type"] == "sunflower"
        pressure = Counter(z["row"] for z in enemies)

        def defender(row):
            # Prefer an affordable shooter on an existing support. Otherwise prepare a water cell.
            for seed in ("repeater", "peashooter", "lily_pad"):
                target = next((a for a in options[seed] if a["row"] == row and a["col"] <= 4), None)
                if target is not None:
                    return target

        for z in enemies:
            if not strength[z["row"]]:
                return defender(z["row"])
        if obs.get("loadout_control") == "agent":
            # Exercise the armor layer on an occupied water cell near a handoff.
            if obs["survival_stage"] or obs["wave"]["spawned"] >= 9:
                for target in options["pumpkin"]:
                    r, c = target["row"], target["col"]
                    if r in water and obs["board"]["occupancy"][r][c]["main"]:
                        return target
            if obs["survival_stage"]:
                present = {p["type"] for p in obs["plants"]}
                for seed in ("twin_sunflower", "snow_pea", "torchwood", "melon_pult", "winter_melon"):
                    if seed in present or seed == "melon_pult" and "winter_melon" in present:
                        continue
                    if not any(p["seed"] == seed for p in obs["seed_packets"]):
                        continue
                    if options[seed]:
                        return options[seed][0]
                    if seed in ("snow_pea", "torchwood", "melon_pult") and min(strength[r] for r in rows):
                        return None  # Save for this coverage case once all lanes have fire.
        if obs.get("mode") in SURVIVAL_MODES and flowers >= 5:
            # Exercise both native upgrade paths when offered by the bank.
            for seed in ("cattail", "gatling_pea"):
                if options[seed]:
                    return options[seed][0]
        if flowers < 7:
            flower = min((a for a in options["sunflower"] if a["row"] not in water and a["col"] < 2),
                         key=lambda a: a["col"], default=None)
            if flower:
                return flower

        for z in enemies:
            if z["body_col"] < 5.5:
                wall = max((a for a in options["wall_nut"] if a["row"] == z["row"]
                            and a["col"] <= z["body_col"]), key=lambda a: a["col"], default=None)
                if wall:
                    return wall
        for row in sorted(rows, key=lambda r: (strength[r], -pressure[r], r in water, r)):
            if strength[row] < 4:
                target = defender(row)
                if target:
                    return target
        return None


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
        if observation["phase"] == "seed_selection":
            spec = observation["seed_selection"]
            seeds = [c["seed"] for c in spec["candidates"] if c["available"]]
            chosen = self.rng.sample(seeds, spec["count"])
            if "imitater" in chosen:
                copy = next(c for c in spec["candidates"] if c["seed"] == "imitater")
                chosen[chosen.index("imitater")] += ":" + self.rng.choice(
                    [t["seed"] for t in copy["targets"] if t["available"]])
            return Decision(select_action(chosen), 1000)
        action = self.rng.choice(legal_actions)
        key = "wait_range" if action["type"] == "wait" else "action_range"
        ticks = self.rng.randint(*self.config[key])
        return Decision(action, max(MIN_COB_TICKS, ticks) if action["type"] == "fire_cob" else ticks)
