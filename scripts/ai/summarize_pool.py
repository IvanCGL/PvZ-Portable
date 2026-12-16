#!/usr/bin/env python3
"""Report confirmed placements and model costs in single-episode pool traces."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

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
    at_shooter = Counter()
    balances, latencies, sessions = [], [], set()
    tick_requests = Counter()
    extra_usage = {"cached_input_tokens": 0, "reasoning_output_tokens": 0}
    shooters = {"peashooter", "repeater"}
    with path.open(encoding="utf-8") as stream:
        start = json.loads(next(stream))
        check(start["fixture"]["level"] == 21 and start["agent"] == "llm", "Expected pool LLM trace")
        end = start["initial"]
        for row in map(json.loads, stream):
            if row["kind"] == "model_call":
                calls_ns += row["elapsed_ns"]
                latencies.append(row["elapsed_ns"] / 1e9)
                peaks.append((row.get("usage") or {}).get("total_tokens"))
                if start["config"].get("backend") == "codex_cli":
                    digest = row.get("session_hash")
                    if not row["error"]:
                        check(digest and digest not in sessions and row.get("timing"), "Missing or reused CLI session")
                    if digest:
                        sessions.add(digest)
                    for k, subtotal in extra_usage.items():
                        value = (row.get("usage") or {}).get(k)
                        extra_usage[k] = None if None in (value, subtotal) else subtotal + value
            elif row["kind"] == "decision":
                decision = row
            elif row["kind"] == "transition":
                end = row["observation"]
                # A chosen but unacknowledged action never counts as a placement.
                action, before = decision["action"], decision["before"]
                choices = decision["legal_actions"]
                cards = before["seed_packets"]
                if any(a["type"] == "plant" and cards[a["slot"]]["seed"] in shooters for a in choices):
                    shooter_windows += 1
                    chosen = cards[action["slot"]]["seed"] if action["type"] == "plant" else action["type"]
                    at_shooter[chosen] += 1
                tick_requests[decision["agent_ticks"]] += 1
                can_collect = any(a["type"] == "collect_sun" for a in choices)
                collections_available += can_collect
                funds = before["sun"]["balance"] + before["sun"]["pending"]
                balances.append(funds)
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
    surviving = Counter(p["type"] for p in end["plants"]) if end else Counter()
    live = [[p["col"] for p in end["plants"] if p["type"] in shooters and p["row"] == r]
            for r in range(6)] if end else None
    cli = dict(cli_sessions=len(sessions), cli_usage=extra_usage if sessions else None) if (
        start["config"].get("backend") == "codex_cli") else {}
    return dict(**result, prompt=start["config"]["prompt_version"], wave=end["wave"] if end else None,
                **cli, median_call_s=median(latencies) if latencies else None,
                max_call_s=max(latencies, default=None), tick_requests=tick_requests,
                min_funds=min(balances, default=None), end_sun=end["sun"] if end else None,
                choices_when_shooter_legal=at_shooter, surviving=surviving, final_shooter_columns=live,
                placements_no_longer_present=seeds - surviving,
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
