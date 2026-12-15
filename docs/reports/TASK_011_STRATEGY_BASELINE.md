# Task 011 — Pool strategy diagnosis

**Keep the original prompt.** The selected role explanation scored 40/72 held-out facts versus 36/72 for the baseline. Both lost both live episodes. No shooter was affordable at any of the 443 decisions. When a shooter was available in four held-out snapshots, both versions chose one every time, always in the top row. Saving enough sun and choosing a lane merit separate tests.

## Protocol fixed before generation

Use the Task 010 first-time 3-1 fixture (level 21, 50 sun, no purchases). The fixed deck is Peashooter, Sunflower, Cherry Bomb, Wall-nut, Lily Pad, Repeater in slots 0–5. Keep the engine, public state, complete choice list, spatial encoding and action schema unchanged. Use Apple Foundation Models `SystemLanguageModel.default`, temperature 0.6, 80 output tokens, 15 seconds per call, planning off and 100–1,000 requested ticks. No manual intervention, fallback, seed control or save restore.

The [frozen snapshots](../../scripts/ai/diagnostics/pool_v1.jsonl) have SHA-256 `9cb38e8e82bc59ea2dfd1bb3194f3a4a571037901e1b5ae4ea163a14abe34e43`. D01–D08 come from the Task 010 model game, H01–H03 from Random and H04–H08 from Rule. Each condition gets one independent facts request and one normal action request per state, with the same 450-call starting counter. No snapshot retries. At most three conditions on development and two on holdout give 80 attempts within the cap of 100. Keep every failure. Nine exact typed fields per snapshot give 72 facts per split per condition, including failed or missing fields.

Select one candidate using development only. Require eight legal responses and no technical failures. Among eligible candidates prefer more of the following six observable responses, then more correct facts, then fewer measured action input tokens. Use candidate A for an exact tie.

- D03 and D05 each count a Wall-nut in a lane with a visible walking or eating center to its right. D04 counts a shooter with the same relation.
- D02, D06 and D07 each count a collection while a shooter is unaffordable and a cheaper plant is legal.

These are directional probes for defense and saving. Other choices may also be useful. D01 and D08 have no plant actions. The prior episode actions and outcomes do not determine any fact labels.

Freeze the selected prompt before opening holdout results. Then run four new single episodes in order baseline, selected, baseline, selected. Each has 400 decisions, 450 calls including at most one eligible retry per decision, 40,000 executed ticks and 900 seconds. Use all attempts. Do not extend budgets or tune from the holdout or game results.

## Development and selection lock

The baseline `adventure-spatial-v4` gave eight valid actions but missed all eight shooter counts, seven slot roles and five center comparisons in explicit questions. In D04 it again placed a Peashooter in row 1 column 3 with both visible centers already farther left. Independent questions do not reveal the reasoning that led to this choice.

Two alternatives prepend only a short instruction. [The original text and both additions](../../scripts/ai/pvz_ai/llm_prompt.py) share the same `lawn-layers-v2` data and full indexed choices. Neither adds derived features or recommendations for particular cells.

- A, `roles` / `pool-roles-v1`, names the six slots and their functions, distinguishes firepower from income, blocking and support, and makes the lack of relocation explicit. This tests whether clearer roles reduce confusion about which plants attack. SDK input rose by 76 tokens per paired development request.
- B, `focus` / `pool-focus-v1`, asks the model to compare lane threats with firepower, check direction and weigh defense, income and saving. This tests whether directing attention changes spending and relative placements. The paired increase was 63 tokens.

| Development | Space /16 | Plants /24 | Resources /32 | Total /72 | Legal /8 | Directional probes /6 |
|---|---:|---:|---:|---:|---:|---|
| Baseline | 7 | 4 | 21 | 32 | 8 | 1 (D03) |
| A | 7 | 3 | 22 | 32 | 8 | 2 (D03, D06) |
| B | 7 | 6 | 18 | 31 | 8 | 1 (D07) |

**A was frozen before holdout and live games.** Both candidates passed the technical gate. A matched one additional directional probe by collecting in D06 and had the same total facts as baseline. Both candidates placed D04's shooter in row 0 column 8, barely to the right of a center at 7.9625. This illustrates the narrow center test. No conclusion about actual damage follows. The choice is tentative and the CLI default stays baseline.

The SHA-256 of `llm_prompt.py` is `8bd9a2816c87316c6632d53f034477da17d536537fbab728f6f4a933c038c668`. The configuration in `scripts/ai/llm.example.json` has SHA-256 `19dc63f81a816cd6c28dea48ae142ab7b5dd671d22ecb57dd500264102dd1cd8`. Neither may change during the remaining evaluation.

## What the snapshots measure

