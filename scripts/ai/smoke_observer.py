"""Paired engineering workers only. No model or normal evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

from pvz_ai import Environment
from pvz_ai.protocol import ENDLESS, FULL_SEEDS, select_action


def sample(output):
    env = Environment("logs/task040b/build/pvz-portable", "assets", mode=ENDLESS,
                      loadout="agent", catalog="full49")
    env.engineering_fixture = "full_plants"
    env.observer = (output.resolve(), output.stem) if output else None
    digest = sha256()
    elapsed = 0
    with env:
        game = env._game
        obs = env.reset()
        for ticks in (1, 1000, 800, 100, 1000, 1000, 1000, 600, 100, 500):
            actions = env.get_legal_actions()
            if obs["phase"] == "seed_selection":
                action = select_action(list(FULL_SEEDS[:10]))
            else:
                row = 2 if obs["tick"] < 3000 else 0
                action = next((a for a in actions if a["type"] == "fire_cob" and a["row"] == row
                               and a["col"] == 6), {"type": "wait"})
            start = perf_counter()
            step = env.step(action, ticks)
            elapsed += perf_counter() - start
            encoded = json.dumps([obs, actions, action, step], sort_keys=True).encode()
            assert b'"observer"' not in encoded and b'"shot"' not in encoded
            digest.update(encoded)
            obs = step["observation"]
    rng = re.search(rb"fixture-rng (\d+)", game.diagnostics)
    if not rng:
        raise RuntimeError(game.diagnostics[-512:])
    print(output, obs["tick"], digest.hexdigest(), rng[1], round(elapsed, 4), flush=True)
    return digest.digest(), rng[1]


if __name__ == "__main__":
    from argparse import ArgumentParser
    parser = ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or Path("logs/task040b").resolve() not in args.output.resolve().parents:
        parser.error("choose an unused file in logs/task040b/")
    baseline = sample(None)
    assert sample(args.output) == baseline
    rows = list(map(json.loads, args.output.read_text().splitlines()))
    assert rows[-1]["event"] == "end" and not rows[-1]["lost"]
    assert all(r["seq"] == i for i, r in enumerate(rows, 1))
    assert {"accepted", "created", "blast", "reload", "ready"} <= {r["event"] for r in rows if r["rule"] == "timing.cob"}
    assert {r["primary"] for r in rows if r["event"] == "damage"} == {False, True}
    original = args.output.read_bytes()
    assert sample(args.output) == baseline  # native exclusive open fails
    assert args.output.read_bytes() == original
    from observe_mechanics import analyze
    evidence = analyze(args.output, args.output.with_suffix(".evidence"), direct=True)
    assert not evidence["errors"]
    stats = evidence["rules"]
    assert stats["attack.winter"]["consistent"] and not stats["attack.winter"]["conflict"]
    assert stats["interaction.concurrent"]["distributions"]["gap"][0] >= 1
    assert stats["timing.cob"]["distributions"]["flight_total"]
