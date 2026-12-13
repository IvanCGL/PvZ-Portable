# Task 008 — First replaceable LLM agent

**The first live model episode won Adventure 1-1.** Apple's on-device language model made 65 decisions through the existing Python [Environment and Runner](TASK_007_AGENT_FRAMEWORK.md). All 65 actions executed. The worker reported the native terminal result `won` at tick 7224. No fallback, human input or prompt changes were used. Two subsequent one-call tests deliberately stopped at their budgets. These runs validate integration on the tutorial only.

## Setup and first run

Tested on macOS 26.6 ARM64 with Python 3.9.6, Swift 6.3.3 and the macOS SDK in Command Line Tools. The repository started at `c8a2919` on `ai-dev`. The existing SDL game executable reported engine `0.3.1`, build `0.3.1-7-g3cd3cf51153f`. The C++ engine, rules, build files and game protocol are unchanged.

This adapter uses [Apple Foundation Models](https://developer.apple.com/documentation/foundationmodels/generating-content-and-performing-tasks-with-foundation-models) locally. It requires an eligible Mac with Apple Intelligence enabled, the system model available and access to the system model service. Use a current SDK with the macOS 26.4 token-counting APIs. No network endpoint, API key, pip installation or downloaded project dependency is required. In the test sandbox, model availability alone succeeded but generation could not reach the service. Actual generation and gameplay ran with normal host access.

From the repository root in a graphical login, with the existing game build and resources, run the following. The Swift compilation is needed once per helper source change.

```sh
mkdir -p logs/task008
xcrun swiftc -module-cache-path logs/task008/swift-cache scripts/ai/foundation_models.swift -o build-mac/pvz-foundation-models
run=$(mktemp -d logs/task008/run.XXXXXX)
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --agent llm --episodes 1 --llm-config scripts/ai/llm.example.json \
  --trajectory "$run/game1.jsonl"
python3 scripts/ai/read_trajectory.py "$run/game1.jsonl"
```

Omit `--trajectory` to disable detailed recording. The CLI creates a new file and refuses to overwrite prior traces. Keep local configs, logs and model responses in ignored `logs/task008/`. The compiled helper is in ignored `build-mac/`.

### Configuration used

The [example JSON](../../scripts/ai/llm.example.json) is also the CLI default. Copy it to an ignored location to customize it. Only use a trusted configuration because `api_address` names the local executable invoked directly, with paths relative to the working directory. This backend exposes the system default model, with no user-selectable weight revision. It rejects unknown model names. It has no credential fields.

| Setting | Live value |
|---|---|
| Backend and model | `apple_foundation_models` / `SystemLanguageModel.default` |
| API address | `build-mac/pvz-foundation-models` |
| Temperature and output cap | 0.6 and 80 response tokens |
| Single call timeout | 15 seconds including helper startup |
| Policy prompt | `adventure-1.1-v1` |
| Default episode limits | `--max-seconds 300 --max-decisions 80 --max-ticks 30000 --max-calls 90` |
| Retry limit | `--max-retries 1` per decision, configurable from 0 to 2 |

Use the same Python API as other policies.

```python
from scripts.ai.pvz_ai import Budgets, Environment, FoundationModels, LLMAgent, Runner, evaluate

agent = LLMAgent(FoundationModels.load("scripts/ai/llm.example.json"))
runner = Runner(Environment("build-mac/pvz-portable", "assets"), agent,
                Budgets(max_seconds=300, max_decisions=80))
results, summary = evaluate(runner, episodes=1)
```

## Decision and failure handling

- [LLMAgent](../../scripts/ai/pvz_ai/llm_agent.py) implements the existing `reset` and `decide` interface. Reset clears call counters and pending records. Each attempt gets a fresh [Swift model session](../../scripts/ai/foundation_models.swift). To replace the backend, implement the [Backend contract](../../scripts/ai/pvz_ai/llm_backend.py) with public configuration, visible output, optional usage and stable errors. Keep secrets out of this public config.
- The [versioned prompt](../../scripts/ai/pvz_ai/llm_prompt.py) includes goals, mechanics, timing, public terrain and entities, tutorial, wave, cards, funds, remaining calls and **all** current legal actions in engine order. Plant coordinates convey occupancy on this single-layer fixture. There is no future spawn data, RNG, policy recommendation or private engine input.
- The model selects a unique label containing the action type and list index, and an integer tick count. This policy offers 100–1000 ticks to bound the number of decisions needed for long simulation intervals. The game protocol still accepts 1–1000. Guided generation constrains both fields. Python rejects invalid JSON, duplicate keys, non-finite values, extra fields, unknown choices, booleans, floats and out-of-range ticks. It maps the label to the supplied action object. The runner checks legality again, clips to the remaining tick budget and dispatches once.
- Output validation failures and selected transient API failures can retry while the same observation remains frozen. Every attempt consumes the call budget. Nonretryable errors such as refusal or an unavailable model fail immediately. Exhausted API or decision retries produce `error`. The wall timer can interrupt a running helper. Call, wall, tick or decision cutoffs and manual interruption produce `interrupted`. Unconfirmed game requests are never replayed. The runner closes the worker on batch exit. There is no Rule or Random substitution.
- The shared [runner](../../scripts/ai/pvz_ai/runner.py) drains policy call records even when no decision is accepted. Each `model_call` includes decision index, attempt, episode call number, instructions, prompt, schema choices and bounds, visible JSON output or null, elapsed ns, error and usage. The start record holds effective settings and version. A successful call links to `decision` (full observation, legal list, action, proposed and requested ticks, decision time) and `transition` (actual ticks and new state). The [independent reader](../../scripts/ai/read_trajectory.py) checks these links, budgets and aggregate counts. No hidden reasoning is requested.
- [Evaluation](../../scripts/ai/pvz_ai/evaluation.py) reports attempts, completed games, outcomes, reasons, calls, retries, errors, token counts and timings. Completion uses all attempts. Win rate uses native wins plus losses, with null when none finished. Unknown token fields stay null in the corresponding aggregate if any attempt lacks the count. No cost estimate is made.

## Live results

| Run | Attempts | Won / lost / interrupted / error | Completion | Calls / retries | Confirmed ticks | Batch wall |
|---|---:|---|---|---|---:|---:|
| First full-budget run | 1 | 1 / 0 / 0 / 0 | 1/1 | 65 / 0 | 6368 | 54.272 s |
| One-call budget checks | 2 | 0 / 0 / 2 / 0 | 0/2 | 2 / 0 | 100 each | 3.855 s |
| All live attempts | 3 | 1 / 0 / 2 / 0 | 1/3 | 67 / 0 | 6568 | 58.127 s |

**First run** `efe8a9a79e09420ba837fd0da1ab3aac`. The reset snapshot was at tick 856. The model chose 3 plants (columns 0, 1 and 3), 9 sun pickups and 53 waits. It selected 100 ticks every time. Decision 58 executed 13 ticks before entering finishing at tick 6569. Decision 65 executed 55 ticks before winning at tick 7224. The other 63 steps each executed 100. Mean decision time was 807.44 ms including the model helper. Episode time was 53.017 s. The worker closed successfully.

**Budget checks** `1508b82b9844496995549a18a109f7ef`. The following second invocation used one process and two resets, bringing the total to three attempts. Expected CLI exit 2.

```sh
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent llm \
  --episodes 2 --max-calls 1 --trajectory "$run/call-limit.jsonl"
python3 scripts/ai/read_trajectory.py "$run/call-limit.jsonl"
```

Both `ep1` and `ep2` started with tick 856, revision zero, empty lawn and 150 sun. Each began at model call 1, planted once, then stopped with `call_limit`. No additional model call or game step occurred. Across both invocations, the win-rate denominator was one. The deliberate cutoffs test the framework and should be kept separate from regular play.

### Token counts

| Run | Input entries | Output entries | Full transcript |
|---|---:|---:|---:|
| Full-budget run | 60,591 | 1,578 | 61,909 |
| Budget checks combined | 1,860 | 48 | 1,900 |
| Total | 62,451 | 1,626 | 63,809 |

The helper calls `SystemLanguageModel.tokenCount(for:)` independently for transcript entries preceding the answer, the final response entry and the complete session. These are SDK counts, not billing data. The separately counted portions did not add up to the full transcript count. All three measurements are preserved. These totals cover only gameplay calls. Standalone model availability and structured-generation diagnostics are excluded.

## Verification and remaining limits

```sh
python3 scripts/ai/test_llm_agent.py -v
python3 scripts/ai/smoke_framework.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_adventure_episode.py build-mac/pvz-portable assets
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent rule --episodes 1
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --agent random --seed 42 --episodes 1
```

- **Live** — The independent reader verified 67 model inputs, outputs, decisions and transitions. Rule and Random also won their separate regressions with zero model calls. Framework and combat smokes passed, including lost replies, startup failure, terminal freeze and reset. After testing, no AI session directory remained. Aggregate hashes of names, modification times and contents matched before and after for seven resource files and 254 existing player files.
- **Offline only** — Six [unit tests](../../scripts/ai/test_llm_agent.py) use injected responses or failures to cover strict parsing, bounded retry, no step on rejection, reset, timeout versus wall cutoff and unknown usage. No live model call needed a retry. These tests are excluded from gameplay results.
- **Limits** — No native loss or live API failure during gameplay. No manual gameplay or window regression this round. Only the macOS on-device backend and first-time 1-1 are supported here. No deterministic replay, cross-process seed control, training or strategy ranking. The model's repeated minimum interval gives no evidence of fine-grained time planning.