Each record preserves the original public observation (including episode ID, tick and revision), ordered legal list, source decision number, sampling rationale, query parameters and labels. All 16 pairs matched their source files. Rebuilding the eight historical model requests with their original remaining-call counters reproduced every Task 010 input. The sampled decision numbers below are one-based. All source episodes were `ep1` in separate runs.

| Split | Task 010 source run | Pre-action decision numbers | Choice counts |
|---|---|---|---|
| D01–08 | LLM `35c9823109954a759c075a8ac74b15a0` | 21, 35, 64, 75, 91, 94, 105, 133 | 3, 19, 37, 70, 41, 39, 10, 4 |
| H01–03 | Random `ff4d50d2d082493baf0947ca2906900b` | 75, 225, 270 | 1, 107, 6 |
| H04–08 | Rule `f9a63ea7039e4c02b125a7e1ca8a1d46` | 51, 172, 269, 384, 427 | 123, 121, 117, 39, 67 |

No run crosses the split. The previously discussed cases stay in development, including two close observations of the same interaction (D05 and D06). Selection deliberately covers cheap supports, exposed lanes, layered cells, off-board centers, sparse and crowded choices. It is a small purposive sample of correlated states. Holdout has different source policies and more pending sun. A change from development to holdout can reflect the sample composition.

[The scorer](../../scripts/ai/diagnose_pool.py) derives nine labels from the current snapshot alone.

| Group | Fields and exact checks |
|---|---|
| Space | Native row of the indicated zero-based zombie index. `passed` means its body center column is strictly less than the queried integer column. This is a horizontal comparison even for an off-board center. It cannot establish collision or damage. |
| Plants | Count live Peashooters and Repeaters in the queried lane, including idle ones. Assign the specified packet its primary role (shooter, income, blast, block, base). Classify the indicated water cell as bare, pad only, or stacked from its layer IDs. |
| Resources and actions | Copy signed balance, pending and the specified packet's remaining cooldown ticks. Check the complete proposed plant triple for exact membership in the current legal table. |

The helper uses a fresh session per attempt. The facts request replaces the action-output instruction with explicit questions and uses a separate typed schema. A separate normal request receives no questions, labels, answers or score. No snapshot decision executes a game step. A missing or incorrectly typed field earns zero. Duplicate keys and invalid JSON invalidate the answer. A failed facts call would contribute zero out of nine. Multiple questions in a single request test extraction under this particular wording and load. They cannot distinguish missed attention, indexing mistakes and lack of game knowledge on their own.

## Holdout and snapshot costs

| Correct out of 8 per field | Dev baseline | Dev A | Dev B | Holdout baseline | Holdout A |
|---|---:|---:|---:|---:|---:|
| Zombie row | 4 | 4 | 4 | 3 | 4 |
| Passed center | 3 | 3 | 3 | 4 | 5 |
| Shooters in row | 0 | 0 | 0 | 3 | 2 |
| Packet role | 1 | 2 | 2 | 2 | 4 |
| Water layers | 3 | 1 | 4 | 2 | 4 |
| Balance | 6 | 8 | 6 | 6 | 7 |
| Pending | 8 | 8 | 8 | 6 | 7 |
| Cooldown | 3 | 2 | 1 | 6 | 5 |
| Exact legal triple | 4 | 4 | 3 | 4 | 2 |
| **Total /72** | **32** | **32** | **31** | **36** | **40** |

Holdout space was 7/16 versus 9/16, plants 7/24 versus 10/24 and resources 22/32 versus 21/32 (baseline then A). Every development state had zero pending sun, making 8/8 there weak evidence. Both holdout conditions decoded 8/8 valid choices despite weak explicit membership answers. The typed game schema constrains a choice to an existing index. It is possible to pick a valid index without reliably finding a particular triple.

On H04 the lone visible zombie was in row 5. Both versions put a Peashooter in row 0 column 1. On H06 both selected a shooter in row 0. The baseline's column 2 was left of a row 0 center at 4.3875, whereas A's column 6 was right of it. H01 allowed only wait. No action is graded against what the trajectory owner did next.

**80/100 attempts used**, 40 facts and 40 actions. All returned structured output. There were zero format errors, missing fields, retries, budget refusals and technical failures. No holdout tuning followed. The table pairs facts / action values for eight calls of each kind. Times include local helper launch and preflight. Peak is the maximum SDK full transcript per request. The SDK measures input, output and full transcripts separately.

