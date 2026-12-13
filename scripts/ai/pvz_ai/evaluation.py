"""Aggregate observed episode outcomes without assuming a particular game mode."""

from collections import Counter
from dataclasses import asdict
import time


def summarize(results, elapsed_s):
    counts = Counter(r.outcome for r in results)
    finished = counts["won"] + counts["lost"]
    decisions = sum(r.decisions for r in results)
    return {
        "episodes": len(results),
        **{k: counts[k] for k in ("won", "lost", "interrupted", "error")},
        "win_rate": counts["won"] / finished if finished else None,
        "win_rate_denominator": finished,
        "mean_decisions": decisions / len(results) if results else None,
        "mean_ticks": sum(r.ticks for r in results) / len(results) if results else None,
        "mean_decision_ms": sum(r.decision_ns for r in results) / decisions / 1e6 if decisions else None,
        "elapsed_s": elapsed_s,
    }


def evaluate(runner, episodes, on_result=None):
    started = time.monotonic()
    results = runner.run(episodes, on_result=on_result)
    summary = summarize(results, time.monotonic() - started)
    return results, {"run_id": runner.run_id, "agent": runner.agent.name,
                     "config": runner.agent.config, "budgets": asdict(runner.budgets),
                     "requested_episodes": episodes, **summary}
