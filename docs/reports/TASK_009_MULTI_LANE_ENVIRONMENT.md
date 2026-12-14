# Task 009 — Multi-lane, multi-plant Adventure

**Rule and Random each won first-time Adventure 1-4 in the real macOS ARM64 worker.** An exposed lawn also produced a native loss. Both results remained readable after Board teardown, and the same worker could reset directly to 1-1. The initial Apple model session reached its 80-decision limit. A [single extended run](#extended-llm-run) reached the final wave and stopped on a model context error before a native outcome.

Work began on clean `ai-dev` at `5a70b3909f388b629a1d96f34e66441a3ee38034`. The tested build reported `0.3.1-9-g5a70b3909f38`. No new dependencies or build options were required.

## Run

From the repository root in a Mac graphical session with the existing game build configuration, run the following. Each trajectory needs a new path. Omit `--trajectory` to disable recording.

```sh
cmake --build build-mac --parallel 8
mkdir -p logs/task009
run=$(mktemp -d logs/task009/run.XXXXXX)
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 4 --agent rule --trajectory "$run/rule.jsonl"
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 4 --agent random --seed 42 --trajectory "$run/random.jsonl"
python3 scripts/ai/read_trajectory.py "$run/rule.jsonl"
python3 scripts/ai/smoke_multi_lane.py build-mac/pvz-portable assets
```

Use `--level 1` or leave the option out for the original smoke fixture. The same [Python environment](../../scripts/ai/pvz_ai/environment.py) can switch levels without starting another worker.

```python
from scripts.ai.pvz_ai import Environment, RuleAgent, Runner

with Environment("build-mac/pvz-portable", "assets", level=4) as env:
    result = Runner(env, RuleAgent()).run_episode(1)
    print(result.outcome, env.observe()["terminal"])
    fresh = env.reset(level=1)
    print(fresh["adventure_level"], fresh["tutorial"])
```

## Native configuration

[Protocol v1](../ai/PROTOCOL_SPEC.md) keeps the six commands and three actions. The additive hello field `adventure_levels` lists 1 and 4. [AIProcess.cpp](../../src/Lawn/AIProcess.cpp) accepts the exact reset pairs `adventure_smoke` with integer 1 and `adventure_multi_lane` with integer 4, both in Adventure mode. Mismatched levels, unknown fields and seed control are rejected before mutation.

[LawnApp::ResetAIAdventure](../../src/LawnApp.cpp) resets the isolated player, sets its level, calls `BoardInitForPlayer` to clear the global sunflower reminder and uses `PreNewGame` with continuation disabled. Full application updates stop at an unpaused, dialog-free Playing boundary on the requested Board. Measured intro lengths were 856 ticks for 1-1 and 1039 for 1-4. These counts are observations, not client constants. Each reset starts at revision zero.

- [Board::InitLevel, PickBackground and InitLawnMowers](../../src/Lawn/Board.cpp) produce 50 starting sun, five playable grass lanes, nine columns and five mowers on 1-4. The native opening tutorial state is `off`. Waves can progress without any planting. `Board::UpdateTutorial` can prompt for more Sunflowers from wave five when fewer than three remain and the packet can be picked up.
- [LawnApp::GetSeedsAvailable](../../src/LawnApp.cpp), `Board::GetNumSeedsInBank` and `Board::InitLevel` populate **four** slots in native order, including Wall-nut. No chooser is needed. [Plant definitions](../../src/Lawn/Plant.cpp) and [SeedPacket::SetPacketType, WasPlanted and Update](../../src/Lawn/SeedPacket.cpp) supply costs and timers. The countdown uses the native strict greater-than refresh rule.

| Slot | Seed | Cost | Active on reset | Remaining cooldown on reset | Native refresh time |
|---:|---|---:|---|---:|---:|
| 0 | `peashooter` | 100 | yes | 0 | 750 |
| 1 | `sunflower` | 50 | yes | 0 | 750 |
| 2 | `cherry_bomb` | 150 | no | 3500 | 5000 |
| 3 | `wall_nut` | 50 | no | 2000 | 3000 |

- [gZombieWaves and gZombieAllowedLevels](../../src/Lawn/Challenge.h), `Board::PickZombieWaves` and `IsFlagWave` give ten waves with a final flag wave. Observed types were normal, conehead and flag. Cone armor is reported in `health.helmet`.
- [AIAdventure.cpp](../../src/Lawn/AIAdventure.cpp) reuses native pickup, placement, debit and cooldown checks, and maps the new entities into the [observation schema](../ai/ENVIRONMENT_SPEC.md#observations). 1-4 adds `source` to collectible sun from `Coin::mCoinMotion`. Both sky and plant tokens require explicit pickup. [Plant::UpdateProductionPlant, DoSpecial and AnimateNuts](../../src/Lawn/Plant.cpp) drive production, explosion and cracking. Live IDs, occupancy and mower removal follow the engine. A charred visual effect may outlive its zombie.
- [Zombie::TrySpawnLevelAward](../../src/Lawn/Zombie.cpp) drops a shovel on 1-4. The worker acknowledges only that reward after ordinary sun clears and lets native settlement finish. Shoveling and progression to 1-5 are unavailable. The original 1-1 seed award and tutorial remain intact. `Board::ZombiesWon` supplies defeat.

## Framework and measured runs

[RuleAgent](../../scripts/ai/pvz_ai/agents.py) collects visible tokens, reserves funds for exposed lanes, builds Sunflowers at the back, spreads shooters and can select a Wall-nut or a Cherry Bomb near visible threats. It ranks only legal choices. It retains the original first-legal-plant behavior on 1-1. Random stays uniform over the legal list. Python seed 42 governs policy randomness only.

| 1-4 agent | Result | Decisions | Executed ticks excluding intro | Plant / collect / wait | Batch seconds |
|---|---|---:|---:|---|---:|
| Rule | won | 338 | 21,941 | 16 / 55 / 267 | 2.193 |
| Random, seed 42 | won | 483 | 29,483 | 56 / 147 / 280 | 2.508 |
| Apple Foundation Models | interrupted, decision_limit | 80 | 8,000 | 12 / 27 / 41 | 110.023 |

Rule collected 25 plant tokens and 30 sky tokens. Its 12 Peashooters, three Sunflowers and one Wall-nut finished at tick 22,980 with five mowers. The trace showed shooting in all five lanes and reductions in both zombie body and helmet health. Random finished with one mower. Neither run planted a Cherry Bomb. Separate public-interface tests verified its behavior. These samples establish compatibility only.

### Optional LLM run

Use the [Task 008 local helper setup](TASK_008_LLM_AGENT.md#setup-and-first-run) first. The tested on-device default model used unchanged generation settings and a single episode.

```sh
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent llm --level 4 --episodes 1 --trajectory "$run/llm.jsonl"
python3 scripts/ai/read_trajectory.py "$run/llm.jsonl"
```

[Prompt adventure-day-v2](../../scripts/ai/pvz_ai/llm_prompt.py) selects level-specific instructions and includes the current level. 1-4 encodes each legal planting as a compact `[slot,row,col]` value under its original choice label. The adapter maps the choice back to the original action. [The reader](../../scripts/ai/read_trajectory.py) verifies the decoded list and selected action against the recorded public boundary.

The model chose 100 ticks on every call. It planted eight Sunflowers, two Wall-nuts and two Peashooters. At tick 9039, three waves had spawned. All 80 requests succeeded without retry. The runner exited 2 with no native outcome. The largest observed model choice list had 78 entries and the peak transcript count was 3136 tokens. SDK input, output and full transcript counts were 130512, 1975 and 132167 respectively, measured independently. No context error occurred. The decision budget limited this run. Later dense boards could exceed the model's context, especially with all four slots available.

### Extended LLM run

**Result — `error / context_limit` on call 276.** The engine was still playing with all ten waves spawned. No native win or loss occurred, and no run budget expired. The runner exited 3. The failed call produced no decision or game step.

One additional episode ran on `bcffcbf` with the same Apple Foundation Models `SystemLanguageModel.default`, `adventure-day-v2`, temperature 0.6, 80 output tokens maximum, 15-second call timeout and at most one retry per decision. Only the run budgets changed. There was no manual input, fallback agent or second attempt.

```sh
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 4 --agent llm \
  --llm-config scripts/ai/llm.example.json --episodes 1 --max-decisions 400 \
  --max-calls 450 --max-ticks 40000 --max-seconds 900 --trajectory logs/task009/llm-full.jsonl
python3 scripts/ai/read_trajectory.py logs/task009/llm-full.jsonl
```

The independent reader passed on the complete 828-record local trace, run `a181fee79f014dcfb5bd904d705f72ce`. The ignored file includes the failed request and the episode result. Use the reader command alone to inspect this run.

| Measure | Observed |
|---|---|
| Decisions and executed steps | 275 of 400, each advancing 100 ticks |
| Model calls | 276 of 450, 275 successful, one context error, zero retries |
| Simulation | 27,500 of 40,000 ticks, from tick 1,039 after reset to 28,539 |
| Wall time | 505.840 s of 900 s for the episode, 507.037 s including worker startup and shutdown |
| Actions | 123 sun pickups, 105 waits, 47 plantings |

**Last observation.** Revision 275 had `phase=playing`, `terminal.done=false` and `outcome=null`. Wave 10 first appeared after step 263. At the stop there were 13 zombie entities, 125 sun and one available mower in row 2 (zero-based). The other four mowers had triggered. The 20 remaining plants were 12 Sunflowers, four Peashooters and four Wall-nuts.

**Observed play.** The model planted 27 Sunflowers, 13 Peashooters, seven Wall-nuts and no Cherry Bombs. Its first 33 placements were in rows 0 and 1. It first planted in row 2 on decision 210 and never planted in rows 3 or 4. Those two rows had already used their mowers by then. The trace cannot establish how the game would have ended.

**Failure diagnosis.** The [Swift helper](../../scripts/ai/foundation_models.swift) creates a fresh session per call and maps Apple's `exceededContextWindowSize` to `context_limit`. [LLMAgent](../../scripts/ai/pvz_ai/llm_agent.py) stops immediately on that error. The last two requests both described 20 plants and 13 zombies. After step 275, Sunflower and Wall-nut finished cooling down, adding 25 placements each. Choices rose from 29 to 79 and the JSON prompt grew from 6,706 to 7,649 UTF-8 bytes. The SDK counted 3,791 transcript tokens for call 275. It returned no usage for call 276, so the failed request's token count and full-run totals are unknown.

**Interpretation.** The dense board and expanded action list together likely exhausted the context window. Choice labels also appear in the response schema. Call 23 had succeeded with 88 choices on a board with just two plants and one zombie. Increasing the episode budget alone would leave the size of a single request unchanged.

## Verification and limits

- [Multi-lane smoke](../../scripts/ai/smoke_multi_lane.py) passed on the real worker. Initial choices were wait and 45 Sunflower placements. After gathering sun and waiting for all packets on an empty lawn, repeated queries returned all 180 ordered planting choices without advancing the observation. The test spent one Sunflower token plus one sky token on a second Sunflower and checked pending credit, duplicate pickup and occupied-cell refusal.
- A damaged Wall-nut held an eating zombie next to a Cherry Bomb. The bomb occupied its cell through tick 99 after planting. At tick 100 the bomb and target were gone, the cell was clear and the Wall-nut remained. In an additional area check, the initial wave-nine probe confirmed only one selected victim. In the final-wave probe a bomb at row 1, column 8 removed four walkers in rows 0 and 2 on the detonation tick. Four walkers in rows 3 and 4 remained.
- Two fresh 1-4 fixtures triggered the later sunflower reminder and refresh state. An exposed Sunflower was damaged and eaten, mowers ran and disappeared, and the worker returned a native loss. Both loss and Rule victory passed terminal freeze, rejected further steps and reset to clean 1-1. Old episode requests were rejected. Trace inspection checked stable plant positions, occupancy and absence of removed ID reuse.
- The following regression commands passed. Rule and Random also won the original level with the default level selection. All five new evaluation traces and the prior Task 008 winning trace passed the independent reader. The seven offline model tests include compact multi-slot choice mapping.

```sh
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_plant_step.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_adventure_episode.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_framework.py build-mac/pvz-portable assets
python3 scripts/ai/test_llm_agent.py -v
```

Only the AI process and AI reset path changed in C++. Normal desktop play was not manually retested. The Task 008 user observation check remains pending. Resource and existing player directory hashes covering names, modification times and contents matched before and after testing. Traces stayed under ignored `logs/task009/`. Other levels, manual loadouts, survival, deterministic replay, training and headless execution remain outside scope.
