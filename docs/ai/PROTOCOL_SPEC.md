# PvZ AI JSON Lines protocol v1

The [environment specification](ENVIRONMENT_SPEC.md) defines lifecycle, observations and actions. Tasks 003–006 implement `hello`, `close`, `reset`, `observe`, `get_legal_actions` and `step` for first-time Adventure 1-1 on macOS with vcpkg. The implemented step actions are `plant`, `wait` and `collect_sun`. [Task 009](../reports/TASK_009_MULTI_LANE_ENVIRONMENT.md) adds first-time 1-4. [Task 010](../reports/TASK_010_POOL_ENVIRONMENT.md) adds 3-1 with the same v1 commands and step actions. [Task 015](../reports/TASK_015_POOL_SURVIVAL_NORMAL.md) adds Pool Survival Normal with automatic fixed repicks.

## Transport and envelopes

Python launches the C++ application executable directly with three pipes. Launch with `pvz-portable -ai-env -resdir=<absolute-assets> -savedir=<absolute-session-save>`, passing arguments as an array. The first valid `hello` starts initialization. The save directory must be a new, empty, owner-only (0700) directory under an OS temporary root. Only protocol frames go to stdout, including during startup and cleanup. Logs and diagnostics go to stderr, which Python drains separately. Every frame is one UTF-8 JSON object followed by LF. No BOM, blank lines, non-finite numbers, or duplicate object keys. Cap request frames at 64 KiB before the LF and responses at 4 MiB before the LF. A framing overflow is fatal to the connection. The client must allow startup time for resources and use bounded deadlines for commands.

Each request contains integer `version`, nonempty string `id` (1–64 ASCII letters, digits, underscores, or hyphens), string `command`, and object `args`. Use one outstanding request and a fresh ID for every request on that connection. IDs are for correlation, with no deduplication or retry guarantee. There are no unsolicited frames. Read a full response before sending the next request.

Each response contains `version` (server wire version), `id` (echoed request ID, or null when it cannot be safely extracted), and boolean `ok`. On success it contains object `result`. On failure it contains object `error` with stable string `code`, human-readable string `message`, boolean `fatal`, and object `details`. Validate the response ID and version before using it. Unknown request or action fields in v1 are invalid arguments. Clients can ignore extra response fields within v1. Incompatible schema or semantic changes require a new major version. Optional future features require an advertised capability. A v1 server rejects a request with another version using the v1 error envelope and advertises supported versions in the error details.

## Commands

| Command | Arguments | Successful result |
|---|---|---|
| `hello` | `{}`. First request. Can be repeated after handshake. | `engine_version`, `engine_build`, `state` (lifecycle state string), `capabilities` (string array), `modes` (enabled mode strings), `adventure_levels` (integer array), `step_actions` (supported action strings), `max_step_ticks` (1000). Initial success means engine initialization is complete. |
| `reset` | Adventure uses exactly `mode:"adventure"`, `fixture` and integer `level`. The allowed pairs are `adventure_smoke` with 1, `adventure_multi_lane` with 4 and `adventure_pool` with 21. Survival uses exactly `mode:"pool_survival_normal"` and `fixture:"pool_survival_fixed_10"`. Reject all extra fields and every `seed` value, including null. Other levels, fixtures and modes are unavailable. Future seed control requires its own capability. | `observation` with new episode ID and revision 0, plus nullable `seed` containing the applied seed if seed control was used. Intro ticks already executed are included in the observation. |
| `observe` | `{}` after a successful reset. | Current frozen `observation` or the latched final snapshot, with no tick or revision change. Before reset return `WRONG_STATE`. |
| `get_legal_actions` | `{}` after reset. | `episode_id`, `revision`, `actions` array and `selection:null`. Return wait first, then legal plants sorted by slot, row, col, then collectible sun sorted by ID. Terminal actions are empty. |
| `step` | Exactly `episode_id`, `revision`, `action` and `n_ticks` in Playing, Stage transition or Finishing. | Integer `requested_ticks` and `executed_ticks`, `stop_reason` (`budget`, `stage_transition`, `stage_started`, `finishing` or `terminal`), `events:[]` and the complete post-update `observation`. |
| `close` | `{}`. May follow hello in any connected lifecycle state. | `{"closing":true}` is the final frame before cleanup and exit. Python waits for the exit status. |
| `save_checkpoint`, `load_checkpoint` | Reserved. | v1 returns `UNSUPPORTED_COMMAND`. |

The current handshake reports `capabilities:["reset","observe","get_legal_actions","step"]`, `step_actions:["plant","wait","collect_sun"]` and `modes:["adventure","pool_survival_normal"]`. State is `ready` before reset and follows the episode phase afterward, including `stage_transition`, `finishing`, `won` and `lost`. The additive field `adventure_levels:[1,4,21]` advertises all three levels. Mismatched pairs return `INVALID_ARGUMENT` before mutation. No seed control is advertised.

### Step arguments and accounting