| Split and condition | Input tokens | Output tokens | Peak tokens | Call seconds |
|---|---:|---:|---:|---:|
| Dev baseline | 15,193 / 13,966 | 498 / 176 | 2,298 / 2,105 | 16.787 / 12.389 |
| Dev A | 15,801 / 14,574 | 493 / 181 | 2,375 / 2,181 | 17.061 / 12.910 |
| Dev B | 15,697 / 14,470 | 494 / 176 | 2,362 / 2,168 | 16.869 / 12.855 |
| Holdout baseline | 17,826 / 16,604 | 501 / 176 | 2,678 / 2,485 | 19.363 / 14.925 |
| Holdout A | 18,434 / 17,212 | 503 / 176 | 2,754 / 2,561 | 20.156 / 15.536 |

## Reproduction

Run from the repository root with the Task 010 game build, a graphical macOS session and Apple Intelligence available. No C++ rebuild or dependencies changed for Task 011. Rebuild the Swift helper for the facts schema. Old helpers only know the game decision schema. The baseline remains available by omitting `--prompt`.

```sh
mkdir -p logs/task011
xcrun swiftc -module-cache-path logs/task011/swift-cache scripts/ai/foundation_models.swift -o build-mac/pvz-foundation-models
python3 -B -m unittest discover -s scripts/ai -p 'test_*.py' -q
```

For a new experiment choose an empty output directory. The following commands make real model calls. The diagnostic CLI uses exclusive file creation, accepts only the selected candidate and baseline on holdout, and scores an existing sample file without generating if `--generate` is omitted. The split, probes and expected answers are in Git. Raw model output and full episodes stay in ignored local storage. Never use the generation commands to fill in unfavorable results.

```sh
out=logs/task011
for prompt in baseline roles focus; do
  python3 -B scripts/ai/diagnose_pool.py dev "$prompt" "$out" --generate
done
for prompt in baseline roles; do
  python3 -B scripts/ai/diagnose_pool.py holdout "$prompt" "$out" --generate
done
```

The interleaved schedule uses a fresh worker for each episode. These are the four invocations written as a loop.

```sh
out=logs/task011
n=0
for prompt in baseline roles baseline roles; do
  n=$((n+1))
  python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent llm \
    --episodes 1 --llm-config scripts/ai/llm.example.json --prompt "$prompt" \
    --max-decisions 400 --max-calls 450 --max-retries 1 --max-ticks 40000 --max-seconds 900 \
    --trajectory "$out/game$n-$prompt.jsonl"
done
```

Offline checks and summaries for existing logs use the following commands.

```sh
python3 -B scripts/ai/diagnose_pool.py holdout roles logs/task011
python3 -B scripts/ai/summarize_pool.py logs/task011/game*.jsonl
```

[The summary tool](../../scripts/ai/summarize_pool.py) first runs the [independent reader](../../scripts/ai/read_trajectory.py). It counts placements only for confirmed transitions, sums the actual pre-step packet costs and records the pre-action tick of the first sustained shooter. Shooter distribution counts placements by row, including plants later lost. A shooter opportunity is a decision whose original list contains at least one Peashooter or Repeater action. Repeated windows need not be independent. Peak funds use balance plus pending at decision boundaries. The first-target count considers the first listed coordinate within the chosen slot when that slot had multiple legal coordinates. These extra counts are descriptive, outside the candidate selection rule.

## All four new games

All ran on macOS ARM64 using the isolated SDL worker built for Task 010 (`0.3.1-12-ga86e5ac74335`, before the Task 010 commit). The repository baseline was `90d2b727`. The historical game supplied samples only. There were no extra game attempts. Every worker returned a native loss with stop reason `terminal` and a normal zombie entering the house. The last column gives its zero-based lane. Waves mean the engine's `wave.spawned / wave.total`. No flag completion is implied.

| Order | Prompt | Outcome / reason | Decisions / calls / retries | Confirmed steps | Ticks | Episode s | Waves | Lane |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | lost / terminal | 118 / 118 / 0 | 118 | 19,148 | 155.200 | 7/10 | 4 |
| 2 | A | lost / terminal | 101 / 101 / 0 | 101 | 17,147 | 142.354 | 7/10 | 4 |
| 3 | Baseline | lost / terminal | 114 / 114 / 0 | 114 | 18,576 | 151.688 | 7/10 | 5 |
| 4 | A | lost / terminal | 110 / 110 / 0 | 110 | 19,669 | 157.900 | 7/10 | 4 |

Episode seconds include reset and exclude worker startup and shutdown. Executed ticks exclude the intro. Each version completed 2/2, won 0/2 and lost 2/2. Each had zero interruptions, zero errors and zero retries. All 443 decisions led to legal, acknowledged steps. No context, protocol, engine or other technical failure occurred in any game.

| Order | Input tokens | Output tokens | Peak input / full transcript | Call time s | Mean ms/call |
|---:|---:|---:|---:|---:|---:|
| 1 | 169,765 | 2,607 | 1,980 / 1,998 | 153.139 | 1,298 |
| 2 | 155,648 | 2,232 | 2,231 / 2,249 | 140.469 | 1,391 |
| 3 | 164,744 | 2,519 | 2,207 / 2,225 | 149.614 | 1,312 |
| 4 | 173,578 | 2,432 | 2,212 / 2,230 | 155.910 | 1,417 |

