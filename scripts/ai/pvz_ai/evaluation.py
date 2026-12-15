"""Aggregate observed episode outcomes without assuming a particular game mode."""

from collections import Counter
from dataclasses import asdict
import time


def summarize(results, elapsed_s):
    counts = Counter(r.outcome for r in results)
    finished = counts["won"] + counts["lost"]
    decisions = sum(r.decisions for r in results)
    calls = [r for r in results if r.model_calls]
    usage = {}
    for key in ("input_tokens", "output_tokens", "total_tokens"):
        values = [r.token_usage[key] for r in calls]
        usage[key] = sum(values) if values and None not in values else None
    return {
        "episodes": len(results),
        "completed": finished,
        "completion_rate": finished / len(results) if results else None,
        "reasons": dict(Counter(r.reason for r in results)),
        **{k: counts[k] for k in ("won", "lost", "interrupted", "error")},
        "win_rate": counts["won"] / finished if finished else None,
        "win_rate_denominator": finished,
        "mean_decisions": decisions / len(results) if results else None,
        "mean_ticks": sum(r.ticks for r in results) / len(results) if results else None,
        "mean_decision_ms": sum(r.decision_ns for r in results) / decisions / 1e6 if decisions else None,
        "model_calls": sum(r.model_calls for r in calls),
        "model_retries": sum(r.model_retries for r in calls),
        "model_errors": dict(sum((Counter(r.model_errors) for r in calls), Counter())),
        "token_usage": usage,
        "elapsed_s": elapsed_s,
    }


def evaluate(runner, episodes, on_result=None):
    started = time.monotonic()
    results = runner.run(episodes, on_result=on_result)
    summary = summarize(results, time.monotonic() - started)
    config = runner.env.config
    if "fixture_setup" in config:
        summary["fixture_setup"] = config["fixture_setup"]
    return results, {"run_id": runner.run_id, "agent": runner.agent.name, "fixture": config.get("fixture"),
                     "config": runner.agent.config, "budgets": asdict(runner.budgets),
                     "requested_episodes": episodes, **summary}
