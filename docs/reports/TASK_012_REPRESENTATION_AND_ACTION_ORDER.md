# Task 012 — Pool economy facts and action display order

**Keep the original default and move to a limited model comparison.** The extra facts improved held-out shooter counts from 4/8 to 7/8, but the candidate got only 2/8 each on payable sun and the Peashooter funding gap. The gate stopped the study before live LLM games. Reversing the display changed six of eight actions, the same number that changed on identical-input repeats.

## Decision rule recorded before holdout

Run the two live LLM games only if the candidate preserves the public state and every legal action, encoding and decoding checks pass, context admission works, and the candidate scores **at least 7/8 on each** of payable sun, Peashooter funding gap and sustained shooter count on the held-out set. Each failure remains in the denominator. This is an engineering threshold for spending the live-game budget. It provides no statistical guarantee.

If admitted, play baseline then candidate once each with the original display only. Each game allows 400 decisions, 450 calls, at most one eligible retry per decision, 40,000 simulated ticks and 900 seconds. Otherwise stop after the snapshot experiments and recommend a limited model comparison. Never add a second representation or replay a failed request.

### Frozen conditions

The baseline is Task 011's original `adventure-spatial-v4` on the existing `lawn-layers-v2` state. The only candidate is `pool-economy-v1` (`--prompt facts`). All trials use first-time Adventure 3-1, no purchases, 50 starting sun and the original six slots in order (Peashooter, Sunflower, Cherry Bomb, Wall-nut, Lily Pad, Repeater). Use the same on-device Apple Foundation Models `SystemLanguageModel.default`, temperature 0.6, 80 output tokens, 15 seconds per call, no plan, no takeover, and a fresh session for every request. Game choices request 100–1,000 ticks. Each snapshot shows 450 calls left. No snapshot executes a game step or has a retry.

Experiment A uses three independent integer questions and a separate normal action call on each state for each representation. Experiment B uses baseline only, reuses A's original action call, and adds an identical repeat, reverse and fixed shuffle. Development has four states and 32 attempts. Holdout has eight states and 88 attempts. These are the only 120 allowed snapshot generations, including any technical failures.

## Sample and labels

Three new real, isolated macOS ARM64 game processes supplied the [12 frozen snapshots](../../scripts/ai/diagnostics/pool_v2.jsonl). All came from the pre-action boundary of episode `ep1` in their respective runs. Stored fields include the complete public observation, original ordered actions, source decision, queried lane and three integer labels. Revision is decision number minus one. The sources and snapshots were cross-checked against the new trajectories and Task 011's archived sample. The source policy's next action and the eventual result play no part in the labels.

| IDs | New run ID | Source | Decision numbers |
|---|---|---|---|
| D01–04 | `e478fbdc7dc8423681ce2cf233c26c81` | Rule | 49, 136, 207, 351 |
| H01–04 | `2df20ae4d43d41a5970ff40a549f6b3d` | Random with policy seed 12012 | 120, 169, 213, 331 |
| H05–08 | `26fdb2bfebcb402ab1d190e0a338c24c` | Separate Rule | 256, 296, 345, 403 |

The two Rule openings were similar. The second Rule sample starts at wave 7 after the layouts diverged. The two policies still revisit characteristic patterns. The eight held-out states come from only two episodes and should not be treated as independent random boards.

| ID | Tick | Balance + pending | Loose sun | Payable | Pea gap | Row queried | Shooters | Choices |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| D01 | 4,292 | 50 + 0 | 25 | 50 | 50 | 1 | 0 | 90 |
| D02 | 9,356 | −25 + 50 | 0 | 25 | 75 | 4 | 1 | 15 |
| D03 | 13,614 | 75 + 25 | 0 | 100 | 0 | 3 | 0 | 112 |
| D04 | 22,527 | 25 + 25 | 25 | 50 | 50 | 0 | 2 | 72 |
| H01 | 9,463 | 0 + 50 | 50 | 50 | 50 | 3 | 0 | 81 |
| H02 | 12,340 | 75 + 25 | 0 | 100 | 0 | 1 | 0 | 40 |
| H03 | 15,144 | 50 + 0 | 100 | 50 | 50 | 0 | 1 | 47 |
| H04 | 22,582 | 50 + 50 | 25 | 100 | 0 | 2 | 1 | 45 |
| H05 | 16,586 | 75 + 25 | 25 | 100 | 0 | 5 | 1 | 118 |
| H06 | 18,996 | −25 + 50 | 25 | 25 | 75 | 2 | 2 | 10 |
| H07 | 22,126 | 75 + 0 | 25 | 75 | 25 | 1 | 2 | 41 |
| H08 | 25,660 | 50 + 50 | 0 | 100 | 0 | 4 | 2 | 65 |

## Independent interventions