Every prospective transcript count matched the measured input count. The SDK capacity was 4,096 with 80 reserved for output and 128 for overhead. The per-state paired snapshot comparison isolates prompt size better than aggregate costs across different games.

### What the model spent

Counts in parentheses in the first three columns are percentages of that game's confirmed steps. Each plant column shows purchases / sun spent. Numbers are cumulative, including plants later eaten. The last column counts decisions with at least one collectible.

| Order | Collect | Plant | Wait | Sunflower | Lily Pad | Wall-nut | Total sun spent | Can collect |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 39 (33.1%) | 28 (23.7%) | 51 (43.2%) | 10 / 500 | 16 / 400 | 2 / 100 | 1,000 | 80 |
| 2 | 35 (34.7%) | 24 (23.8%) | 42 (41.6%) | 10 / 500 | 12 / 300 | 2 / 100 | 900 | 78 |
| 3 | 37 (32.5%) | 26 (22.8%) | 51 (44.7%) | 12 / 600 | 13 / 325 | 1 / 50 | 975 | 64 |
| 4 | 43 (39.1%) | 28 (25.5%) | 39 (35.5%) | 13 / 650 | 12 / 300 | 3 / 150 | 1,100 | 84 |

Each game had zero purchases and zero sun spent on Peashooter, Repeater and Cherry Bomb. There was no first shooter tick. Every per-row shooter placement vector was `[0,0,0,0,0,0]`.

### What was actually available

**No decision among the 443 offered a legal shooter.** The maximum balance plus pending at decision boundaries was 50 in every game. A Peashooter costs 100 and a Repeater 200. This makes resource accumulation a direct constraint on the observed games. The decision records cannot establish what the policy intended to save.

An exploratory check after the first games isolated boundaries with exactly 50 spendable sun and at least one legal collection. Across games 1–4 there were 11, 9, 9 and 15 such boundaries. The model planted 8, 9, 8 and 11 times, waited 3, 0, 1 and 4 times, and collected **0/44** times. These are repeated decisions in four histories. They are neither independent trials nor a preregistered selection metric.

- Game 1 decision 37 spent 50 on a row 0 Sunflower while two 25-sun objects were collectible. Visible walking centers were in rows 4 and 5. Collecting both would require separate decisions and the second object might expire.
- Game 2 decision 78 placed a Wall-nut at row 0 column 4, left of eating centers 5.5875 and 8.575. That position could obstruct later progress. Game 4 decision 75 placed one at row 0 column 8 with the only same-row center already at 7.5875. A future arrival could still use that lane.
- In H04, H05, H06 and H08 a shooter **was** legal. Both variants chose one on all four snapshots. All eight choices targeted row 0. Several lanes had legal alternatives. In the live games the first coordinate offered for the chosen slot was used 13/28, 14/24, 15/26 and 16/28 times among multi-target placements. Order sensitivity is plausible, but action order was never manipulated. These data cannot separate order effects, lane preference and long-term intent.

## Decision and next experiment

**Retain the Task 010 default.** A gained four facts on holdout but lost ground on shooter counting and legal membership. It added 76 input tokens per matched state and did not produce a shooter purchase or a better wave result in these games. The largest observed obstacle was reaching the cost of sustained fire. Choosing a useful lane remains a separate concern in states where a purchase is already legal. Two games per version with uncontrolled engine RNG cannot establish a reliable win rate or causal effect.

Prioritize a small representation experiment next. Compare the same raw state with and without explicit spendable sun, uncollected token values, cost gaps and per-row shooter counts. Keep legal choices intact. First test the numerical facts individually to separate multi-question load from state extraction. Separately counterbalance index order on archived legal tables to test the row 0 pattern, with exact inverse decoding. Use fresh holdout data for any new selection. If simple isolated lookups remain unreliable, a model comparison would clarify capacity limits before investing in training. These runs give little evidence for longer general gameplay instructions or for a training target.

## Verification

- The 18 offline tests passed, including split and label checks, invalid or missing answers, independent request failure handling, unchanged model state and choices, planning and legacy behavior.
- The independent reader validated all four new trajectories and the historical Task 010 model trajectory. A separate audit reconstructed all 443 live requests from their public pre-step observations and legal lists, verifying prompt, budget, configuration and no plan. The frozen source, dataset and configuration hashes matched after evaluation.
- Original resource files and existing player data matched before and after live play by relative path, modification time and content digest. No C++ changes or new dependencies were required. Human UI observation remains outside this check.
