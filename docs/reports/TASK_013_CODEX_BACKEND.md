# Task 013 — Codex CLI and known pool snapshots

**The adapter connected, but the formal comparison is incomplete.** One real Codex action probe succeeded. The first formal Codex request timed out. Apple completed all 32 formal requests. There are zero paired valid formal answers, so this study cannot rank the backends. No games, new samples, training or prompt search were run.

## Scope and controls

The base was `19ae02ff` on `ai-dev`, macOS ARM64. The study reused [Task 012](TASK_012_REPRESENTATION_AND_ACTION_ORDER.md) H01–H08 as a **known regression set**. The local [comparison driver](../../scripts/ai/compare_backends.py) verifies the frozen [manifest](../../scripts/ai/diagnostics/pool_v2_design.json), regenerates the original requests and checks the ordered action table against the public snapshot. These boards and their labels were previously examined. There is no fresh blind test.

Both backends were assigned the same 32 requests in H01–H08 order. For each snapshot the three separate integer requests cover payable sun, additional sun needed for a Peashooter, and the sustained shooter count in one row. The fourth request chooses one legal action by its original index and 100–1,000 ticks. Every request uses the baseline `adventure-spatial-v4`, `lawn-layers-v2`, original display, all legal actions, 450 displayed calls remaining and no plan or additional facts. The fixture is first-time Adventure 3-1 with its original six cards. No action was executed on a Board.