- Copy the nonempty string `episode_id` and integer `revision` (0 through 2⁵³−1) from the most recent snapshot or legal query. A mismatch returns `STALE_STATE` with the current pair in `details`.
- Use an integer `n_ticks` from 1 through 1000 inclusive. All integer fields reject booleans, floating-point encodings including `1.0`, strings and null.
- Use `{"type":"wait"}`, `{"type":"plant","slot":0,"row":2,"col":0}` or `{"type":"collect_sun","id":"<sun ID>"}`. Plant indices are zero-based signed 32-bit integers. The sun ID must be a nonempty string copied from a current action or collectible. It is independent of the envelope request ID. Unknown action types, missing fields, extra fields and malformed values return `INVALID_ARGUMENT`.
- Both query and step require a current episode. The worker validates and commits once, then executes complete ticks. Each success increases revision once and tick by `executed_ticks`. Observations, queries and recoverable errors consume neither.
- `budget` consumes all requested ticks. Entry into `finishing` or a terminal phase stops after the transition tick, even if it also exhausts the budget. A boundary response has `1 <= executed_ticks <= requested_ticks`. Remaining in Finishing does not itself cause another early return.
- In Finishing, wait advances settlement. Outstanding sun can still be collected explicitly until it expires. Planting is unavailable. The worker acknowledges only the native level award (seed packet in 1-1 and 3-1, shovel in 1-4, trophy in the last stage of a fresh Pool Normal run), after ordinary sun is gone and the reward has landed. The original fade and settlement complete before `won`.
- On `stop_reason:"terminal"`, `phase` and `terminal.outcome` agree on `won` or `lost` and `terminal.done` is true. Other responses have `done:false` and null outcome. The final snapshot stays readable with the same episode, tick and revision. Step returns `WRONG_STATE`. Reset can switch among 1-1, 1-4, 3-1 and Pool Survival Normal. Each new episode starts with revision zero. A disconnected, timed-out or stopped controller must record interruption separately from game outcomes.

### Pool Survival Normal boundaries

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

### Reserved extensions

Future modes include `pool_survival_hard` and `pool_survival_endless`. Future queries can include query-only shovel `target_id` and an actionable seed-selection object. A selection describes candidates and slot count without certifying a whole loadout. An actionable chooser could add a `seed_selection` stop reason.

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
| `ILLEGAL_ACTION` | `details.reason` is `sun_unavailable` for unknown, expired, foreign, in-flight or previously collected sun IDs. Plant reasons include `invalid_slot`, `invalid_target`, `empty_slot`, `cooldown`, `inactive`, `insufficient_sun`, `pickup_unavailable`, `terrain`, `occupied` and `finishing`. Multiple violations have no guaranteed priority. |
| `STARTUP_FAILED`, `ENGINE_ERROR` | Fatal initialization or engine failure. Retire the subprocess. |

A recoverable error has `fatal:false` and no state change. For a failed step report zero ticks implicitly through the unchanged snapshot. After a timeout, EOF, malformed server output, or a fatal response, do not replay a possibly committed request. Discard the worker, record the episode as truncated, and start a new process if needed. Normal `close` and stdin EOF use engine shutdown. Python observes exit status and terminates a stuck child after its shutdown deadline. A window close may end the connection without a response to an in-flight command.

## Examples

The blocks below show request and response lines. A client sends only request lines. Where a response is omitted or shown separately, read it before sending another request. Examples can refer to a session snapshot already established by reset.

### Handshake and reset request

```jsonl
{"version":1,"id":"h1","command":"hello","args":{}}
{"version":1,"id":"h1","ok":true,"result":{"engine_version":"0.3.1","engine_build":"0.3.1-19-g6810e41adff0","state":"ready","capabilities":["reset","observe","get_legal_actions","step"],"step_actions":["plant","wait","collect_sun"],"modes":["adventure","pool_survival_normal"],"adventure_levels":[1,4,21],"max_step_ticks":1000}}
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

All current levels export `board.geometry`, zombie `body_x_px`, unclipped `body_col` and `water` alongside the original sprite positions. See [coordinates and layer conventions](ENVIRONMENT_SPEC.md#observations). Wire actions still use integer row, column and slot or the original sun ID. Compact choice numbers, plan text and per-run deck metadata stay on the Python side.

After consuming the reset response, the client can use observe to read the current snapshot. Episode IDs are unique within a process connection; retain a client-side worker/run ID when aggregating datasets across processes. The agent-directed seed chooser example below is **future design** and uses an abbreviated illustrative board and loadout. The fixed Survival fixture never returns this phase. On the wire the engine exports the full board and real slot count.

```jsonl
{"version":1,"id":"o1","command":"observe","args":{}}
{"version":1,"id":"o1","ok":true,"result":{"observation":{"episode_id":"ep2","revision":0,"mode":"pool_survival_normal","phase":"seed_selection","tick":120,"adventure_level":null,"survival_stage":0,"tutorial":"off","board":{"rows":1,"cols":2,"terrain":[["grass","water"]],"occupancy":[[{"base":null,"main":null,"armor":null,"overlay":null},{"base":null,"main":null,"armor":null,"overlay":null}]],"features":[]},"sun":{"balance":50,"pending":0},"plants":[],"zombies":[],"seed_packets":[],"collectible_sun":[],"mowers":[],"wave":{"spawned":0,"total":10,"flags_completed":0},"terminal":{"done":false,"outcome":null},"seed_selection":{"slots":2,"choices":[{"seed":"sunflower","imitates":null},{"seed":"lily_pad","imitates":null}],"previous":[]}}}}
```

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

### Future chooser example

The following planned submission matches the illustrative two-slot chooser above. The current worker rejects this action with `INVALID_ARGUMENT` during play.

```jsonl
{"version":1,"id":"future","command":"step","args":{"episode_id":"ep2","revision":0,"n_ticks":100,"action":{"type":"select_seeds","seeds":[{"seed":"sunflower","imitates":null},{"seed":"lily_pad","imitates":null}],"accept_warnings":false}}}
```
