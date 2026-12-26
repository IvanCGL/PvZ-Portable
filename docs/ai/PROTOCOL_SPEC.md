# PvZ AI JSON Lines protocol v1

The [environment specification](ENVIRONMENT_SPEC.md) defines lifecycle, observations and actions. Tasks 003–006 implement `hello`, `close`, `reset`, `observe`, `get_legal_actions` and `step` for first-time Adventure 1-1 on macOS with vcpkg. The ordinary board actions are `plant`, `wait` and `collect_sun`. [Task 009](../reports/TASK_009_MULTI_LANE_ENVIRONMENT.md) adds first-time 1-4. [Task 010](../reports/TASK_010_POOL_ENVIRONMENT.md) adds 3-1 with the same v1 commands and step actions. [Task 015](../reports/TASK_015_POOL_SURVIVAL_NORMAL.md) adds Pool Survival Normal with automatic fixed repicks. [Task 016](../reports/TASK_016_AUTONOMOUS_LOADOUT.md) adds a separate fixture with `select_seeds`.

## Transport and envelopes

Python launches the C++ application executable directly with three pipes. Launch with `pvz-portable -ai-env -resdir=<absolute-assets> -savedir=<absolute-session-save>`, passing arguments as an array. The first valid `hello` starts initialization. The save directory must be a new, empty, owner-only (0700) directory under an OS temporary root. Only protocol frames go to stdout, including during startup and cleanup. Logs and diagnostics go to stderr, which Python drains separately. Every frame is one UTF-8 JSON object followed by LF. No BOM, blank lines, non-finite numbers, or duplicate object keys. Cap request frames at 64 KiB before the LF and responses at 4 MiB before the LF. A framing overflow is fatal to the connection. The client must allow startup time for resources and use bounded deadlines for commands.

Each request contains integer `version`, nonempty string `id` (1–64 ASCII letters, digits, underscores, or hyphens), string `command`, and object `args`. Use one outstanding request and a fresh ID for every request on that connection. IDs are for correlation, with no deduplication or retry guarantee. There are no unsolicited frames. Read a full response before sending the next request.

Each response contains `version` (server wire version), `id` (echoed request ID, or null when it cannot be safely extracted), and boolean `ok`. On success it contains object `result`. On failure it contains object `error` with stable string `code`, human-readable string `message`, boolean `fatal`, and object `details`. Validate the response ID and version before using it. Unknown request or action fields in v1 are invalid arguments. Clients can ignore extra response fields within v1. Incompatible schema or semantic changes require a new major version. Optional future features require an advertised capability. A v1 server rejects a request with another version using the v1 error envelope and advertises supported versions in the error details.

## Commands

| Command | Arguments | Successful result |
|---|---|---|
| `hello` | `{}`. First request. Can be repeated after handshake. | `engine_version`, `engine_build`, `state` (lifecycle state string), `capabilities` (string array), `modes` (enabled mode strings), `adventure_levels` (integer array), `step_actions` (supported action strings), `max_step_ticks` (1000). Initial success means engine initialization is complete. |
| `reset` | Adventure uses exactly `mode:"adventure"`, `fixture` and integer `level`. The allowed pairs are `adventure_smoke` with 1, `adventure_multi_lane` with 4 and `adventure_pool` with 21. Normal Survival uses exactly `mode:"pool_survival_normal"` and `fixture` set to `pool_survival_fixed_10` or `pool_survival_agent_10`. Hard and Endless use `mode:"pool_survival_hard"` or `mode:"pool_survival_endless"` with `fixture:"pool_survival_agent_10"`. All three Survival modes also accept `pool_survival_full_10`. Reject all extra fields and every `seed` value, including null. Other levels, fixtures and modes are unavailable. Future seed control requires its own capability. | `observation` with new episode ID and revision 0, plus nullable `seed` containing the applied seed if seed control was used. Intro ticks already executed are included in the observation. |
| `observe` | `{}` after a successful reset or checkpoint load. | Current frozen `observation` or the latched final snapshot, with no tick or revision change. Without an episode return `WRONG_STATE`. |
| `get_legal_actions` | `{}` after reset or checkpoint load. | `episode_id`, `revision`, `actions` array and `selection` (null except at a chooser). In Playing return wait first, then legal plants sorted by slot, row, col, then collectible sun sorted by ID, then any `fire_cob` groups by ID and row-major target order, then reachable Pool Survival shovel targets in lexicographic plant ID order. Terminal actions are empty. |
| `step` | Exactly `episode_id`, `revision`, `action` and `n_ticks` in a live episode. | Integer `requested_ticks` and `executed_ticks`, `stop_reason` (`budget`, `stage_transition`, `seed_selection`, `stage_started`, `finishing` or `terminal`), `events` array and the complete post-update `observation`. |
| `close` | `{}`. May follow hello in any connected lifecycle state. | `{"closing":true}` is the final frame before cleanup and exit. Python waits for the exit status. |
| `save_checkpoint` | Exactly `episode_id` and integer `revision` from an eligible chooser. | Unchanged `observation`. The worker has written the two native files inside its session. |
| `load_checkpoint` | Exactly `branch`, 32 lowercase hex digits issued by the controller. Fresh worker following hello. | Restored chooser `observation` including the new episode prefix. |

