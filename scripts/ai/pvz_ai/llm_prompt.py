"""Versioned model input. Only explicitly selected public observation fields enter the prompt."""

import json

VERSION = "adventure-1.1-v1"
MIN_TICKS, MAX_TICKS = 100, 1000
INSTRUCTIONS = """Play the actual Adventure 1-1 lawn defense game. Win by completing the tutorial
and surviving every wave. Zombies move left toward the house. Peashooters fire to the right
in their row. Row and column indices start at zero. The tutorial requires two plants before
waves begin. Defeat occurs if a zombie gets into the house. A mower is single use.
Plant uses a seed slot, spends sun and starts cooldown. Active cards may still be unaffordable.
Collect_sun picks up one token before it expires. Sun in flight is pending and counts toward
purchases. Uncollected tokens give no income. Wait does nothing except pass time.
Choose one key from legal_actions and an integer n_ticks. The action executes once immediately,
then time advances by up to n_ticks (100 ticks per second). Time is frozen between decisions.
Longer intervals allow more time for changes before the next choice. The runner can shorten
a step at a budget or phase boundary. Finishing is reward settlement, which also takes time.
Return only choice and n_ticks. No explanation."""


def build_input(observation, actions, remaining_calls):
    state = {key: observation[key] for key in (
        "phase", "tick", "tutorial", "sun", "seed_packets", "plants", "zombies",
        "collectible_sun", "mowers", "wave")}
    board = observation["board"]
    state["board"] = {key: board[key] for key in ("rows", "cols", "terrain")}
    choices = {f'{action["type"]}_{i}': action for i, action in enumerate(actions)}
    prompt = json.dumps({"state": state, "legal_actions": choices, "calls_left_including_this": remaining_calls,
                         "n_ticks_range": [MIN_TICKS, MAX_TICKS]}, separators=(",", ":"), allow_nan=False)
    return {"instructions": INSTRUCTIONS, "prompt": prompt, "choices": list(choices),
            "min_ticks": MIN_TICKS, "max_ticks": MAX_TICKS}