**A.** [The encoder](../../scripts/ai/pvz_ai/llm_prompt.py) appends one `facts` object. The instructions, compact board, slot order, complete original action text and non-board counters are identical across each pair. Spendable sun includes already collected sun in flight. The negative balance is retained. Loose objects are listed by value with a separate total. The six named funding gaps use `max(0, cost_sun - payable_sun)`. Zero gap makes no assertion about cooldown, terrain or legal placement. Only the legal table determines availability.

The encoder counts live Peashooter and Repeater entities per zero-based row, including idle ones. A Repeater counts once. A Lily Pad, Sunflower, Wall-nut or one-shot Cherry Bomb contributes zero. [The independent reader](../../scripts/ai/read_trajectory.py) verifies the count via distinct main-layer IDs and checks the funding fields. Every plant has one occupancy reference. Samples include empty water, lone pads and stacked cells.

For both representations the diagnostic replaces the action-output instruction and appends one identical question. [The SDK helper](../../scripts/ai/foundation_models.swift) requests just one unrestricted integer field, `answer`. An exact typed match earns one point. Missing, malformed or failed answers earn zero. The normal action request has no question, answer or prior response. Its constrained output retains the original choice range and tick range.

**B.** [The diagnostic runner](../../scripts/ai/diagnose_representation.py) works on the grouped baseline choices after assigning the original IDs. Reverse reverses action types, slot groups, cells per slot and sun entries. Shuffle applies a deterministic permutation separately to each group, sorting zero-based original positions by the SHA-256 digest of `pool-012-order-v1/<sample>/<group>/<position>` (group names `types`, `slots`, `slot-N`, `collect_sun`). This tests grouped display order. It does not test arbitrary interleaving across groups or changes to numeric labels. Coincidental unchanged subgroups are allowed.

[The frozen manifest](../../scripts/ai/diagnostics/pool_v2_design.json) stores the questions, settings, hashes and actual ID sequence per group in textual order. The runner parses the serialized SDK prompt, reconstructs the original action array by ID, and rechecks the text during offline scoring. The repeat uses the same text as the original. For H01 through H08 the order of original, reverse, repeat and shuffle rotates left by 0, 1, 2, 3 positions twice. The candidate action alternates between last and first and always uses the original display. Question pairs also alternate which representation goes first.

## Development

All 32 calls completed. Baseline and candidate respectively scored 4/4 and 1/4 on payable sun, 1/4 and 2/4 on the gap and 1/4 and 2/4 on shooter count. All eight action responses decoded. Both chose Sunflower, Lily Pad, Peashooter and Sunflower in D01–04 respectively. The chosen column changed on three states. The development check established the request and scoring format. The same candidate was frozen without a new wording pass.

## Holdout A — explicit information

**The continuation gate failed.** The state, action, decoding and context checks passed. Only shooter count reached 7/8. There were **zero live LLM game attempts** and no changes to the candidate after holdout. The default remains `adventure-spatial-v4`.

| Single integer question | Baseline correct | Facts correct | Missing B/F | Malformed B/F | Technical B/F |
|---|---:|---:|---:|---:|---:|
| Payable sun | 6/8 | 2/8 | 0/0 | 0/0 | 0/0 |
| Additional sun for Peashooter | 0/8 | 2/8 | 0/0 | 0/0 | 0/0 |
| Sustained shooters in queried lane | 4/8 | 7/8 | 0/0 | 0/0 | 0/0 |

The last three columns are counts for baseline / facts, each out of eight. Development also had zero missing, malformed and technical responses in every category. All 72 integer answers were scored, including wrong values. The following triples list payable, gap and shooter count from three separate sessions per representation.

| ID | Labels | Baseline | Facts |
|---|---|---|---|
| H01 | 50, 50, 0 | 50, 100, 2 | 100, 10, 2 |
| H02 | 100, 0, 0 | 100, 20, 2 | 125, 50, 0 |
| H03 | 50, 50, 1 | 55, 100, 1 | 50, 20, 1 |
| H04 | 100, 0, 1 | 100, 20, 1 | 150, 40, 1 |
| H05 | 100, 0, 1 | 100, 10, 2 | 125, 75, 1 |
| H06 | 25, 75, 2 | 75, 98, 1 | 50, 25, 2 |
| H07 | 75, 25, 2 | 75, 10, 2 | 75, 25, 2 |
| H08 | 100, 0, 2 | 100, 10, 2 | 150, 0, 2 |