The current handshake reports `capabilities:["reset","observe","get_legal_actions","step","save_checkpoint","load_checkpoint"]`, `checkpoint_format:"pool-repick-v1"`, `step_actions:["plant","wait","collect_sun","select_seeds","shovel","fire_cob"]` and `modes:["adventure","pool_survival_normal","pool_survival_hard","pool_survival_endless"]`. State is `ready` before reset or load and follows the episode phase afterward, including `seed_selection`, `starting`, `stage_transition`, `finishing`, `won` and `lost`. The additive field `adventure_levels:[1,4,21]` advertises all three levels. Mismatched pairs return `INVALID_ARGUMENT` before mutation. No seed control is advertised.

### Controller-only Endless checkpoints

These two v1 commands never appear in `step_actions`, model prompts or action lists.
Clients can still play without checkpointing on older workers. A checkpoint client
must require both capabilities and the exact format above. Example request frames follow.

```jsonl
{"version":1,"id":"s1","command":"save_checkpoint","args":{"episode_id":"ep1","revision":80}}
{"version":1,"id":"l1","command":"load_checkpoint","args":{"branch":"f532547697464f009a5b60487a558fd3"}}
```

The second frame belongs to a **different** connection after its own `hello`. No
path, seed, observation patch, plan or native state is accepted in either frame.

* Save requires a matching episode and revision, full49 autonomous Pool Endless,
  positive stage, exactly two completed flags per stage, zero waves spawned, live
  `seed_selection`, no aim, submitted cards, animation or in-flight seeds. The
  stage-plan controller must have confirmed the preceding step and have no pending
  proposal. Saving and reading the chooser consume zero simulation ticks and decisions.
* The engine uses only `boundary.v4` and `handoff.cbor` in its own private directory.
  The controller validates and copies a trusted bundle before issuing load. There
  is no legacy save fallback. Malformed arguments give `INVALID_ARGUMENT`, a stale
  save gives `STALE_STATE`, and ineligible states give `WRONG_STATE`. A native
  save/load failure gives fatal `ENGINE_ERROR`. A controller verification failure
  also retires the worker without reset or replay.
* Restoration preserves the source tick, revision and native entity generations.
  The new run UUID (hex) yields `episode_id = "cp" + branch`. Every entity and
  occupancy reference gets that episode prefix. The old episode and revision pair
  is stale. The client compares the complete observation with just this identity
  substitution and rechecks the live selection. New decision and call indexes start
  at 1. Only confirmed new steps increment the local step and tick budgets.
* `episode_start.checkpointing` records the controller options. A successful restore
  adds `resumed_from`, exactly the source `checkpoint_saved.checkpoint` receipt.
  The receipt preserves the manifest digest ID, manifest and memory as stored.
  The source manifest includes parent costs through capture and hashes of the
  three files. The save row carries elapsed time through publication and
  `episode_end.result.elapsed_s` accounts for the entire segment.
* On save, `checkpoint_saved.checkpoint.manifest.warnings` lists any memory
  adjustments. On load, `episode_start.checkpoint_import` records the effective
  `memory` and `warnings` separately from the source. Readers of older traces
  use the original receipt when this field is absent. New traces summarize
  adjustments as `{operation, id, warnings}` entries in
  `episode_end.result.checkpoint_warnings`, where operation is `save` or `load`.
* A confirmed intent may come from any stage through the current chooser stage.
  A confirmed transition wait can already carry the new stage number.
  `plan_missing`, `plan_invalid`, `plan_stage_invalid` and `plan_episode_mismatch`
  mean the effective `prior_plan` is null. `preview_rebuilt` records a missing
  or stale cached preview. The controller always uses the live chooser with the
  new episode identity, distinguishing unknown from an empty list. The first
  request uses this preview and the effective intent. No chooser request is
  issued at a reached cap.
