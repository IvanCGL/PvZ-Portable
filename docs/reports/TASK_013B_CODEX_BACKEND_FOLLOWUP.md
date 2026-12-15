# Task 013B — Codex availability on fixed pool snapshots

**Codex completed both probes and all 32 formal requests in 172.398 seconds.** It answered 24/24 fact questions correctly and returned 8/8 legal actions. The historical Apple reference scored 8/24 and 8/8 respectively. The backend is usable for another bounded snapshot experiment. This run did not assess gameplay.

## Scope and history

This run started on `ai-dev` at `c86d64d874a96260a39635219403669825e0e4cb` with a clean tree on macOS ARM64. [Task 013](TASK_013_CODEX_BACKEND.md) and its three logs are preserved. The eight Task 012 H01–H08 snapshots are a **known regression set**. They cover first-time Adventure 3-1 with six fixed cards. There were no new samples, Apple calls, game processes, gameplay steps, prompt revisions or policy takeovers in Task 013B.

| Task 013 only | Planned or cap | Attempted | Valid | Failed | Unexecuted | Total call seconds |
|---|---:|---:|---:|---:|---:|---:|
| Codex probe | Up to 2 | 1 | 1 | 0 | 1 unused slot | 7.389 |
| Codex formal | 32 | 1 | 0 | 1 | 31 | 45.014 |
| Apple formal, historical and non-contemporaneous | 32 | 32 | 32 | 0 | 0 | 55.720 |

In Task 013 the H01 payable request reached the 45 s timeout with no usable response or usage. Its stage and cause remain unknown. Automated approval review declined the proposed remaining 31 requests under that task's availability stop rule. Those requests never ran. The independent Task 013B allowance starts at the first probe. The new 90 s limit was chosen before testing and implies no diagnosis of the earlier timeout.

## Fixed protocol

- [The comparison driver](../../scripts/ai/compare_backends.py) checks the [Task 012 lock](../../scripts/ai/diagnostics/pool_v2_design.json) and reuses its original questions, compact encoder, action map and scorer. Both the historical Apple log and the new formal schedule matched all 32 request fingerprints. Each request carries the original `adventure-spatial-v4` instructions, `lawn-layers-v2` public board, every legal action in its original order, and the same displayed call budget of 450. Planning is off. Only the selected row is substituted for the shooter question. Labels, prior answers, scores and source policy stay outside the model request.
- [The adapter](../../scripts/ai/pvz_ai/codex_cli.py) pins CLI `0.177.4`, requested model `gpt-6.2-sol`, low reasoning effort and existing ChatGPT authentication. No API-key fallback. Each request checks version and login, then starts a new ephemeral, no-daemon process with a separate temporary directory, the existing tool restrictions and the macOS denial policy for the checkout and session history. Session digests are compared across probes and formal requests. The CLI does not attest an exact server build, effective temperature or internal transport attempts. Logs omit raw CLI streams, authentication material, raw thread IDs and private reasoning.
- One exclusive directory and one monotonic deadline cover both probes, all formal calls and cleanup. Each call gets the smaller of 90 s and the remaining 3,300 s batch allowance, including preflight and launch. Each attempted job is reserved before calling the backend. A trailing reservation without a result counts as interrupted. Expiry kills and reaps the active process group. Application retries are zero.
- D03 action then D02 payable must both return valid, isolated, decodable final responses. Probe accuracy plays no part in admission. Formal requests run in H01–H08 order with payable, gap, shooter count and action in separate sessions. A complete but invalid model output consumes one slot. Availability failures, missing final responses or isolation violations stop subsequent generation. Actions are decoded only. The original choice index and 100–1,000 tick bounds are enforced.

## Task 013B observations

D03 chose ID 0, wait 100 ticks, in 6.971 s. D02 returned 25 in 4.316 s. Both passed. The probes used 23,938 input and 76 output tokens combined. The new H01 payable request returned 50 in 3.593 s, within either nominal time limit. A different request duration on the same input cannot explain the old failure.

