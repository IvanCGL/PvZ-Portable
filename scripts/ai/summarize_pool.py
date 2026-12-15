#!/usr/bin/env python3
"""Report confirmed placements and model costs in single-episode pool traces."""

import argparse
from collections import Counter
import json
from pathlib import Path

from read_trajectory import check, read_episodes


def summarize(path):
    with path.open(encoding="utf-8") as stream:
        result, = read_episodes(stream)
    actions, seeds, sun = Counter(), Counter(), Counter()
    lanes = [0] * 6
    first = None
    calls_ns = 0
    peaks = []
    first_option = opportunities = 0
    shooter_windows = collections_available = max_funds = 0
    at_fifty = Counter()
    shooters = {"peashooter", "repeater"}
    with path.open(encoding="utf-8") as stream:
        start = json.loads(next(stream))
        check(start["fixture"]["level"] == 21 and start["agent"] == "llm", "Expected pool LLM trace")
        end = start["initial"]
        for row in map(json.loads, stream):
            if row["kind"] == "model_call":
                calls_ns += row["elapsed_ns"]
                peaks.append((row.get("usage") or {}).get("total_tokens"))
            elif row["kind"] == "decision":
                decision = row
            elif row["kind"] == "transition":
                end = row["observation"]
                # A chosen but unacknowledged action never counts as a placement.
                action, before = decision["action"], decision["before"]
                choices = decision["legal_actions"]
                cards = before["seed_packets"]
                shooter_windows += any(a["type"] == "plant" and cards[a["slot"]]["seed"] in shooters
                                       for a in choices)
                can_collect = any(a["type"] == "collect_sun" for a in choices)
                collections_available += can_collect
                funds = before["sun"]["balance"] + before["sun"]["pending"]
                max_funds = max(max_funds, funds)
                if funds == 50 and can_collect:
                    at_fifty[action["type"]] += 1
                actions[action["type"]] += 1
                if action["type"] != "plant":
                    continue
                packet = cards[action["slot"]]
                seed = packet["seed"]
                seeds[seed] += 1
                sun[seed] += packet["cost_sun"]
                targets = [a for a in choices if a.get("slot") == action["slot"]]
                if len(targets) > 1:
                    opportunities += 1
                    first_option += int(targets[0] == action)
                if seed in shooters:
                    lanes[action["row"]] += 1
                    if first is None:
                        first = dict(index=decision["index"], tick=before["tick"], row=action["row"],
                                     col=action["col"], seed=seed)
    count = result["steps"]
    check(sum(actions.values()) == count, "Unconfirmed action count")
    return dict(**result, prompt=start["config"]["prompt_version"], wave=end["wave"] if end else None,
                actions=actions, fractions={k: round(v / count, 4) for k, v in actions.items()},
                plants=seeds, sun_spent=sun, first_shooter=first, shooters_by_lane=lanes,
                shooter_windows=shooter_windows, collect_windows=collections_available, max_funds=max_funds,
                choices_at_50_with_sun=at_fifty,
                first_target=[first_option, opportunities], call_seconds=calls_ns / 1e9,
                mean_call_ms=calls_ns / 1e6 / len(peaks) if peaks else None,
                peak_tokens=max(peaks) if peaks and None not in peaks else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    for path in parser.parse_args().paths:
        print(json.dumps(summarize(path), allow_nan=False))
