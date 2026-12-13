# Task 007 — Python environment, agents and evaluation

Both agents completed five consecutive first-time Adventure 1-1 episodes through the same Python client and runner. Each batch reused one isolated macOS ARM64 SDL process. The ten episodes exercise the framework on the introductory tutorial. They give little evidence about relative strategy quality.

Baseline `ai-dev` at `3cd3cf51153f7526f640a1be0497ecba354fa78a`. The tested worker reported engine `0.3.1`, build `0.3.1-7-g3cd3cf51153f`. Python 3.9.6, standard library only. No C++, build configuration, game rule or [wire protocol](../ai/PROTOCOL_SPEC.md) changes.

## Run

Use a macOS graphical login and the existing build from the repository root. Omit `--trajectory` to disable recording. Each trajectory uses a new filename to protect existing data. The example creates a fresh directory under the ignored `logs/` tree.

```sh
cmake --build build-mac --parallel 8
mkdir -p logs/task007
run=$(mktemp -d logs/task007/run.XXXXXX)
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent rule --episodes 5 --trajectory "$run/rule.jsonl"
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent random --episodes 5 --seed 42 --trajectory "$run/random.jsonl"
python3 scripts/ai/read_trajectory.py "$run/rule.jsonl"
python3 scripts/ai/read_trajectory.py "$run/random.jsonl"
```

[`evaluate.py`](../../scripts/ai/evaluate.py) prints one JSON object per attempted episode and a batch summary. Exit 0 indicates normal completion including native losses, 2 indicates interruption and 3 indicates an error. Argument parsing errors also exit 2. Defaults are `--max-decisions 1000 --max-ticks 30000 --max-seconds 60` per episode.

### Use from Python

```python
from scripts.ai.pvz_ai import Budgets, Environment, RuleAgent, Runner, evaluate

env = Environment("build-mac/pvz-portable", "assets")
runner = Runner(env, RuleAgent(), Budgets(max_ticks=30000))
results, summary = evaluate(runner, episodes=2)
print(summary)
```

Replace `RuleAgent()` with `RandomAgent(seed=42)` or another [Agent](../../scripts/ai/pvz_ai/agents.py). Supply a name, JSON-serializable config, `reset(episode_index)` and `decide(observation, legal_actions)`. The latter returns `Decision(action, n_ticks)`. Policies receive copies of the current public inputs. They have no process handle or private engine state in this interface.

For direct control use `with Environment(executable, resources) as env`. `env.hello()` queries capabilities, `env.reset()` and `env.observe()` return snapshots, `env.get_legal_actions()` returns the action list and `env.step(action, n_ticks)` returns the complete step result. Exiting the context releases the worker and temporary save directory.

## Design and accounting

- [Transport](../../scripts/ai/pvz_ai/transport.py) and [protocol checks](../../scripts/ai/pvz_ai/protocol.py) are shared with the existing smokes. [Environment](../../scripts/ai/pvz_ai/environment.py) owns one subprocess and isolated session. It drains stderr, bounds writes and reads, validates response IDs, types, state, tick deltas and revision increments, and stamps steps with the last confirmed episode and revision. The worker decides legality and game outcomes. A recoverable `CommandError` leaves the client synchronized. Fatal errors, malformed replies or interrupted exchanges retire the worker without replay.
- Rule uses the Task 006 order of first legal sun, first legal plant, then wait. It requests one tick for pickups and planting, 80 ticks for ordinary waits and 1000 for finishing waits. Random samples uniformly over the legal list and requests a uniform 40–160 ticks for waiting or 1–10 for other actions. Its private Python generator resets to `base_seed + episode_index - 1` with one-based indices. An omitted seed is generated and logged. The engine seed stays null.
- [Runner](../../scripts/ai/pvz_ai/runner.py) starts the environment, resets the worker and policy per episode, checks the decision against the returned actions, clips the last request to the remaining tick allowance and accounts for acknowledged steps only. Intro ticks remain in the initial observation. Entering `finishing` can shorten a step and does not end the episode. A terminal response wins precedence over a simultaneous budget boundary. `run()` closes the worker in a finally block. `run_episode(index)` leaves a healthy worker open for the caller.
- The wall budget begins before reset, after the handshake. It bounds pipe operations and policy callbacks, including reset. The macOS runner uses the Python main thread and requires a free `ITIMER_REAL` for callbacks. Startup and shutdown have separate timeouts. A blocked native extension that defers Python signals could overrun this limit. Policies are trusted in-process code.
- A budget cutoff or timeout is `interrupted`. Unexpected EOF, protocol failures, engine errors and invalid decisions are `error`. A healthy worker can reset after a budget cutoff. A broken connection, error or keyboard interrupt stops the batch. Requested and attempted episode counts can therefore differ. Only native terminal results count as `won` or `lost`.
- [Evaluation](../../scripts/ai/pvz_ai/evaluation.py) computes wins divided by wins plus losses, with null for an empty denominator. Mean decisions and confirmed simulation ticks use all attempts. Mean decision time is the sum of `perf_counter_ns` durations for valid policy choices divided by their count. It excludes input copying, validation, I/O and simulation. Batch wall time includes startup, trajectory writes and shutdown.