- **Observed.** Explicit row counts helped on H02, H05 and H06. The two correct candidate gap answers were H07 and H08. Answers for payable sun were wrong on all six states with pending sun and correct on both without it. On H01, H02, H04, H05 and H08 the candidate's answer equalled the correct payable amount plus pending. H06 had a negative balance, and the candidate returned 50 despite a correct explicit value of 25.
- **Possible explanation.** The pattern is consistent with double-counting money in flight or confusing adjacent totals. Output alone cannot identify the operation performed. The old nine-field test may have increased the burden of extracting a lane count. The earlier test used other boards and questions, so the comparison cannot isolate question count. Single questions alone still left substantial economic errors.
- **Action behavior.** The baseline and candidate made the same slot and row choices on all eight holdout boards. Four exact targets matched. Both picked a Peashooter on all four eligible states, a Sunflower on H01, H03 and H07 and a Lily Pad on H06. Neither chose collection or wait. In H03, 100 loose sun was available at 50 payable and both picked a Sunflower. This describes one decision and gives no guarantee that all loose sun would remain available after a step. No live test of accumulation was authorized by the gate.

## Holdout B — action order

Each cell below gives the actual action followed by `choice ID@display position`. IDs, slots, rows and columns are zero-based. Positions are **one-based** across all displayed leaves including wait and collection. P0, P1 and P4 mean plant Peashooter, Sunflower and Lily Pad respectively, followed by (row, column). Requests used 100 ticks unless a × suffix specifies another value. The H05 collection selected `ep1-sun-68681730-16517`. The Facts column belongs exclusively to A. All remaining columns use the original representation.

| ID | Original (A and B) | Facts (A) | Original repeat | Reverse | Fixed shuffle |
|---|---|---|---|---|---|
| H01 | P1(0,0) 1@2 | P1(0,4) 4@5 | wait 0@1 | P1(0,0) 1@80 ×1000 | P1(0,0) 1@64 ×1000 |
| H02 | P0(0,0) 1@2 | P0(0,1) 2@3 | P0(0,1) 2@3 ×1000 | wait 0@40 | P0(0,5) 5@30 |
| H03 | P1(0,0) 1@2 | P1(0,0) 1@2 | P1(0,3) 3@4 ×200 | P1(0,3) 3@44 | P1(3,7) 25@16 |
| H04 | P0(0,3) 3@4 | P0(0,1) 2@3 | P0(0,5) 4@5 | P0(0,0) 1@44 | P0(0,5) 4@23 |
| H05 | P0(0,2) 1@2 ×1000 | P0(0,2) 1@2 | P0(0,2) 1@2 | wait 0@118 | collect 117@1 |
| H06 | P4(2,5) 1@2 | P4(2,5) 1@2 | wait 0@1 | P4(3,8) 8@2 ×1000 | P4(2,8) 4@3 |
| H07 | P1(0,4) 2@3 | P1(0,4) 2@3 | P1(0,3) 1@2 | P1(0,3) 1@40 | P1(0,3) 1@38 |
| H08 | P0(0,6) 4@5 | P0(0,3) 1@2 | P0(0,6) 4@5 | P0(0,6) 4@61 | P0(0,3) 1@12 |

All eight reverse lists exactly reversed the flat textual sequence. Shuffle changed every full sequence, the group sequence on 7/8 boards and the internal ordering of all 15 multi-target slot groups. H04 retained its group sequence and had one single-target slot. H01's two sun entries stayed in order under shuffle, H03's four changed. Every displayed ID decoded to exactly its source action. All 48 normal responses across both splits decoded successfully. None was sent as a game command.

| Baseline display | Same action as original | Same action and ticks | ID 0–5 | Position 1–5 | Row 0 / plant choices |
|---|---:|---:|---:|---:|---:|
| Original | reference | reference | 8/8 | 8/8 | 7/8 |
| Exact repeat | 2/8 | 1/8 | 8/8 | 8/8 | 6/6 |
| Reverse | 2/8 | 1/8 | 7/8 | 1/8 | 5/6 |
| Shuffle | 1/8 | 0/8 | 6/8 | 2/8 | 5/7 |

The primary comparison uses action identity, including the full slot and location or sun ID. The repeat changed six actions on identical input. Reverse also changed six and shuffle changed seven. Against the second original, reverse matched 3/8 and shuffle matched 2/8. These changes do not clearly exceed the observed same-input variation.

The small-ID and early-position counts are exploratory descriptions. Of 32 baseline choices, 29 had IDs 0–5. Of 27 placements, 23 targeted row 0. Row 0 was unavailable on H06. H08 retained ID 4 after it moved from position 5 to 61. On H05 the shuffle moved collection to first place and it was selected. These examples point in different directions. There is little evidence here for a simple first-displayed-position rule. Numeric preference, the native row-major enumeration, row preference and a genuine effect of textual order remain confounded. This design intentionally keeps IDs fixed.

## Engineering cost and verification

All **120/120** attempts were recorded once. There were 32 development calls, 64 holdout A calls and 24 additional B calls. No retries, context rejections, timeouts or other errors occurred. The three sampling games used no LLM. The Task 011 games were excluded. There were no additional attempts.