* Local validation failures use `checkpoint_validation_error`. Native command
  failures and file I/O errors use `checkpoint_save_error` or `checkpoint_load_error`.
  Transport errors and timeouts keep their existing classifications.
  See [storage and usage](ENVIRONMENT_SPEC.md#endless-stage-checkpoints).

### Step arguments and accounting

- Copy the nonempty string `episode_id` and integer `revision` (0 through 2⁵³−1) from the most recent snapshot or legal query. A mismatch returns `STALE_STATE` with the current pair in `details`.
- Use an integer `n_ticks` from 1 through 1000 inclusive. All integer fields reject booleans, floating-point encodings including `1.0`, strings and null.
- Outside the chooser use `{"type":"wait"}`, `{"type":"plant","slot":0,"row":2,"col":0}` or `{"type":"collect_sun","id":"<sun ID>"}`. Plant indices are zero-based signed 32-bit integers. The sun ID must be a nonempty string copied from a current action or collectible. It is independent of the envelope request ID. Unknown action types, missing fields, extra fields and malformed values return `INVALID_ARGUMENT`.
- Both query and step require a current episode. The worker validates and commits once, then executes complete ticks. Each success increases revision once and tick by `executed_ticks`. Observations, queries and recoverable errors consume neither.
- `budget` consumes all requested ticks. Entry into `finishing` or a terminal phase stops after the transition tick, even if it also exhausts the budget. A boundary response has `1 <= executed_ticks <= requested_ticks`. Remaining in Finishing does not itself cause another early return.
- In Finishing, wait advances settlement. Outstanding sun can still be collected explicitly until it expires. Planting is unavailable. The worker acknowledges only the native level award (seed packet in 1-1 and 3-1, shovel in 1-4, trophy after the last stage of fresh Pool Survival), after ordinary sun is gone and the reward has landed. The original fade and settlement complete before `won`.
- On `stop_reason:"terminal"`, `phase` and `terminal.outcome` agree on `won` or `lost` and `terminal.done` is true. Other responses have `done:false` and null outcome. The final snapshot stays readable with the same episode, tick and revision. Step returns `WRONG_STATE`. Reset can switch among 1-1, 1-4, 3-1 and any supported Pool Survival mode. Each new episode starts with revision zero. A disconnected, timed-out or stopped controller must record interruption separately from game outcomes.

### Pool Survival Normal boundaries with a fixed deck

```jsonl
{"version":1,"id":"survival","command":"reset","args":{"mode":"pool_survival_normal","fixture":"pool_survival_fixed_10"}}
```

No level, loadout, purchase or seed argument. The initial response is `playing` with
`adventure_level:null`, `survival_stage:0`, ten cards and `seed_selection:null`.
Each zero-based stage has ten waves. The native `wave.flags_completed` score discounts
a spawned flag wave until the stage countdown or final fade starts.

- Entry into the nonfinal countdown stops the step with phase and stop reason `stage_transition`.
  No planting. Explicitly collect any sun still offered or wait. During chooser interaction
  only wait is available. The stage index advances and wave count resets inside this phase.
- All subsequent updates, including picking the same ten cards and playing the intro,
  consume requested ticks. The first tick back in `playing` stops with `stage_started`.
  A step wholly inside the transition uses `budget`. Identity and revision continue.
- Only the final trophy starts `finishing`. A win requires native settlement of the fifth flag.
  Native loss ends the episode even mid-stage. No stage emits a separate event in this fixture.

### Pool Survival Hard

```jsonl
{"version":1,"id":"hard","command":"reset","args":{"mode":"pool_survival_hard","fixture":"pool_survival_agent_10"}}
```

Check `hello.hard_fixtures` for Hard. The agent fixtures are
`pool_survival_agent_10` and `pool_survival_full_10`. The suffix counts card slots. The separate field
`wave.target_flags` is 10. Hard adds `observation_version:"pool-hard-v1"` to all
observations. See [Hard state fields](ENVIRONMENT_SPEC.md#pool-survival-hard).
`engineering_fixture:"hard_boundaries"` identifies the isolated accelerated build.
The standard client rejects an engineering executable before reset.

- `survival_stage` runs from 0 to 4. Each stage has `wave.total:20`.
  `wave.spawned` counts generated waves in that stage. `flags_completed` is cumulative.
  In stage s the score starts at 2s, stays there through wave 10, then reads
  2s + 1 for waves 11 through 20 until the native repick countdown or final fade.
- Initial selection occurs with zero flags. Only scores 2, 4, 6, 8 lead to a new
  chooser, via `stage_transition`. Intro, countdown and entry consume explicit
  steps on the same episode. Revision and budgets continue across every boundary.
- The last award starts `finishing`. Only the completed final settlement with ten
  flags ends in `won`. A native loss is `lost`. An unsupported entity fails with
  fatal `ENGINE_ERROR` and native type, phase, mode and tick in the message.

### Pool Survival Endless

```jsonl
{"version":1,"id":"endless","command":"reset","args":{"mode":"pool_survival_endless","fixture":"pool_survival_agent_10"}}
```

`hello.endless_fixtures` lists `pool_survival_agent_10` and `pool_survival_full_10`. The isolated test build
reports `engineering_fixture:"endless_boundaries"` and the standard client refuses it.
See [Endless state fields](ENVIRONMENT_SPEC.md#pool-survival-endless).

- `observation_version` is `pool-endless-v1`. The native `wave.target_flags` is null.
  Each stage has 20 waves and two flags. The score comes from
  `Board::GetSurvivalFlagsCompleted`. Spawning wave 10 or 20 alone does not award its flag.
  The same stage-transition, chooser and starting steps repeat without a final stage.
  Endless has no `finishing` or `won` phase.
- For an evaluation cap of 20, the stop is a confirmed `seed_selection` at
  `survival_stage:10`, `wave:{"spawned":0,"total":20,"flags_completed":20,"target_flags":null}`,
  `terminal:{"done":false,"outcome":null}`. Python records `interrupted` with reason
  `flag_limit`. This adds no worker command, flag target or extra model request.
- A successful Endless plant step emits one `planted` event giving the pre-update
  `tick`, `seed`, `plant_id`, `row`, `col`, `cost_sun` and `sun_delta`.
  The direct debit must equal the quoted pre-step price. Later collections, deaths
  and price changes during the step are separate. Native support pads emit no plant action.
- In Endless, `shoveled.layer` names the type layer. The additional `occupied_layer`
  is the actual layer at the time of the hit, possibly null. The exact native hit
  and the generation-qualified ID determine legality, including during a lift.

### Agent-directed selection

`hello.survival_fixtures` advertises the fixed deck and both Normal agent fixtures. This section describes the default `pool_survival_agent_10` chooser. The example assumes the first reset created `ep1`. Use the actual ID and
revision in each response.

```jsonl
{"version":1,"id":"reset","command":"reset","args":{"mode":"pool_survival_normal","fixture":"pool_survival_agent_10"}}
{"version":1,"id":"query","command":"get_legal_actions","args":{}}
{"version":1,"id":"choose","command":"step","args":{"episode_id":"ep1","revision":0,"n_ticks":100,"action":{"type":"select_seeds","seeds":[{"seed":"sunflower","imitates":null},{"seed":"peashooter","imitates":null},{"seed":"lily_pad","imitates":null},{"seed":"repeater","imitates":null},{"seed":"wall_nut","imitates":null},{"seed":"cherry_bomb","imitates":null},{"seed":"torchwood","imitates":null},{"seed":"snow_pea","imitates":null},{"seed":"pumpkin","imitates":null},{"seed":"melon_pult","imitates":null}],"accept_warnings":true}}}
```

- Reset returns `phase:"seed_selection"` and `loadout_control:"agent"`. A later step reaching
  that phase returns `stop_reason:"seed_selection"`. The query returns `actions:[]` and
  `selection` equal to the observation's `seed_selection`. The descriptor contains `count:10`,
  `distinct:true`, `ordered:true`, `imitater:false`, `previous` (ordered IDs or initially empty),
  `enemy_preview` and 16 `candidates`. The preview is null on Normal or when unavailable.
  On Hard and Endless it can contain a sorted array of distinct native street type strings,
  for example `["buckethead","conehead","ducky_tube","normal"]`. There is no permutation table.
- Each candidate has string `seed`, boolean `available`, and integer `cost_sun`, `recharge_ticks`
  (full after use), `carried_ticks` (by plant identity), and `on_install_ticks` (includes initial
  cooldown or carry). The strict refresh comparison is included. The first playing tick can
  reduce this value. See the [frozen list](../reports/TASK_016_AUTONOMOUS_LOADOUT.md).
- Only `select_seeds` is accepted there. Ten distinct supported available IDs are required.
  Each entry has a string `seed` and null `imitates`. No prerequisite must be in the same deck.
  The current agents set `accept_warnings:true`. A native warning accepted on the caller's behalf
  emits an event such as `{"type":"warning_accepted","key":"[SEED_CHOOSER_POOL_WARNING]"}`
  in the step that submits the start button. Shovel events are described below. Other steps have empty events. With false, an
  applicable initial warning or Hard/Endless flyer warning is refused before any selection.
- Invalid loadouts return `ILLEGAL_ACTION` with `details.reason` equal to `selection_count`,
  `duplicate_seed`, `unsupported_seed`, `seed_unavailable`, `sun_warning`, `pool_warning` or `flyer_warning`.
  Wrong phase returns `WRONG_STATE`. Malformed fields return `INVALID_ARGUMENT`. No partial
  selection is retained. Unconfirmed actions must never be retried.
- After acceptance, all chooser animation and entry time uses explicit step ticks. A short
  budget returns `starting` with `stop_reason:"budget"` and permits only wait. Entry to Playing
  returns `stage_started` even at stage 0. Intermediate flags still enter `stage_transition`
  before the next chooser. Neither stage handoff nor repicking creates an episode.

### Full plant actions

`hello.plant_catalogs` maps `pool_survival_agent_10` to `legacy16-v1` and
`pool_survival_full_10` to `full49-v1`. The latter sets `observation.plant_catalog`
on every snapshot. All ordinary actions and the full step envelope are retained.

```jsonl
{"version":1,"id":"full","command":"reset","args":{"mode":"pool_survival_endless","fixture":"pool_survival_full_10"}}
```

At selection `imitater:true` enables one card of that identity. Its `targets` hold
the alternatives with their own `seed,available,cost_sun,recharge_ticks,carried_ticks,on_install_ticks`
instead of an undefined target-independent price. Other candidates keep the old shape.
For example an original and its copy occupy two of the ten ordered entries.

```json
[{"seed":"sunflower","imitates":null},{"seed":"imitater","imitates":"sunflower"}]
```

All non-copy cards require null `imitates`. Missing, unsupported or unavailable targets
are rejected. More than one Imitater fails uniqueness even with different targets.
The LLM selects ten strings. Its enum and `previous` use `imitater:<seed>` for a
specific copy. The adapter translates this to the two fields for `select_seeds`.
Native card pickup, `CanPlantAt` with the effective type, and actual placement use
the original bank entry. In all three full fixtures each `planted` receipt includes
the original packet ID, `imitates`, initial plant ID, coordinates and direct debit.
Subsequent transformation can change the live entity ID within the same step.
See [full observation fields](ENVIRONMENT_SPEC.md#full-plant-catalog).

A cannon built on two adjacent Kernel-pults occupies the left cell and its right
neighbour. Its ID remains usable after a repick even without the packet. The
following illustrative action uses the ID of the firing plant and the target cell.

```json
{"type":"fire_cob","target_id":"ep1-plant-66191369","row":0,"col":0}
```

- Choose a listed ready, reachable cannon in Playing. Each offers 54 integer
  centres in rows 0–5 and columns 0–8. Each compact group `[start,plant_id]`
  expands to choice `start + 9*row + col`. Coordinates refer to the native
  aim click, with the engine applying its own projectile offset and blast.
- The wire step accepts 31–1000 ticks for this action, with the minimum in `hello.fire_cob_min_ticks`. LLM choices retain
  100–1000 ticks. The native click selects the left half. Within 100 logical
  pixels the second click waits for the 30-tick guard. Otherwise firing begins
  immediately. All updates count, including aim, animation and reload.
  A remaining Runner budget below 31 precludes this step and yields `tick_limit`.
- Invalid shape or coordinates give `INVALID_ARGUMENT`. Wrong fixture or phase
  gives `WRONG_STATE`. Stale revisions retain `STALE_STATE`. Unavailable IDs and
  too-short valid step budgets give `ILLEGAL_ACTION` with `cannon_unavailable`
  or `aim_budget` before any click. The receipt `cob_fired` records the native
  firing command, not damage or a confirmed projectile landing. `cob_cancelled`
  records loss of the target or the playing boundary during aim. Each receipt
  includes `target_id,row,col,tick`. No targeting cursor survives the step.

<a id="shovel-in-pool-survival-normal"></a>

### Stage planning in the Python controller

This is an opt-in extension of the Codex model I/O and trajectory. The JSONL v1 game
request, response, action set and timing are unchanged. `episode_start.config.stage_planning`
records `prompt_version=pool-stage-memory-v1`, `schema_version=stage-plan-v1`,
`field_limit=300` and `total_limit=1200`. Its absence selects the original behavior.
The legacy `planning` boolean controls the 96-character plan only and remains false here.

| Field | Meaning |
| --- | --- |
| `input.stage_prompt_version`, `input.stage_schema_version` | Versions applied alongside the original full49 encoding. |
| `seen_preview` in the prompt | Null if there is no source in this stage. Otherwise the public chooser record with `episode_id,stage,source,tick,revision,enemy_preview`. The last field preserves null (unknown), [] (empty) or the observed types. |
| `prior_plan` in the prompt | Null or `{stage,intent}` from the last committed replacement. The stage identifies the source, even across a handoff. |
| Selection response | Exactly `seeds,n_ticks,stage_plan`. The ordered ten-card choice and complete plan must both validate. |
| All other responses | Exactly `choice,n_ticks,stage_plan`. Null keeps the previous plan, the string `"clear"` discards it and a complete object replaces it. |

A complete plan has exactly four nonblank printable single-line strings
`target_lineup,stage_goal,build_order,rethink_if`, each 1–300 Unicode code points
(≤1,200 total). No lists, patches or truncation. Refer to plants by stable name or
position. Temporary action and slot numbers do not identify goals. Targets need not
belong to the current deck. Actual choices still use the complete current legal set.

Each `model_call` records `seen_preview,plan_before,plan_stage,plan_proposed`. A valid
proposal is pending until the matching step has passed the environment checks.
Only a confirmed `transition.plan_resolution` can update memory. It links `call`
and source `stage` to the resulting `revision,tick`, with `operation` (keep, clear,
replace), `committed` and `cancelled`. A keep or a `cob_cancelled` event preserves the
previous plan. Errors and missing acknowledgements never commit or replay a request.
A commit records intent. Only the observed board and events establish actual effects.

`read_trajectory.py` verifies provenance and the confirmation chain. The survival
summary also reconstructs requests and checks the prompt and action order. The
portable review links plan changes to confirmed frames and shows each preview's first
request when available. A final chooser can have a public preview without a model call.

### Formation review

The optional [chooser extension](ENVIRONMENT_SPEC.md#optional-formation-review) requires
stage planning. `episode_start.config.formation_review` records the input version
`pool-formation-v1`, `guide_version` (initially `formation-review-v1`),
`mechanics_version=pool-space-v1`, `feedback_version=chooser-delta-v1`, the exact
`guide` and `mechanics` texts, and their UTF-8 SHA-256 digests. Without a trajectory
the CLI prints the profile to stderr. Only selection calls add
`input.formation_input_version`, append both texts to instructions and include
`previous_stage` in the JSON prompt. This leaves the game protocol, four-field
plan, checkpoint compatibility and ordinary action prompts unchanged.

The segment begins at the preceding chooser in this branch and ends upon arrival
at the current chooser. Its first confirmed action must be selection. Include
entry and handoff ticks, even when the board changes stage during transition.
A new episode, restore or gap yields null until one complete segment is available.
No source branch feedback is assumed. No unconfirmed action contributes.

| chooser-delta-v1 field | Definition |
| --- | --- |
| `stage`, `ticks` | Previous zero-based stage and elapsed confirmed ticks between chooser observations. |
| `working` | Plant type to [start count, end count] for types working at either boundary. Count a reloading cannon once. |
| `changed_sites` | Sorted [row, col, occupied layer, old type or null, new type or null] at working plant origins. Equal types indicate a different entity ID. A null entry means no working origin on that layer, even if a plant is disabled or the tile is the right half of a cannon. |
| `spent`, `collected` | Sum of confirmed planted `cost_sun` and face values of explicitly collected sun. Collection can precede credit. |
| `sun_start`, `sun_end`, `available_mowers` | Boundary balance and pending sun, plus [start rows, end rows] of available mowers. |

Boundary differences omit intervening changes and assign no cause. Current board
occupancy, quotes and legal actions remain authoritative. `read_trajectory.py`
checks the archived profile and recomputes feedback from prior confirmations.
`summarize_survival.py` rebuilds complete requests with that profile.

### Action experience

With `--experience FILE`, `episode_start.config.action_experience` records the selected
`version`, `text`, `source_review`, `method_version`, `model`, `reasoning_effort` and
the SHA-256 digests of the source review text, distillation input and resulting text
(`source_sha256`, `input_sha256`, `text_sha256`). Without a trajectory the CLI writes the
selection once to stderr. The model and effort here identify the distillation call.

Every Codex decision records `input.experience_prompt_version=action-experience-v1`.
Only the exact `text` goes into the prompt's `action_experience` field. It is optional
historical advice, separate from current state, legal actions, public preview and any
confirmed plan. The response schema and game protocol stay unchanged. When disabled,
all experience fields are absent. Readers check each call against the logged text and
rebuild from that snapshot without reopening a file. Experience never participates in
checkpoint compatibility.

### Shovel in Pool Survival

All Pool Survival fixtures support the tool. The Survival observation includes boolean
`shovel_available` for the native tool gate, even when the lawn has no targets.
Only `playing` can offer targets. Adventure, `seed_selection`, `starting`, `stage_transition`,
`finishing` and terminal states exclude the tool. On a live board, the original scene,
shovel visibility, cursor, board buttons, award, pause, time stop and dialog conditions
must also allow interaction. An intermediate flag can leave the old application win
result set. Use the current phase, native tool gate and legal list.

For example, at revision 3 of the Task 017 empty-lawn engineering episode, the last
legal choice was `{"type":"shovel","target_id":"ep1-plant-65601536"}`. Submit it as follows.

```jsonl
{"version":1,"id":"dig","command":"step","args":{"episode_id":"ep1","revision":3,"action":{"type":"shovel","target_id":"ep1-plant-65601536"},"n_ticks":1}}
```

Use the existing generation-qualified plant ID verbatim. Malformed, empty or extra fields
give `INVALID_ARGUMENT`. A stale envelope gives `STALE_STATE`, an unsupported mode or
phase gives `WRONG_STATE`, and a missing, dead, foreign or covered target in a current
playing request gives `ILLEGAL_ACTION` with reason `shovel_unavailable`. No fallback hit.

Success includes exactly one object in `result.events`. The example returned revision 4,
tick 1190, one executed tick and the following event.

```json
{"type":"shoveled","target_id":"ep1-plant-65601536","seed":"sunflower","row":1,"col":1,"layer":"main","survival_stage":0,"tick":1189,"sun_delta":0,"ladder_removed":false,"restored_lily_pad_id":null}
```

Stage and tick refer to the instant of the native action before simulation. Layer is
`main`, `armor` or `base` in the current pool. `ladder_removed` is boolean.
`restored_lily_pad_id` identifies a newly created base when removing Cattail under Pumpkin,
otherwise null. `sun_delta` measures the direct transaction only and is always zero.
The post-step observation can include other changes during simulation. Count only
confirmed events. A later placement requires a separate step with fresh legal actions.

The wire range stays 1–1000 ticks. In the model adapter the ordinary range remains
100–1000. Only listed shovel choices allow 1–1000. Always supply an integer duration.
A one-tick shovel returns control after one update, with no reserved planting slot.
See [native hit and timing details](ENVIRONMENT_SPEC.md#targeted-shovel).

## Errors and recovery

| Code | Meaning |
|---|---|
| `BAD_JSON`, `INVALID_REQUEST` | JSON parse or envelope failure. Recover on the next framed request when the connection remains valid. |
| `FRAME_TOO_LARGE` | Framing limit exceeded. Close the connection after an error frame if writing is possible. |
| `UNSUPPORTED_VERSION` | Request version unsupported. Details include `supported_versions`. |
| `UNSUPPORTED_COMMAND` | Unknown command or reserved capability. |
| `INVALID_ARGUMENT` | Type, range, field, mode, fixture, or unavailable feature error. |
| `WRONG_STATE` | Wrong lifecycle phase, handshake missing, observation unavailable or episode terminated. |
| `STALE_STATE` | Episode or revision mismatch. Refresh using `observe` or `get_legal_actions`. |
| `ILLEGAL_ACTION` | `details.reason` is `sun_unavailable` for unknown, expired, foreign, in-flight or previously collected sun IDs. `shovel_unavailable` covers unavailable or unreachable plant IDs. Plant reasons include `invalid_slot`, `invalid_target`, `empty_slot`, `cooldown`, `inactive`, `insufficient_sun`, `pickup_unavailable`, `terrain`, `occupied` and `finishing`. Multiple violations have no guaranteed priority. |
| `STARTUP_FAILED`, `ENGINE_ERROR` | Fatal initialization or engine failure. Retire the subprocess. |

A recoverable error has `fatal:false` and no state change. For a failed step report zero ticks implicitly through the unchanged snapshot. After a timeout, EOF, malformed server output, or a fatal response, do not replay a possibly committed request. Discard the worker, record the episode as truncated, and start a new process if needed. Normal `close` and stdin EOF use engine shutdown. Python observes exit status and terminates a stuck child after its shutdown deadline. A window close may end the connection without a response to an in-flight command.

## Examples

The blocks below show request and response lines. A client sends only request lines. Where a response is omitted or shown separately, read it before sending another request. Examples can refer to a session snapshot already established by reset.

### Handshake and reset request

```jsonl
{"version":1,"id":"h1","command":"hello","args":{}}
{"version":1,"id":"h1","ok":true,"result":{"engine_version":"0.3.1","engine_build":"0.3.1-27-g909702a00b9c","state":"ready","capabilities":["reset","observe","get_legal_actions","step"],"step_actions":["plant","wait","collect_sun","select_seeds","shovel","fire_cob"],"survival_fixtures":["pool_survival_fixed_10","pool_survival_agent_10","pool_survival_full_10"],"hard_fixtures":["pool_survival_agent_10","pool_survival_full_10"],"endless_fixtures":["pool_survival_agent_10","pool_survival_full_10"],"fire_cob_min_ticks":31,"plant_catalogs":{"pool_survival_agent_10":"legacy16-v1","pool_survival_full_10":"full49-v1"},"modes":["adventure","pool_survival_normal","pool_survival_hard","pool_survival_endless"],"adventure_levels":[1,4,21],"max_step_ticks":1000}}
```

The following reset is implemented. It enters first-time Adventure 1-1, keeps the tutorial enabled, and reads 150 initial sun and the 100-sun Peashooter from the engine. The response contains `seed:null` and a complete `observation` with a fresh episode ID, `revision:0`, `phase:"playing"` and `tutorial:"level_1_pick_up_peashooter"`. The actual intro updates are counted in `tick` (856 in the verified build; do not hardcode that count in clients). The response is sent only after a full application tick reaches that boundary with no blocking dialogs, within 3,000 ticks. A post-mutation failure or boundary timeout returns fatal `ENGINE_ERROR` and exits 1.

```jsonl
{"version":1,"id":"r1","command":"reset","args":{"mode":"adventure","fixture":"adventure_smoke","level":1}}
```

Alternatively, request first-time Adventure 1-4 directly. The same reset contract applies with `adventure_level:4`, `tutorial:"off"`, 50 starting sun and a full grass lawn. The four ordered packets are `peashooter`, `sunflower`, `cherry_bomb` and `wall_nut`. The initial legal list has wait and 45 plant targets for slot 1. Collectible sun entries in 1-4 include a `source` string (`sky` or `plant`). Pass only the existing action type and ID for pickup. The complete type and state mappings are in the [observation schema](ENVIRONMENT_SPEC.md#observations).

```jsonl
{"version":1,"id":"r4","command":"reset","args":{"mode":"adventure","fixture":"adventure_multi_lane","level":4}}
```

The 3-1 fixture handles dialogue and the fixed chooser internally. Do not send a deck, seed or purchase settings. It returns Playing with `seed_selection:null`. Slots 0–5 contain Peashooter, Sunflower, Cherry Bomb, Wall-nut, Lily Pad and Repeater. Submit the complete plant action from the current legal list. In a water cell a pad ID occupies `base` and a second plant can occupy `main`. Both remain independent.

```jsonl
{"version":1,"id":"pool","command":"reset","args":{"mode":"adventure","fixture":"adventure_pool","level":21}}
```

All current levels export `board.geometry`, zombie `body_x_px`, unclipped `body_col` and `water` alongside the original sprite positions. See [coordinates and layer conventions](ENVIRONMENT_SPEC.md#observations). Board actions still use integer row, column and slot or the original sun ID. Loadout submissions use seed names. Compact choice numbers, plan text and per-run deck metadata stay on the Python side.

After reset, observe reads the current snapshot. Episode IDs are unique within a connection.
Retain a worker or run ID when aggregating across processes.

### Adventure 1-1 legal actions, step and shutdown

Immediately after reset the query returns every legal middle-row cell. Request `s2` deliberately reuses the old revision. After reading the error, `s3` waits using the current revision. The client reads the full step responses before continuing.

```jsonl
{"version":1,"id":"q1","command":"get_legal_actions","args":{}}
{"version":1,"id":"q1","ok":true,"result":{"episode_id":"ep1","revision":0,"actions":[{"type":"wait"},{"type":"plant","slot":0,"row":2,"col":0},{"type":"plant","slot":0,"row":2,"col":1},{"type":"plant","slot":0,"row":2,"col":2},{"type":"plant","slot":0,"row":2,"col":3},{"type":"plant","slot":0,"row":2,"col":4},{"type":"plant","slot":0,"row":2,"col":5},{"type":"plant","slot":0,"row":2,"col":6},{"type":"plant","slot":0,"row":2,"col":7},{"type":"plant","slot":0,"row":2,"col":8}],"selection":null}}
{"version":1,"id":"s1","command":"step","args":{"episode_id":"ep1","revision":0,"action":{"type":"plant","slot":0,"row":2,"col":0},"n_ticks":1}}
{"version":1,"id":"s2","command":"step","args":{"episode_id":"ep1","revision":0,"action":{"type":"wait"},"n_ticks":10}}
{"version":1,"id":"s2","ok":false,"error":{"code":"STALE_STATE","message":"Episode or revision changed.","fatal":false,"details":{"episode_id":"ep1","revision":1}}}
{"version":1,"id":"s3","command":"step","args":{"episode_id":"ep1","revision":1,"action":{"type":"wait"},"n_ticks":10}}
{"version":1,"id":"c1","command":"close","args":{}}
{"version":1,"id":"c1","ok":true,"result":{"closing":true}}
```

The omitted success response to `s1` has this result shape, with the full snapshot in place of the illustrative snapshot fragment. The client must read that response before sending `s2`.

```json
{
  "version": 1,
  "id": "s1",
  "ok": true,
  "result": {
    "requested_ticks": 1,
    "executed_ticks": 1,
    "stop_reason": "budget",
    "events": [],
    "observation": {
      "episode_id": "ep1",
      "revision": 1,
      "phase": "playing",
      "tick": 857,
      "tutorial": "level_1_refresh_peashooter",
      "seed_packets": [{"slot": 0, "seed": "peashooter", "imitates": null, "cost_sun": 100, "cooldown_ticks": 750, "active": false}],
      "sun": {"balance": 50, "pending": 0},
      "plants": [{"id": "p1", "type": "peashooter", "imitates": null, "row": 2, "col": 0, "hp": 300, "state": "idle", "asleep": false}]
    }
  }
}
```

With this starting tick, `s3` ends at tick 867, revision 2 and cooldown 740. The only legal action is wait. Once the packet becomes active, trying to plant in another empty grass cell at 50 sun yields the following response.

```jsonl
{"version":1,"id":"low","ok":false,"error":{"code":"ILLEGAL_ACTION","message":"Cannot plant here now.","fatal":false,"details":{"reason":"insufficient_sun"}}}
```

### Collection and terminal reads

In an independent run a legal query at revision 6 offered the following token. Treat the ID as opaque. After the pickup step the observation had 50 balance, 25 pending and no collectible with that ID. A retry at the new revision failed without spending a tick.

```jsonl
{"version":1,"id":"take","command":"step","args":{"episode_id":"ep1","revision":6,"action":{"type":"collect_sun","id":"ep1-sun-65601536-1256"},"n_ticks":1}}
{"version":1,"id":"again","command":"step","args":{"episode_id":"ep1","revision":7,"action":{"type":"collect_sun","id":"ep1-sun-65601536-1256"},"n_ticks":1}}
{"version":1,"id":"again","ok":false,"error":{"code":"ILLEGAL_ACTION","message":"Sun is unavailable.","fatal":false,"details":{"reason":"sun_unavailable"}}}
```

Later in the run a 1000-tick wait from Finishing executed 659 ticks. The complete response included `stop_reason:"terminal"`, tick 6484 and `terminal:{"done":true,"outcome":"won"}`. The controller can read that final snapshot and reset without changing processes.

```jsonl
{"version":1,"id":"finish","command":"step","args":{"episode_id":"ep1","revision":73,"action":{"type":"wait"},"n_ticks":1000}}
{"version":1,"id":"end","command":"observe","args":{}}
{"version":1,"id":"legal","command":"get_legal_actions","args":{}}
{"version":1,"id":"legal","ok":true,"result":{"episode_id":"ep1","revision":74,"actions":[],"selection":null}}
{"version":1,"id":"next","command":"reset","args":{"mode":"adventure","fixture":"adventure_smoke","level":1}}
```