| Task 013B only | Planned | Attempted | Valid | Failed | Unexecuted | Sum of call seconds |
|---|---:|---:|---:|---:|---:|---:|
| Probes | 2 | 2 | 2 | 0 | 0 | 11.287 |
| Formal | 32 | 32 | 32 | 0 | 0 | 161.058 |
| Total | 34 | 34 | 34 | 0 | 0 | 172.345 |

The batch ended with `complete` after 172.398 s including scheduling, logging and cleanup. All 34 session digests were distinct. There were zero application retries, timeouts, reported isolation violations, schema failures, approval rejections or missing final responses. All calls finished in under 45 s.

### Fact scores and valid decisions

Only formal responses enter these denominators. Each fact type has eight valid answers out of eight planned on each side. An incorrect integer still counts as a structurally valid answer. Actions have no unique correct label.

| Metric | Task 013B Codex | Task 013 Apple, historical and non-contemporaneous |
|---|---:|---:|
| Valid responses / attempts | 32/32 | 32/32 |
| Payable sun correct | 8/8 | 5/8 |
| Peashooter shortfall correct | 8/8 | 0/8 |
| Sustained shooters in specified row correct | 8/8 | 3/8 |
| All facts correct / valid facts | 24/24 | 8/24 |
| Legal choice and ticks / action attempts | 8/8 | 8/8 |

The three integers below are payable sun, shortfall and shooters in the queried row. Codex matched the frozen labels in every case. Action entries give original choice ID, decoded action and ticks. Plant coordinates are zero-based (row, column). A collection ID in this table is the action index in that snapshot. The exact sun entity ID is recoverable from the frozen legal list.

| State | Row queried | Codex / labels | Apple answers | Codex action | Historical Apple action |
|---|---:|---|---|---|---|
| H01 | 3 | 50, 50, 0 | 100, 10, 1 | #79 collect, 100 | #1 Sunflower (0,0), 100 |
| H02 | 1 | 100, 0, 0 | 100, 50, 1 | #35 Peashooter (5,0), 100 | #1 Peashooter (0,0), 100 |
| H03 | 0 | 50, 50, 1 | 100, 100, 1 | #43 collect, 100 | #2 Sunflower (0,1), 100 |
| H04 | 2 | 100, 0, 1 | 100, 90, 2 | #44 collect, 100 | #43 Lily Pad (3,8), 1,000 |
| H05 | 5 | 100, 0, 1 | 100, 100, 2 | #117 collect, 100 | #2 Peashooter (0,3), 100 |
| H06 | 2 | 25, 75, 2 | −20, 100, 2 | #9 collect, 150 | #1 Lily Pad (2,5), 100 |
| H07 | 1 | 75, 25, 2 | 75, 100, 1 | #40 collect, 100 | #1 Sunflower (0,3), 100 |
| H08 | 4 | 100, 0, 2 | 100, 100, 2 | #15 Peashooter (3,2), 1,000 | #4 Peashooter (0,6), 1,000 |

Codex collected in all six snapshots where collection was legal. Apple collected in zero of six. Peashooter was legal in H02, H04, H05 and H08. Codex planted it in two of four and Apple in three of four. Codex chose the first collectible index when several existed (H01 and H03). The observations do not identify why a particular item or lane was chosen. The independent fact answers were never shown to the decision session.

### Latency and usage

| Formal calls | Task 013B Codex | Task 013 Apple, historical |
|---|---:|---:|
| Total / mean seconds | 161.058 / 5.033 | 55.720 / 1.741 |
| Median / maximum seconds | 4.174 / 13.450 | 1.671 / 2.274 |
| Input tokens | 387,320 | 64,460 |
| Output tokens | 766 | 470 |
| Cached input tokens reported | 52,992 across 6 calls | Unknown |
| Reasoning output token count reported | 239 | Unknown |

Token subcounts are shown separately without adding them to input or output. The two probes additionally reported 0 cached input and 39 reasoning output tokens. No token estimates were substituted for unavailable counters. The logs contain counts only for reasoning. The Apple SDK's separate whole-transcript count was 64,802. No corresponding CLI total was reported.

