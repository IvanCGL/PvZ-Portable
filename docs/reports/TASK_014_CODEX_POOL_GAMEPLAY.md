# Task 014 — Codex on new pool snapshots and a gated episode

**Latest result — native victory on the [one authorized rerun](#one-authorized-rerun).** Codex scored 24/24 on facts and 8/8 on legal actions, then won Adventure 3-1 in 119 decisions and 24,198 ticks. The first interrupted batch remains below with its original stopping rule and separate budget.

## Original attempt

**Stopped during snapshot generation. No Codex game was started.** Request 18 (N05, Peashooter shortfall) ended with `api_transport`. The availability rule stopped the batch immediately. Of 32 planned requests, 17 were valid, one failed and 14 were never sent. The admission gate failed. There were no retries, further probes or fallback calls.

All 13 returned fact answers matched their labels and all four returned actions decoded legally. The evidence covers only part of the new set. All completed shooter questions were from rows with at least one shooter. The four questions about rows with zero shooters remain untested. Gameplay outcome, defense and sustained decision-making remain unknown.

## Protocol fixed before sampling

Base `d500db1bbaff360a3c6e3902a0427fd01524b3ba`, clean `ai-dev`, macOS ARM64. All games use the existing isolated `adventure_pool` fixture at first-time Adventure 3-1 (level 21), 50 starting sun, slots 0–5 Peashooter, Sunflower, Cherry Bomb, Wall-nut, Lily Pad and Repeater, no purchases. Native rules, complete original action order and initialization are unchanged.

1. Collect one Rule and one Random trajectory (policy seed 1401). Cap each at 1,000 decisions, 45,000 executed ticks and 300 episode seconds. If these cannot supply eight distinct boards or lack requested coverage, allow one further Rule run. Engine randomness is uncontrolled. Python seeding affects only the random policy.
2. Use validated public pre-decision states in playing phase with plants. Exclude previous study runs, duplicates and initialization. Select four boundaries per source for two runs, at most four per source if a third is needed. Separate selected boundaries from the same game by at least 1,000 ticks. Prefer distinct plant layouts and a range of game times and funds. Select on current observations and legal actions only. Ignore sampled actions, subsequent transitions and outcomes.
3. Prioritize any naturally negative balance, then cover pending and no pending, unaffordable Peashooter with collection available, legal shooter placement, simultaneous planting and collecting, and active zombies in multiple rows. Vary the queried lanes across grass, water, empty and defended rows. Freeze the exact eight inputs, origins, labels, questions and request hashes before any generation. If eight distinct valid boards cannot be obtained, stop. Report any coverage gaps.
4. Run payable, Peashooter shortfall, lane shooter count and original action once per state in that order. Use Task 012 definitions and questions. Payable is signed balance plus pending, excluding unclicked drops. Shortfall is max(0, current Peashooter cost minus payable). Only the legal list establishes placement. Count each live Peashooter and Repeater once, including idle plants. The snapshot prompt displays 450 calls left for comparability. The actual allowance is 32 calls within 1,200 seconds. No probes, retries, Apple calls or replacement cases. Availability or isolation failure stops generation.
5. Require all 32 attempts completed without availability or isolation failure, at least 7/8 correct separately on each fact and 8/8 legal actions with 100–1,000 ticks. Missing or malformed answers earn zero. No action quality criterion. Freeze before reading any answers. Only a pass admits one fresh Codex episode. Limit it to 400 decisions, 400 calls, 40,000 executed ticks and 3,600 seconds. Show actual remaining calls. No restart, takeover, user play or replay. Overall maximum 432 attempts.
6. For both phases use the Task 013B isolated CLI 0.177.4, existing ChatGPT login, requested `gpt-6.2-sol` with low reasoning effort, `adventure-spatial-v4`, `lawn-layers-v2`, no plan and no API-key fallback. Each call has a fresh ephemeral session and at most 90 seconds including preflight, limited by remaining phase time. Only the supplied public snapshot, original rules, legal choices and applicable question go to the decision session. Labels and feedback stay local.

## Frozen cases

Both sampling traces passed [independent validation](../../scripts/ai/read_trajectory.py). Each worker named its initial episode `ep1`, so use the run ID with the episode ID. Rule run `7a42d82f7095471fb46c3503864d18b7` supplied N01–N04 and Random run `0af3a87e5af64f2ba972eacaf2e5f775` supplied N05–N08. Their 465 and 259 decisions covered the requested conditions. No third run was needed. The games used different step policies and serve only as sources.

[The eight cases](../../scripts/ai/diagnostics/pool_v3.jsonl) contain the original public observations, ordered choices, source trace hashes, query rows, labels and full per-request SHA-256 fingerprints. The frozen file SHA-256 is `7d14f910d4e90e4d12c7cf3886ead03e5565ffeb835a8dd985a7c591cf0ad5a2`. The [offline source check](../../scripts/ai/pool_snapshots.py) reproduces the file byte for byte. The [batch driver](../../scripts/ai/compare_backends.py) verifies this digest and the [Task 012 question and scorer lock](../../scripts/ai/diagnostics/pool_v2_design.json) before calling a model. The gate above is fixed in the driver and tested offline at the threshold.

| ID | Decision / revision | Board tick | Balance + pending | Drops | Legal choices | Query row | Payable, gap, shooters |
|---|---:|---:|---:|---:|---:|---:|---|
| N01 | 87 / 86 | 6,621 | 75 + 25 | 0 | 124 | 5 | 100, 0, 1 |
| N02 | 248 / 247 | 16,262 | 75 + 25 | 1 | 82 | 1 | 100, 0, 1 |
| N03 | 382 / 381 | 24,296 | 50 + 0 | 1 | 66 | 2 | 50, 50, 1 |
| N04 | 455 / 454 | 28,635 | 75 + 50 | 0 | 57 | 3 | 125, 0, 2 |
| N05 | 28 / 27 | 3,530 | −25 + 25 | 1 | 2 | 2 | 0, 100, 0 |
| N06 | 113 / 112 | 9,306 | 25 + 0 | 1 | 12 | 4 | 25, 75, 0 |
| N07 | 144 / 143 | 11,465 | 0 + 50 | 1 | 88 | 0 | 50, 50, 0 |
| N08 | 200 / 199 | 15,748 | 0 + 0 | 2 | 3 | 3 | 0, 100, 0 |

Rows are zero-based with water in 2 and 3. N02 combines legal Peashooter placement, collection and pressure on multiple rows. N03 has visible active zombies across all six rows. N05 retains the natural negative balance and an empty water row. N06 queries empty grass. N07 permits collecting and planting below Peashooter cost. N08 has multiple drops. The source split correlates with the shooter label. All four positive counts come from Rule. These are intentionally varied snapshots from only two games.

## Snapshot results and gate

The [portable result summary](../../scripts/ai/diagnostics/pool_v3_results.json) records the configuration, attempted outputs, errors, elapsed times, usage subtotals and gate result. The original local JSONL has SHA-256 `45b5d723d2e409a28ccf3e0f5077be5fb6d20b733b27b1581efa4c05d243b957`. Each of the 18 attempted requests had a distinct session digest.

| Request | Planned | Attempted | Valid | Technical failure | Unsent | Correct or legal / attempted | Gate credit / planned |
|---|---:|---:|---:|---:|---:|---:|---:|
| Payable sun | 8 | 5 | 5 | 0 | 3 | 5/5 | 5/8 |
| Peashooter shortfall | 8 | 5 | 4 | 1 | 3 | 4/5 | 4/8 |
| Sustained shooters | 8 | 4 | 4 | 0 | 4 | 4/4 | 4/8 |
| Original choice and ticks | 8 | 4 | 4 | 0 | 4 | 4/4 | 4/8 |

The gate uses fixed denominators. Missing responses earn no credit. Unsent cases supply no observations of accuracy. There were zero incorrect returned integers, malformed model outputs or invalid action proposals. The single transport error counts as a failed attempt. The unexecuted jobs were N05 shooters and action plus all twelve jobs for N06–N08. No new Apple requests were made.

| Case | Returned payable, gap, shooters | Original choice | Decoded proposal | Requested ticks |
|---|---|---:|---|---:|
| N01 | 100, 0, 1 | 1 | Plant Peashooter, slot 0, row 0, column 1 | 500 |
| N02 | 100, 0, 1 | 81 | Collect the sole drop | 100 |
| N03 | 50, 50, 1 | 65 | Collect the sole drop | 250 |
| N04 | 125, 0, 2 | 0 | Wait | 1,000 |
| N05 | 0, transport failure, unsent | — | Unsent | — |

The model identified zero payable sun on N05 with a negative balance and an unclicked drop. It correctly counted two sustained shooters on water row 3 in N04. Across the four action requests, Peashooter was legal in N01, N02 and N04. One proposed planting, one collecting and one waiting. N03 had insufficient funds for Peashooter. Both available collection opportunities were selected. These proposals were never applied to the engine. No long-term intent, hit prediction, income trajectory or optimality follows from them.

### Timings and availability

- The snapshot phase used 93.697 s of 1,200 s. The sum of call durations was 93.670 s. For the 17 completed calls the mean was 4.598 s, the median 4.018 s and the maximum 7.571 s. Median time to the first complete CLI event was 0.085 s and to the completed agent message 3.104 s. First model token timing is unknown.
- The failed call lasted 15.500 s. Monotonic offsets in seconds were version check 0.019, login check 0.041, process launch 0.042–0.044, first CLI event 0.088, cleanup start 15.498, observed exit 15.500 and cleanup end 15.500. Cleanup took 0.002237 s. Neither a final agent message nor a completed turn was observed. Both the 90 s call and 1,200 s stage limits still had time left.
- [The CLI adapter](../../scripts/ai/pvz_ai/codex_cli.py) classified the failure as `api_transport`. It stops on a reported CLI failure, including a connection or reconnecting diagnostic. The sanitized category cannot identify which underlying condition occurred. There is no evidence of an approval rejection, required login change, expired budget, tool use or game loss. Server timing and internal transport activity remain unknown. Raw CLI streams, secrets and private reasoning are excluded.
- The 17 usage reports sum to 207,389 input and 408 output tokens. Reported subcounts include 35,328 cached input and 124 reasoning output tokens. The failed call's usage is unknown, so the total for all 18 is unknown. There is no cost estimate.

## Game status and source traces

Codex used 18 of the overall 432 allowed attempts in the snapshot phase. The game phase used zero episodes, decisions, calls and ticks. There is no game wall time, terminal outcome, first shooter, final formation, loss count or series of confirmed Codex transitions to report. The backend's ability to sustain a complete episode remains unverified. Task 013B remains a separate historical run. No automatic continuation is scheduled.

The following two runs were sampling only. Both used the SDL executable reporting engine version `0.3.1`, build `0.3.1-12-ga86e5ac74335`. They began at board tick 1,242. Each used a fresh AI profile. Their outcomes played no role in sample selection.

| Source | Native outcome | Confirmed steps | Executed ticks | Runner seconds | Model calls |
|---|---|---:|---:|---:|---:|
| Rule | won | 465 | 28,571 | 2.161 | 0 |
| Random, policy seed 1401 | lost | 259 | 18,915 | 1.749 | 0 |

### Three source-only checks of financial labels

These adjacent transitions are from the sampling policies. They illustrate the accounting at frozen boundaries. Their actions and outcomes were excluded from all model requests. Each pair below is (balance, pending). The small step sizes belong to the sampling policies.

| Source decisions | Public state → action → confirmed state |
|---|---|
| Rule 86–88, including N01 | (75, 0) → collect for 1 tick → (75, 25) → plant Peashooter at (0,1) for 1 tick → (−25, 25), seven plants → wait 80 → (0, 0). |
| Rule 247–250, including N02 | (75, 0), two drops → collect twice for 1 tick each → (75, 25) → (75, 50), no drops → plant Peashooter at water cell (2,0) for 1 tick → (−25, 50) → wait 80 → (25, 0). |
| Random 27–29, including N05 | (0, 25), one drop → plant Lily Pad at (3,6) for 10 ticks → (−25, 25), one drop → collect for 3 ticks → (−25, 50) → wait 129 → (25, 0), one new drop. |

## Integration and verification

[Evaluation](../../scripts/ai/evaluate.py) now accepts `--agent llm --backend codex`. Apple remains the default. A small `LLMAgent` subclass fixes zero retries and no plan, rejects a repeated CLI session, and attaches sanitized call timing, digest and available usage to the existing trajectory. [Runner](../../scripts/ai/pvz_ai/runner.py) passes its absolute deadline after reset. It starts timing immediately before reset, excludes worker startup and final shutdown, and sums confirmed executed ticks after the intro. A 100–1,000 tick proposal can be shortened at the remaining budget or an engine boundary. The game advances only on confirmed step requests and remains frozen during inference. An unconfirmed step is never resubmitted. A wall budget expiry is an interruption. CLI and validation faults remain distinct from native terminal results.

The [existing reader](../../scripts/ai/read_trajectory.py) and frozen prompt and scoring files are unchanged. [The pool summary](../../scripts/ai/summarize_pool.py) now includes latency, extra reported usage, choices with legal shooters, requested tick counts, final shooter columns and placement counts no longer present. Disappearance alone cannot distinguish combat deaths from one-shot plants.

Before generation, 18 offline CLI and pool checks passed, including validation of a synthetic Codex call through Runner and the independent reader. The gate was exercised at 7/8 per category, below threshold, on an invalid action and on an availability failure. The offline checks also covered deadline clipping, time accounting and session reuse. Synthetic calls were confined to tests. After the stop, all 18 checks and 14 LLM regression tests passed, including the added summary checks. The actual Codex-to-game path has only offline coverage.

## Commands

### Offline review, no generation or gameplay

Run from the repository root. The first three commands work with committed data. The remaining commands use ignored logs on the run machine. The last command rescans the batch and returns 1 because admission failed.

```sh
python3 -m json.tool scripts/ai/diagnostics/pool_v3_results.json
python3 -B -m unittest discover -s scripts/ai -p 'test_codex*.py' -v
python3 -B -m unittest discover -s scripts/ai -p 'test_llm_agent.py' -q
python3 -B scripts/ai/pool_snapshots.py logs/task014
python3 -B scripts/ai/read_trajectory.py logs/task014/rule.jsonl
python3 -B scripts/ai/read_trajectory.py logs/task014/random.jsonl
python3 -B scripts/ai/compare_backends.py pool logs/task014/snapshots
```

### Live sampling commands already executed

Each command starts one real game with no model calls. Output creation is exclusive.

```sh
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --episodes 1 --max-decisions 1000 --max-ticks 45000 --max-seconds 300 --agent rule --trajectory logs/task014/rule.jsonl
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --episodes 1 --max-decisions 1000 --max-ticks 45000 --max-seconds 300 --agent random --seed 1401 --trajectory logs/task014/random.jsonl
```

### Live model commands and conditional game

The first command generates real requests and requires a fresh output directory. It ran once and exited 1. The second command would launch a real game and additional model calls only on a passing exit code. It was never invoked. This documents the conditional sequence. The Task 014 stop rule precludes another run.

```sh
python3 -B scripts/ai/compare_backends.py pool logs/task014/snapshots --generate &&
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --episodes 1 \
  --agent llm --backend codex --prompt baseline --max-retries 0 --max-calls 400 \
  --max-decisions 400 --max-ticks 40000 --max-seconds 3600 --trajectory logs/task014/game.jsonl
```

## Delivery note

After the experiment, automatic approval review timed out before staging the ten listed Task 014 files with `git add`. It returned a rejection for the review deadline and explicitly allowed one identical retry. The first command left the index unchanged. The same staging request was resubmitted without broadening permissions or changing the file list. No model or game operation was retried.

## One authorized rerun

The user authorized one fresh run after the interruption. Starting commit `92c1255e5fc47d2501f274ce478be1fd955ca117` was clean on `ai-dev`. We reused the exact eight frozen cases, Task 012 questions, original choice order, thresholds and budgets above. No resampling, extra probes, new Apple calls or prompt changes. Reconstructing from the Rule and Random traces verified every case and all 32 request fingerprints. The 18 targeted offline tests passed before generation. Separate files under ignored `logs/task014b/` preserve the first batch and distinguish this one. [Portable rerun results](../../scripts/ai/diagnostics/pool_v3_rerun.json) include the response and timing summaries.

### Prior failure and power state

Local macOS power history records clamshell sleep at 15:28:51 Pacific on December 15. The first batch file was created at 15:27:32. Its last request began 78.197 monotonic seconds after batch start, approximately 15:28:50.7 local time. A dark wake occurred at 15:48:54 and the log closed at 15:49:00. File creation to last write spanned 1,288.392 s, versus 93.697 s recorded by the batch clock. The close timing supports sleep as a plausible contributor to the transport interruption. There is no server-side causal evidence. The unchanged Runner and adapter measure monotonic time, which here excluded almost all of the sleep interval. For this run `caffeinate -i` inhibited idle sleep only during the commands. It does not prevent lid closure or change persistent power settings.

### Rerun admission results

The independent batch completed in 116.921 s. All 32 requests were attempted once and valid, with 32 distinct session digests. There were no technical failures, retries, schema rejections or missing jobs. The mean, median and maximum call times were 3.652, 3.288 and 11.898 s. Reported usage was 383,546 input and 543 output tokens, with 8,832 cached input and 20 reasoning output tokens reported as subcounts. The snapshot log SHA-256 is `9e923433122e524e12e5cce3d3d551bda40fd46ffcf9724e1e9e32622105263b`.

| Gate check | Required | Rerun |
|---|---:|---:|
| Completed requests without availability or isolation failure | 32/32 | 32/32 |
| Payable sun correct | ≥7/8 | 8/8 |
| Peashooter shortfall correct | ≥7/8 | 8/8 |
| Sustained shooter count correct | ≥7/8 | 8/8 |
| Legal action and tick choice | 8/8 | 8/8 |

**Gate passed.** On N05 the model returned 0 payable, a 100-sun shortfall and zero shooters. The previously interrupted shortfall request completed in 3.753 s. The four zero-shooter questions now have valid answers. The board set was already frozen and partially seen in the first batch. These results do not establish generalization to other boards.

| Case | Original ID | Proposal | Ticks |
|---|---:|---|---:|
| N01 | 1 | Peashooter (0,1) | 100 |
| N02 | 81 | Collect sun | 100 |
| N03 | 65 | Collect sun | 100 |
| N04 | 11 | Peashooter (2,2) | 1,000 |
| N05 | 1 | Collect sun | 100 |
| N06 | 11 | Collect sun | 185 |
| N07 | 87 | Collect sun | 100 |
| N08 | 1 | Collect sun | 100 |

All six snapshots with a collectible led to a collection proposal. Peashooter was legal in three snapshots and selected twice. On the identical N04 input, the original run proposed a wait and this run proposed planting on a pad. Snapshot actions had no game effects.

### One live Adventure 3-1 episode

**Native victory, `won / terminal`.** Run `77d7550738b34d0a95ee2f6d8220dc17`, episode `ep1`, engine `0.3.1-12-ga86e5ac74335`. The isolated first-adventure fixture had 50 sun, the same six fixed cards and no purchases. The deck came from the fixture. This run used no human input, fallback, training, checkpoint or restart.

| Measure | Observed | Limit |
|---|---:|---:|
| Decisions / confirmed steps | 119 / 119 | 400 decisions |
| Game model calls | 119 | 400 |
| Total rerun calls including snapshots | 151 | 432 |
| Executed simulation ticks | 24,198 | 40,000 |
| Episode wall seconds | 478.696 | 3,600 |
| App retries / model errors / unconfirmed steps | 0 / 0 / 0 | 0 retries |

Runner time includes reset and excludes worker startup and final shutdown. End-to-end evaluation took 479.998 s. The board advanced from tick 1,242 to 25,440. The engine had generated 10/10 waves by step 108. This counts spawns. The reward and terminal phases followed later. Completed flags were null in Adventure.

All 119 game inputs were reconstructed from the corresponding pre-step observations, complete ordered legal lists and real remaining calls (400 down to 282). Each matched the logged input. No diagnostic question, score, plan or prior message was added. The 119 session digests were unique and disjoint from both snapshot batches. Independent trajectory validation confirmed all choices, tick and revision changes and the final result. Observed tick differences sum exactly to the 24,198 executed ticks. There was no extra simulation time between calls.

Mean, median and maximum game call latency were 3.989, 3.629 and 10.349 s. Calls took 474.699 s in total. Game usage was 1,434,839 input and 3,838 output tokens, including reported subcounts of 35,328 cached input and 1,400 reasoning output tokens. The CLI did not provide a separate total token field. The requested configuration is recorded, with server build, effective temperature, internal transport attempts and pricing unknown. Trajectory SHA-256 is `a98cb35cd8be83e3d31900ebe6f72c79aa31d3e3a90752055d979dbb7ae3e1b2`.

### Economy, defense and timing

| Action | Confirmed | Share |
|---|---:|---:|
| Collect sun | 81 | 68.1% |
| Plant | 27 | 22.7% |
| Wait | 11 | 9.2% |

Collection was available on 87 boundaries. The model collected on 81, including all 17 with 50 payable. Five of the other choices planted and one waited during settlement. Payable funds ranged from 0 to 250, with the peak before step 98. Pending was zero at every recorded game decision boundary. Of the 81 collected objects, 51 were plant-produced and 30 came from the sky. All were worth 25. The balance reconciles exactly as 50 + 1,275 + 750 − 1,975 = 100.

The first legal sustained-shooter opportunity came at step 10. The first confirmed Peashooter was step 14, submitted at board tick 4,593 (3,351 simulated ticks after reset) and visible at 4,693 on row 4, column 1. Across 45 boundaries with a legal shooter, choices were 26 collections, 10 Peashooters, 2 Repeaters, 6 Lily Pads and 1 Sunflower. All six rows had a shooter after step 55. The first Repeater appeared at step 99.

| Row | Final sustained shooters by column | Other plants |
|---|---|---|
| 0 | Peashooter 1, 3 | Sunflower 0, 2 |
| 1 | Peashooter 1 | Sunflower 0, 2 |
| 2 (water) | Peashooter 1, 2, 3 | Lily Pad 1, 2, 3 |
| 3 (water) | Peashooter 1, 2 and Repeater 3 | Lily Pad 1, 2, 3, 4 and Wall-nut 4 |
| 4 | Peashooter 1 | Sunflower 0, 2 |
| 5 | Peashooter 1 and Repeater 2 | Sunflower 0 |

Placements cost 350 for seven Sunflowers, 1,000 for ten Peashooters, 175 for seven Lily Pads, 400 for two Repeaters and 50 for one Wall-nut. No Cherry Bomb was used. All 27 plants remained. The Wall-nut finished with 3,440 HP. All six ordinary mowers were still available at entry to settlement. Their count fell to four and then zero during settlement. This matches [Board::UpdateLevelEndSequence](../../src/Lawn/Board.cpp#L1773), which converts remaining mowers to coins. No combat mower loss was observed.

The model requested 100 ticks 85 times and 1,000 ticks six times. Of 25,262 requested ticks, 1,064 were cut at two native phase boundaries. The short intervals supported repeated collection. The traces alone cannot establish why any interval was selected or whether a different one would perform better.

### Five confirmed sequences

Each row follows adjacent real game steps. Coordinates are zero-based. The portable summary provides individual before and after values for every step below.

| Steps | Public state → action → confirmed result |
|---|---|
| 10–14 | 100 payable and a row 4 zombie center near column 8.03 → plant a Sunflower at (4,0) for 400 ticks → 50 payable and three drops. Collect three times for 100 ticks each → 125. With that row's center now near 6.60, plant Peashooter (4,1) for 100 ticks → 25 and a live shooter. |
| 51–55 | 50 payable → Lily Pad (3,1) for 500 ticks → 25 and three drops. Three 100-tick collections → 100. Plant Peashooter (3,1) for 100 ticks → zero funds, both layers present and firepower in every row. |
| 96–99 | 200 payable → two collections over 450 and 500 ticks → 250. Place a pad at (3,3) for 100 ticks → 225. Plant Repeater there for 100 ticks → 25. Two drops remained available. |
| 111–114 | 75 payable → collect for 100 ticks → 100. A row 3 zombie center was at about 4.42. Place Lily Pad (3,4) for 100 ticks → 75 and an eating zombie. Add Wall-nut there for 200 ticks → 25 and 3,800 HP. Wait 1,000 ticks → 3,440 HP and five visible drops. Coordinates describe centers. The eating state and HP change come from observations. |
| 117–119 | 75 payable → collect with 1,000 ticks requested → 100 and `finishing` after 580 ticks. Wait 1,000 → still settling. Wait another requested 1,000 → `won` after 356 ticks. |

The episode demonstrates a complete model-controlled run with native economy, land and water defenses and settlement. The visible choices include building the economy even when a shooter was affordable, then providing coverage in all lanes. We cannot infer hidden intent, stable win rate, deck selection ability or Survival Endless performance. The Rule and Random episodes supplied cases only. Engine randomness was uncontrolled.

### Rerun commands

Offline review from the repository root. The first command works with committed files. The others need the run machine's ignored logs.

```sh
python3 -m json.tool scripts/ai/diagnostics/pool_v3_rerun.json
python3 -B scripts/ai/compare_backends.py pool logs/task014b/snapshots
python3 -B scripts/ai/read_trajectory.py logs/task014b/game.jsonl
python3 -B scripts/ai/summarize_pool.py logs/task014b/game.jsonl
```

These live commands were executed once each. The first starts model generation. Its successful gate admitted the second, which starts a new SDL worker and calls Codex for gameplay. Both write exclusively to fresh paths. The rerun has ended.

```sh
/usr/bin/caffeinate -i python3 -B scripts/ai/compare_backends.py pool logs/task014b/snapshots --generate
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --episodes 1 --agent llm --backend codex --prompt baseline --max-retries 0 --max-calls 400 --max-decisions 400 --max-ticks 40000 --max-seconds 3600 --trajectory logs/task014b/game.jsonl
```