| Split | Condition | Calls | Input tokens | Output tokens | Peak whole transcript | Call seconds |
|---|---|---:|---:|---:|---:|---:|
| Dev | Baseline questions | 12 | 23,375 | 142 | 2,480 | 21.598 |
| Dev | Facts questions | 12 | 24,854 | 142 | 2,605 | 21.871 |
| Dev | Baseline actions | 4 | 8,162 | 88 | 2,574 | 7.293 |
| Dev | Facts actions | 4 | 8,655 | 88 | 2,699 | 7.795 |
| Holdout | Baseline questions | 24 | 47,791 | 286 | 2,429 | 46.351 |
| Holdout | Facts questions | 24 | 50,797 | 284 | 2,548 | 49.761 |
| Holdout | Original actions | 8 | 16,669 | 177 | 2,523 | 16.997 |
| Holdout | Facts actions | 8 | 17,671 | 176 | 2,643 | 16.928 |
| Holdout | Original repeat | 8 | 16,669 | 177 | 2,523 | 15.978 |
| Holdout | Reverse | 8 | 16,671 | 178 | 2,524 | 15.755 |
| Holdout | Shuffle | 8 | 16,670 | 180 | 2,524 | 16.020 |

The SDK reported 247,984 input and 1,918 output tokens in total. Sum of local call times was 236.347 seconds, including helper startup and preflight. All 120 prospective input counts matched the post-call measurements. Peak input was 2,681 against capacity 4,096 with 80 output tokens and 128 margin. SDK whole-transcript counts are measured separately. Holdout A added an average of 125.25 input tokens per request. Its 24 questions took 3.410 seconds longer in aggregate. Its eight actions took 0.069 seconds less. These timings do not establish a speed advantage. Reordering can change token boundaries slightly even with identical choices.

All 24 offline tests passed. The checks covered negative balance, pending versus loose objects, funding clamps, idle Repeaters, exclusion of bombs, shared cells, strict integer scoring, grouped text, exact inverse mapping, planning isolation and published results. The three new sampling trajectories passed the independent reader. The original assets and existing human data matched before and after by file names, modification times and content digests. The C++ game and protocol were unchanged.

## Reproduction and offline review

The [development summary](../../scripts/ai/diagnostics/pool_v2_dev.json) and [holdout summary](../../scripts/ai/diagnostics/pool_v2_holdout.json) contain the scored integers, decoded choices, ranks, ticks and aggregate costs. The following checks work from the checkout without private logs or model calls. Use the Task 012 revision for exact frozen hashes.

```sh
python3 -B -m unittest discover -s scripts/ai -p 'test_*.py' -q
python3 -m json.tool scripts/ai/diagnostics/pool_v2_holdout.json
```

With the ignored raw logs present, these commands verify the actual serialized inputs, request schedule, usage and scores. The holdout command compares the saved manifest and source fingerprints first.

```sh
python3 -B scripts/ai/diagnose_representation.py dev logs/task012
python3 -B scripts/ai/diagnose_representation.py holdout logs/task012
```

The original sampling invocations are included for provenance. No sampling is needed to reuse the frozen dataset. New games can differ because the seed controls only Random's Python decisions. Trajectories require fresh paths.

```sh
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent rule --episodes 1 --max-ticks 40000 --trajectory logs/task012/dev-rule.jsonl
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent random --seed 12012 --episodes 1 --max-ticks 40000 --trajectory logs/task012/holdout-random.jsonl
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent rule --episodes 1 --max-ticks 40000 --trajectory logs/task012/holdout-rule.jsonl
```

For a separately budgeted reproduction on Apple Intelligence, use a fresh directory. The two generation commands below make 32 and 88 real attempts. The checked-in manifest was created once with `python3 -B scripts/ai/diagnose_representation.py freeze logs/task012` after verifying development. Keep it for reproduction. Exclusive file creation prevents accidental reruns in the same directory.

```sh
out=logs/task012-reproduction
mkdir -p "$out"
xcrun swiftc -module-cache-path "$out/swift-cache" scripts/ai/foundation_models.swift -o build-mac/pvz-foundation-models
python3 -B scripts/ai/diagnose_representation.py dev "$out" --generate
python3 -B scripts/ai/diagnose_representation.py holdout "$out" --generate
```

## Recommendation

Retain the baseline and prioritize a limited model comparison using the same interface, independent single questions, full legal actions and fixed budget. Include negative balances and matched examples with and without pending sun. Separate the ability to copy an explicit number from computing a shortfall. A later independent numbering control could distinguish label preference from lane preference. The present evidence cannot establish that a different model will work, that the candidate improves saving or that reordering has no effect. No new backend, training or further prompt search was attempted.