[Task 012's encoder and scorer](../../scripts/ai/diagnose_representation.py) are unchanged. Encoding receives the public observation, legal list, queried row and local case ID. The case ID is used for bookkeeping only. Only game instructions and the compact request text go to Codex as prompt content. Neither backend gets a sample label, source policy, saved choice, outcome, report or scoring feedback. Local checks independently verify labels. Each output is scored after the call. No prior answers are fed forward.

| Setting | Codex CLI | Apple Foundation Models |
|---|---|---|
| Configured model | `gpt-6.2-sol`, reasoning effort `low` | `SystemLanguageModel.default` |
| Runtime | Local CLI 0.177.4, existing ChatGPT login, online service | Existing on-device Swift helper |
| Per request / batch wall limits | 45 s / 900 s | 15 s / 180 s |
| Temperature and output allowance | CLI defaults, no matching temperature or output-token cap asserted | 0.6 and 80 output tokens |
| Isolation | New CLI process, temporary directory and ephemeral thread | New helper process and model session |
| Response constraints | JSON Schema, required integer fields and action bounds | Swift GenerationSchema with integer fields and action bounds |
| Application retries, takeovers | 0, none | 0, none |

The Codex model and effort were selected from the installed CLI catalog and set on every invocation. They are the requested configuration. The output does not independently attest a server-side model build or effective temperature. Codex adds its own system context and a short restriction to the supplied snapshot. Its instructions and game JSON are passed together on stdin. Apple separates instructions and prompt and measures a prospective SDK transcript. The two systems have different tokenization, service overhead, tool environments, generation constraints and latency. An eventual comparison would measure the entire configurations.

## Isolation and failure behavior

- [CodexCLI](../../scripts/ai/pvz_ai/codex_cli.py) implements the existing `config` and `generate(inputs)` backend contract. The adapter checks the pinned version and requires the exact ChatGPT login status before generation. An environment allowlist drops API credentials, alternate endpoints and development thread variables. The CLI uses the OpenAI provider and `forced_login_method="chatgpt"`. The adapter never opens an authentication file or falls back to an API key, Rule or Random.
- Each invocation uses `codex exec` with no daemon, no resume, `--ephemeral`, `--ignore-user-config`, a read-only sandbox and approvals set to never. The private working directory outside the project holds only the response schema supplied by the adapter. Project instruction loading, history persistence, skills instructions, web search, shell, apps, plugins, memory and several other features are disabled. The CLI feature listing still showed `unified_exec` enabled despite a disable request. An independent macOS process policy denies reads and writes to the checkout, session archives, memory and history paths and prevents execution of binaries other than the selected executable. Offline tests checked CLI startup, denied access to a project file and denied execution of another program. See the [Codex configuration reference](https://developers.openai.com/codex/config-reference/) and [non-interactive execution guide](https://developers.openai.com/codex/noninteractive/).
- The decoder rejects tool events, malformed or duplicate keys, extra fields, out-of-range choices and invalid ticks. It expects a single thread, completed turn and final response. Only a digest of the thread ID is retained to check reuse within the batch. The driver calls the backend once per job and uses the original action decoder. Timeouts kill and reap the process group. Failures such as authentication, permission, quota, unavailable model and transport timeout stop the affected batch. No application retries are issued. Internal transport behavior cannot be fully observed from the CLI event stream.
- Logs contain request fingerprints, sanitized result fields, duration, available usage and errors. CLI stdout, stderr, hidden reasoning, raw thread IDs and secrets are excluded. Exclusive creation prevents overwriting or silently restarting a recorded batch. A successful action probe is required before formal generation.

## Observed attempts

| Batch | Attempts / allowance | Valid outputs / attempts | Unattempted formal jobs | Call seconds | Stop |
|---|---:|---:|---:|---:|---|
| Codex connectivity, D03 | 1/2 | 1/1 | — | 7.389 | complete |
| Codex formal | 1/32 | 0/1 | 31 | 45.014 | `api_timeout` |
| Apple formal | 32/32 | 32/32 | 0 | 55.720 | complete |

The one D03 probe returned choice 21, mapping to slot 0, row 3, column 1 (Peashooter), with 100 ticks. The CLI reported 12,308 input tokens, zero cached input tokens, 20 output tokens and zero reasoning output tokens. The probe is outside the formal set. No second probe was made.

The formal Codex H01 payable request produced no answer or usage before the deadline. The single-call budget includes CLI checks and startup. The timeout record does not locate the delay within that path or establish a quota, authentication or model failure. It counts as one technical failure. No fact accuracy or formal action rate can be computed for Codex. The unattempted jobs were H01's gap, shooter and action requests and all 28 jobs for H02–H08.

Automatic approval review rejected a proposed invocation for the remaining 31 requests because the availability stop condition applied. That invocation did not run. The timeout was never repeated. The unaffected Apple batch ran independently. No user action is needed for the offline deliverables. For another live Codex evaluation, first confirm service availability and explicitly authorize a separate bounded follow-up. There is no evidence requiring a new login, an API key or a billing change.

### Apple formal results

| Task | Valid | Correct | Input / output tokens | Call seconds |
|---|---:|---:|---:|---:|
| Payable | 8/8 | 5/8 | 15,869 / 102 | 14.044 |
| Peashooter gap | 8/8 | 0/8 | 15,997 / 101 | 13.618 |
| Sustained shooters | 8/8 | 3/8 | 15,925 / 88 | 13.380 |
| Action | 8/8 | No unique target | 16,669 / 179 | 14.678 |

The 24 integer answers scored 8/24. All 32 requests fit the SDK budget. The prospective input count matched post-call input on every request. Total counts were 64,460 input and 470 output tokens. The SDK's separately measured whole-transcript sum was 64,802 and its per-call peak was 2,524. The mean elapsed time was 1.741 s per call. Missing Codex usage is unknown and has no inferred value.

Each triple gives payable, gap and shooters from independent requests. Coordinates and slot indices are zero-based. All eight normal responses mapped back to a legal action.

| State | Labels | Apple answers | Original ID | Plant, row, col | Ticks |
|---|---|---|---:|---|---:|
| H01 | 50, 50, 0 | 100, 10, 1 | 1 | Sunflower, 0, 0 | 100 |
| H02 | 100, 0, 0 | 100, 50, 1 | 1 | Peashooter, 0, 0 | 100 |
| H03 | 50, 50, 1 | 100, 100, 1 | 2 | Sunflower, 0, 1 | 100 |
| H04 | 100, 0, 1 | 100, 90, 2 | 43 | Lily Pad, 3, 8 | 1,000 |
| H05 | 100, 0, 1 | 100, 100, 2 | 2 | Peashooter, 0, 3 | 100 |
| H06 | 25, 75, 2 | −20, 100, 2 | 1 | Lily Pad, 2, 5 | 100 |
| H07 | 75, 25, 2 | 75, 100, 1 | 1 | Sunflower, 0, 3 | 100 |
| H08 | 100, 0, 2 | 100, 100, 2 | 4 | Peashooter, 0, 6 | 1,000 |

Apple selected a shooter in three of four states with a legal Peashooter placement. It chose a pad in H04. All six land plants went to row 0. There were no collection or wait choices. These are separate, known snapshots. No inference about saving over time, winning, new-state generalization or superiority over Codex follows.

## Verification and use

The offline suite passed 32 tests. It includes mock CLI event parsing, a real sleeping process timeout without model invocation, login refusal, action and tick validation, request equality, no-retry stopping, budget expiry and the existing regression suite. Synthetic events did not enter the reported results. The Task 012 input lock stayed valid. No game source, game resources, personal profile or model dependencies changed.

```sh
python3 -B -m unittest discover -s scripts/ai -p 'test_*.py' -q
python3 -B scripts/ai/compare_backends.py probe logs/task013
python3 -B scripts/ai/compare_backends.py codex logs/task013
python3 -B scripts/ai/compare_backends.py apple logs/task013
```

The three review commands read existing ignored logs without any model calls. The incomplete Codex review deliberately exits 1 after printing its summary. The driver used these same batch names with `--generate` for the recorded attempts. It creates a fresh log exclusively, uses the original [Apple config](../../scripts/ai/llm.example.json), and checks the probe before a formal batch. The public Python interface accepts `LLMAgent(CodexCLI(), max_retries=0, max_calls=450)`. No full game runner was invoked. Decisions about new samples or full episodes remain with the user and ChatGPT.