## Trajectory

The optional JSONL stream flushes each record. A run UUID and episode index disambiguate worker-local episode IDs. [The independent reader](../../scripts/ai/read_trajectory.py) streams one run without importing the framework or starting a game.

| Record | Contents |
|---|---|
| `episode_start` | Run and episode identity, policy and config, budgets, engine version/build and capabilities, protocol, fixture, null engine seed, initial observation. Failed startup can leave engine or episode fields null. |
| `decision` | Index, observation before dispatch, legal actions, selected action, policy ticks, clipped request and decision time in ns. |
| `transition` | Matching index, requested and executed ticks, stop reason, events and post-step observation. |
| `episode_end` | Outcome, reason, error detail if present, decision and confirmed step counts, totals and elapsed seconds. |

A decision without a transition has no confirmed execution. No post-state or executed tick count is invented for it. The reader cross-checks observations, action membership, revision and tick deltas, terminal results and totals. These records support analysis only. They cannot restore a game or guarantee deterministic replay.

## Observed results

Both batches used the defaults above with recording enabled. The Random base seed was 42. Run IDs were `1186cf51bea645e4a01f200ec9cb6190` (Rule) and `735d35be95924b10bcb1fe9f6ca462d8` (Random).

| Agent | Attempts | W / L / interrupted / error | Win rate | Mean decisions | Mean ticks | Mean decision | Batch wall |
|---|---:|---|---|---:|---:|---:|---:|
| Rule | 5 | 5 / 0 / 0 / 0 | 5/5 | 79.0 | 5960.2 | 1.345 µs | 3.186 s |
| Random | 5 | 5 / 0 / 0 / 0 | 5/5 | 71.4 | 5971.8 | 2.416 µs | 2.784 s |

| Episode | Rule decisions / ticks | Random decisions / ticks |
|---|---:|---:|
| ep1 | 77 / 5831 | 69 / 5862 |
| ep2 | 78 / 5823 | 68 / 5823 |
| ep3 | 79 / 5936 | 75 / 5990 |
| ep4 | 80 / 6093 | 75 / 6293 |
| ep5 | 81 / 6118 | 70 / 5891 |

The independent reader matched all ten CLI episode records. Additional offline checks applied the existing initial-state assertions to every reset and recomputed both policies' choices from the recorded public inputs. All 395 Rule and 357 Random decisions matched, with 752 confirmed transitions. This checks the policies against recorded inputs without predicting engine randomness.

## Regressions and limits

```sh
python3 scripts/ai/smoke_framework.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_plant_step.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_adventure_episode.py build-mac/pvz-portable assets
python3 scripts/ai/play_adventure.py build-mac/pvz-portable assets
python3 scripts/ai/play_adventure.py build-mac/pvz-portable assets --max-steps 1
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent rule --max-ticks 7 --episodes 2
```

- [Framework smoke](../../scripts/ai/smoke_framework.py) passed on real workers. It exercised per-episode memory and policy RNG reset, input isolation, recoverable refusal, a 100 + 7 tick cutoff, a one-decision cap and a sleeping policy interrupted by a one-second wall limit. It discarded a real successful step reply and closed stdin. The runner saw EOF, logged one unconfirmed decision, stopped the batch and released the worker and session. Missing resources separately returned fatal `STARTUP_FAILED`.
- Tasks 003–006 smokes passed, including invalid paths, framing, EOF, delayed resource failure, repeated reset, idle freeze, stale requests, planting, sun accounting, combat and terminal snapshots. The migrated [rule player](../../scripts/ai/play_adventure.py) won, re-read the final state and reset. The last two commands intentionally exited 2. The seven-tick run produced two interruptions, zero losses and null win rate with recording disabled.
- Before and after testing, aggregate hashes covering relative names, modification times and contents matched across seven resource files and 254 existing player-directory files. Logs and trajectories stayed in ignored local storage.
- No native loss occurred in these batches. Manual gameplay and window minimization were not retested. Only first-time Adventure 1-1 and its three actions are available. Engine RNG control, other modes, model and training integrations, checkpoints, parallel workers and headless execution remain outside this task.