All offsets use the same monotonic clock within this batch. Each call records its start and the observable boundaries below. Times are seconds from that call's start except for the duration rows. Each column summarizes 32 formal requests independently.

| Milestone | Median | Maximum |
|---|---:|---:|
| Version check finished | 0.0206 | 0.0238 |
| Login check finished | 0.0415 | 0.0462 |
| Immediately before process launch | 0.0421 | 0.0468 |
| Launch returned | 0.0436 | 0.0487 |
| First complete CLI event observed | 0.0825 | 0.1018 |
| Final agent message observed | 3.7182 | 7.5066 |
| Turn completion observed | 3.7414 | 7.5069 |
| Process exit observed | 4.1733 | 13.4484 |
| Cleanup finished | 4.1744 | 13.4495 |
| Turn completion to exit duration | 0.5082 | 9.5751 |
| Cleanup duration | 0.000659 | 0.000971 |

The first event can be thread setup. First model token timing is unknown. The slowest call, H05 shooter count, had a completed turn at 3.873 s and observed exit at 13.448 s. In this case 9.575 s elapsed after the turn event. This gap is observable locally. Its cause is unknown. There is no evidence that the same delay occurred in Task 013. The timings cannot separately identify network, queuing, server inference or authentication work. The process group is reaped before returning to the caller. Normal cleanup duration measures local teardown from just before removing the temporary directory. On a timeout it also includes termination and reaping.

### Decision

**Ready for a further bounded snapshot study under the tested configuration.** The entire schedule completed with verifiable mappings. Codex answered more of these known questions correctly and took about 2.89 times the historical Apple call time. Apple used `SystemLanguageModel.default`, temperature 0.6, an 80-token output allowance and 15 s timeout. Codex uses its own CLI system context, tool restrictions, JSON Schema, generation defaults and remote service. The Apple helper uses local generation and a native generation schema. Timing, tokenization, caching, temperature and system instructions are not aligned. This compares whole configurations at different times. One pass provides no reliability guarantee. It cannot establish generalization, sustained economic behavior, gameplay quality or a win rate. Any new samples or game evaluation require a separate decision.

## Offline verification

From the repository root, the following commands read existing ignored logs or run offline tests. They do not generate model requests. The old Codex review exits 1 as expected for its recorded timeout. The reviewer reconstructs inputs, checks fingerprints, validates attempt order and rescores answers and decoded actions. All three Task 013 file hashes were unchanged after the new run.

```sh
python3 -B -m unittest discover -s scripts/ai -p 'test_codex_cli.py' -v
python3 -B scripts/ai/compare_backends.py followup logs/task013b
python3 -B scripts/ai/compare_backends.py apple logs/task013
python3 -B scripts/ai/compare_backends.py probe logs/task013
python3 -B scripts/ai/compare_backends.py codex logs/task013
```

To inspect individual sanitized results and event offsets offline on the run machine, use the local log.

```sh
python3 -B - <<'PY'
import json
from pathlib import Path
for line in Path("logs/task013b/followup.jsonl").read_text().splitlines():
    row = json.loads(line)
    if "result" in row:
        print(row["id"], row["task"], row["result"], row["seconds"], row["timing"], row["usage"])
PY
```

The 14 targeted tests passed. They cover split CLI events with simultaneous pipe traffic, timeout termination and reaping of a real sleeping child, batch expiration, interrupted attempts, probe gating, session reuse, invalid formal outputs, tool rejection, input isolation and action mapping. Synthetic events were confined to tests. A separate offline check verified the order of all 34 recorded timing sequences, cleanup durations, non-overlapping calls and matching D03 and H01 payable fingerprints across the two Codex runs.

### Live command already executed once

**This command requests real Codex generation.** It requires an unused directory and refuses to append to existing logs. The Task 013B allowance is exhausted. There is no resume or automatic follow-up.

```sh
python3 -B scripts/ai/compare_backends.py followup logs/task013b --generate
```

The recorded `followup.jsonl` SHA-256 is `c2ff66d03e514859c4b603040e4fe47923c04d369e7350b6dde8c76bca273cb8`. Detailed logs stay under ignored `logs/`.
