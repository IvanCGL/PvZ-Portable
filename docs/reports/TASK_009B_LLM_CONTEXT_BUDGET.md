# Task 009B — Compact model input and an optional short plan

Work started on `ai-dev` at `1406ae4`. The real macOS ARM64 worker, gameplay rules and C++ protocol v1 were unchanged. The two evaluations used the same Python Environment, Runner, trajectory recorder and evaluation CLI.

## Run

Use the [local Apple Foundation Models setup](TASK_008_LLM_AGENT.md#setup-and-first-run) with Apple Intelligence available, the existing game executable and a graphical login. Recompile the Swift helper for the new request schema. No additional dependencies are required. The tested system used macOS 26.6 and Swift 6.3.3.

```sh
mkdir -p logs/task009b
xcrun swiftc -module-cache-path logs/task009b/swift-cache scripts/ai/foundation_models.swift -o build-mac/pvz-foundation-models
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 4 --agent llm \
  --llm-config scripts/ai/llm.example.json --episodes 1 --max-decisions 400 \
  --max-calls 450 --max-ticks 40000 --max-seconds 900 --trajectory logs/task009b/phase-a.jsonl
python3 scripts/ai/read_trajectory.py logs/task009b/phase-a.jsonl
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 4 --agent llm \
  --llm-config scripts/ai/llm.example.json --plan --episodes 1 --max-decisions 400 \
  --max-calls 450 --max-ticks 40000 --max-seconds 900 --trajectory logs/task009b/phase-b.jsonl
python3 scripts/ai/read_trajectory.py logs/task009b/phase-b.jsonl
```

The two trajectory paths are local and Git-ignored. Choose fresh filenames for new episodes. Use only the reader commands to inspect existing runs. Both modes use `SystemLanguageModel.default`, temperature 0.6, an 80-token response cap, 15 seconds per attempt, at most one retry and 100–1,000 ticks per decision. Planning is off by default. Python callers can opt in with `LLMAgent(backend, planning=True)` and the shared Runner.

## Model input

[The encoder](../../scripts/ai/pvz_ai/llm_prompt.py) uses `day-columns-v1` with prompt `adventure-day-v3`. Each independent request includes level mechanics, goal, timing, the column legend, current facts, legal choices and remaining calls. No future spawns, tactical rankings or game memory are added.

- Keep level, phase, tick, tutorial, wave, balance and pending sun. A uniform terrain row becomes one terrain name. A mixed row retains every cell.
- Cards keep slot, seed, cost, active status and cooldown. Plant tuples carry row, column, type, HP, state and sleep status. Zombie tuples keep row, both unrounded pixel coordinates, type, state and all four health components. Mowers retain row, type, state and both coordinates. Sun tokens keep source when provided, value and both coordinates.
- The view omits opaque entity IDs, the always-null imitation fields and redundant occupancy on these single-layer lawns. Sun references use the current observation's token indices. Other entities cannot be targeted by ID in these fixtures. The full observations keep identity, occupancy and episode/revision metadata.
- Every legal action has its original zero-based list index. Wait carries its index directly. Plant groups by slot, listing explicit `[choice,row,col]` triples even when two slots differ by only one cell. Collection uses `[choice,token_index]`. No action is inferred, ranked or removed. The response schema constrains `choice` to an integer range. [LLMAgent](../../scripts/ai/pvz_ai/llm_agent.py) validates exact keys, types, range and ticks, then indexes the original list. The Runner rechecks membership and the Environment validates the step against the episode and revision.

## Context budget and failure handling

The [Swift helper](../../scripts/ai/foundation_models.swift) reads `model.contextSize` (4,096 here). Before `respond`, it builds a prospective transcript with the actual session instructions, prompt, options and schema. The SDK counts that constructed transcript. Its count is an **estimate of generation input** until verified against the returned transcript. Admission requires estimated input + configured output cap + 128 tokens of formatting margin to fit. The margin covers discrepancies in framework formatting. This allowance is a design choice. Actual usage is reported separately.

Each attempt records the method, capacity, estimate, output reserve, margin and separate SDK counts for instructions, schema, prompt, state, legal actions and optional prior-plan line when available. Standalone counts include their own formatting and overlap, so adding all components would double-count. If transcript counting fails, the fallback sums only the SDK instruction, entire prompt and schema counts. If those counts are unavailable as well, generation stops with `context_unavailable`. No character or byte proxy is used. Post-generation input, output and whole-transcript counts are measured separately. Missing usage stays unknown.

An oversized preflight returns `context_budget`. Apple's runtime context exception remains `context_limit`. Both stop without an action or a retry, as does missing counting support. Attempts, including preflight failures and retries, consume call and wall budgets. Model format errors and selected transient API errors can retry against the frozen state. A game request with no confirmation is never replayed.

## Same-state check

The [previous run](TASK_009_MULTI_LANE_ENVIRONMENT.md#extended-llm-run) stopped at model call 276 with 20 plants and 13 zombies. Two cards had refreshed. The legal list grew from 29 to 79 entries and the old schema repeated the long labels. Sessions were fresh on every turn.

[The request checker](../../scripts/ai/check_llm_context.py) reads the last confirmed public observation before each call and expands the original prompt's ordered labels. Call 276 had no subsequent decision record, so the original action list for that call is reconstructed from the archived prompt. The checker preserves the remaining call count, measures the old schema without generating and optionally makes one compact request with no retry. It never starts, restores or advances a game. The source trace is local to the original checkout.

```sh
python3 scripts/ai/check_llm_context.py logs/task009/llm-full.jsonl --call 275
python3 scripts/ai/check_llm_context.py logs/task009/llm-full.jsonl --call 276 --generate
python3 scripts/ai/check_llm_context.py logs/task009/llm-full.jsonl --call 276 --generate --plan
```

| Source call and representation | Choices | SDK prompt | SDK schema | Prospective input | Actual input / output / full transcript |
|---|---:|---:|---:|---:|---|
| 275, original | 29 | 3,225 | 261 | 3,768 | 3,768 / 27 / 3,791 |
| 275, compact A | 29 | 1,377 | 100 | 1,857 | Measurement only |
| 276, original | 79 | 3,870 | 561 | 4,713 | Unknown, historical context error |
| 276, compact A | 79 | 1,730 | 100 | 2,210 | 2,210 / 22 / 2,228 |
| 276, compact B, empty prior plan | 79 | 1,735 | 113 | 2,285 | 2,285 / 28 / 2,309 |

All sizes in the table are tokens. The reconstructed 4,713 is a new preflight estimate. The failed historical generation returned no usage. Both compact calls returned legal choice 0 (wait) for 100 ticks and passed independent decoding of all 79 choices. B proposed `wait`. No plan was committed in this request-only test. Enabling the empty plan on this same state added 75 input and 6 output tokens. Measured helper times were 2.150 and 2.180 seconds respectively. These isolated samples cannot establish a latency trend.

## Plan lifecycle

A single response contains the action, ticks and, only in B, a required plan string. The model may replace it or clear it with an empty string. The limit is 96 printable Unicode code points on one line. The existing 80-token output ceiling applies to the whole response. Missing, malformed and overlong plans produce `missing_plan`, `invalid_plan` or `plan_too_long` respectively. They invalidate the whole decision. The raw output remains available for diagnosis.

The [Runner](../../scripts/ai/pvz_ai/runner.py) calls `confirm_step` only after Environment validates the game reply. A `model_call` records the original legal list, prior plan, actual model input, raw response, validated proposal, timing, context and usage. The matching `transition.plan_commit` identifies the accepted call and replacement text. Absence of this marker means no commit. The next decision receives only the last committed text. Reset clears both pending and committed memory. Disabled mode sends no plan field and accepts none. Text can never dispatch an action.

The [independent reader](../../scripts/ai/read_trajectory.py) expands compact fields and indices, checks the full action order, typed selection, budgets, prior plan, confirmed commits, observation chain and totals. It also reads the earlier label-based traces.

## Two live Adventure 1-4 episodes

The real game reported **native losses in both episodes**. Both ended on wave 9 of 10. Neither exhausted a budget or returned a context, protocol, model or engine error. A ran first, then B. There were no extra episode attempts, interventions or fallback agents.

| Result | A · plan off | B · plan on |
|---|---:|---:|
| Outcome / reason | lost / terminal | lost / terminal |
| Decisions / calls / retries | 181 / 181 / 0 | 189 / 189 / 0 |
| Executed ticks / final tick | 24,717 / 25,756 | 25,585 / 26,624 |
| Episode seconds / including startup and cleanup | 212.047 / 213.316 | 235.616 / 236.837 |
| Plant / collect / wait | 38 / 92 / 51 | 37 / 87 / 65 |
| Remaining Sunflower / Peashooter / Wall-nut | 17 / 7 / 6 | 5 / 3 / 5 |
| Remaining mowers | 2 | 0 |
| Peak legal choices | 81 | 88 |
| Peak input / full transcript tokens | 1,745 / 1,763 | 1,834 / 1,858 |
| Summed input / output / full transcript tokens | 227,528 / 3,992 / 230,796 | 234,312 / 5,332 / 238,888 |
| Mean input / output tokens per call | 1,257.06 / 22.06 | 1,239.75 / 28.21 |
| Mean decision time | 1,162.90 ms | 1,237.93 ms |

The independent reader passed A (`34bdcb25effe4b359d034d3ecf8c90b9`, 545 records) and B (`f4d52cf61ea8462a9f211dc13949cda9`, 569 records). The last steps stopped at 45 and 83 of 100 requested ticks respectively. All 370 prospective input counts matched post-generation SDK input counts in these two traces. This agreement is specific to these requests and this SDK.

**Plan behavior.** A contained no prior text or commits. In B all 189 valid proposals were confirmed. After the initial plan, 82 changed the previous text and 106 repeated it. The only values were `wait` (124), `plant` (49) and `collect_sun` (16). No formatting errors or explicit clears occurred in the live run. Empty-string clearing and cross-episode reset were verified offline.

On 46 turns the previous plan named an action type unavailable on that turn. The model repeated that text on 12 of them. Each actual action still belonged to the current legal list. This shows a limitation of the one-word plans. The trace cannot distinguish a stale intention from a goal for a later turn. It shows no explicit resource allocation or reconsideration condition.

**Overhead.** The first observations and legal choices matched. B's first input cost 1,192 tokens versus 1,117 for A, again a 75-token difference. The standalone plan line averaged 13.16 tokens in B, including its key and SDK formatting. Across the two episodes B averaged about 6.16 more output tokens and 75 ms more per decision. Its average input was lower because the boards and choices differed. Those whole-episode differences do not isolate plan cost. There is no engine seed control and one sample per mode cannot establish a win-rate effect.

## Checks and limits

- `python3 scripts/ai/test_llm_agent.py -v` passed 13 offline tests. They include full and differing slot sets, shuffled action order, duplicate indices, precision, strict outputs, bounded retries, disabled memory, rejection of malformed plans, reset, replacement, clearing, and a lost reply without replay or commit.
- Archived calls 2, 23, 275 and 276 round-tripped 1, 88, 29 and 79 ordered choices respectively with planning disabled, with an empty plan and with a 96-character plan. Historical Task 008 and 009 trajectories still passed the reader.
- A synthetic oversized request repeated the compact 276 prompt three times. The real SDK estimated 5,656 input tokens. The helper refused generation with `context_budget`. The count-unavailable path was checked offline. No game was attached.
- Rule and Random (policy seed 42) each executed five real 1-4 steps via the unchanged CLI using `--max-decisions 5`. They stopped at the requested decision limit after 321 and 390 ticks respectively. The reader passed both traces. These were compatibility checks only.
- **Compatibility correction.** An offline conversion initially raised `KeyError` on a Task 008 sun token. [AIAdventure.cpp](../../src/Lawn/AIAdventure.cpp) emits `source` only on level 4. The encoder and reader now preserve missing source as null. A separate short live 1-1 check planted once and advanced to a collectible token at tick 1,256. Both compact modes recovered the exact choices with no model call. Offline round trips then passed for 1,531 decision boundaries across six traces in both modes. Regenerating the compact inputs of all 370 live 1-4 decisions reproduced their recorded inputs exactly. No LLM episode was repeated.
- The earlier manual observation check remains pending. Larger boards or a different SDK may still exceed the window. The next useful check would compare proposed conditions with subsequent public observations before considering any strategy changes. No new game modes, engine seed control, training, checkpoints or replay were added.
