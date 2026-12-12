# Task 004 — Adventure 1-1 reset and observe

Branch: `ai-dev`. Engine baseline: PvZ-Portable v0.3.1 / `c2dfd82`. Starting revision: `888b292` (reviewed Task 003 delayed-resource fix). Platform: macOS ARM64; existing Release CMake/Ninja build and vcpkg Manifest Mode. The workspace was clean before Task 004.

## Implemented scope

**Confirmed:** the real SDL subprocess now supports `hello`, `reset`, `observe` and `close`. Reset accepts exactly:

```jsonl
{"version":1,"id":"r1","command":"reset","args":{"mode":"adventure","fixture":"adventure_smoke","level":1}}
```

Other modes, levels, fixtures, missing or extra fields, noninteger levels, and any `seed` value (including null) return recoverable `INVALID_ARGUMENT` before mutation. `observe` before a successful reset returns `WRONG_STATE`. `hello` reports `ready` before reset and `playing` afterward, with `modes:["adventure"]` and `capabilities:["reset","observe"]`. This advertises only the specified fixture, not arbitrary Adventure levels. `get_legal_actions`, `step`, planting, sun collection, seed selection, seed control, survival, checkpoint and headless commands are not implemented. Unknown commands return `UNSUPPORTED_COMMAND`.

The transport, error envelopes, one-request/one-response rule and private stdout descriptor are reused from Task 003. No dependencies, build configuration, resources or human saves were changed.

## Initialization boundary and native call chain

**Confirmed by source and real-process tests:** [`Session::Request`](../../src/Lawn/AIProcess.cpp) validates the entire request before calling [`LawnApp::ResetAIAdventure`](../../src/LawnApp.cpp). Reset destroys the selector and previous Board, processes deferred deletion, and calls [`PlayerInfo::Reset`](../../src/Lawn/System/PlayerInfo.cpp) on the existing AI Session identity. This resets Adventure progress, purchases, achievements and other profile gameplay data. The temporary profile is created by Task 003's `InitializeAIProcess`/`Init`; no human profile or fixture file is loaded.

```text
Session::Request(reset) — validate first
  LawnApp::ResetAIAdventure
    KillGameSelector → KillBoard → ProcessSafeDeleteList
    AI PlayerInfo::Reset
    PreNewGame(GAMEMODE_ADVENTURE, false)
      remove only AI-session resumable files; do not call TryLoadGame
      NewGame → MakeNewBoard → Board::InitLevel
      ShowSeedChooserScreen → CutScene::StartLevelIntro
    repeat at most 3000 times:
      PumpAIWindow
      LawnApp::UpdateFrames (one complete application tick)
      ProcessSafeDeleteList
      check native phase, tutorial, pause and dialogs
  ObserveAdventure → success with observation and seed:null
```

The direct Adventure entry bypasses the separate first-launch menu movie. It does not skip the level intro, assign `SCENE_PLAYING`, disable the tutorial, or wait for a human to complete it. [`CutScene::Update`](../../src/Lawn/CutScene.cpp) advances the normal intro and calls the native Playing transition. [`Board::UpdateGame`](../../src/Lawn/Board.cpp) initializes `TUTORIAL_LEVEL_1_PICK_UP_PEASHOOTER` when the main gameplay counter first reaches 1. Reset returns only after the complete application tick has finished, with `SCENE_PLAYING`, that tutorial state, an unpaused Board and an empty dialog list.

`LawnApp::UpdateFrames` retains Board/effect deletion queues, `SexyApp::UpdateFrames`, Widget/Board/cutscene/system updates, music updates and `CheckForGameEnd`. AI mode bypasses slow/fast debug multipliers. The framework allows these commanded Widget ticks while minimized; no Board-only update shortcut is used. Both resets in each successful smoke run executed **856 application ticks**. This is a measured result, not a constant written into the implementation or a cross-build guarantee.

Each successful reset increments a process-local episode counter, returns `revision:0`, and returns `seed:null`. Tick starts with the new Board's application updates and includes the intro. RNG is neither reset nor exported; equality of complete episodes across processes is not promised.

**Confirmed failure behavior:** a resource-loading error with a Board present throws through `LawnApp::ShowResourceError` to the reset dispatcher. The dispatcher marks the engine failed, emits fatal `ENGINE_ERROR`, and the protocol loop exits 1. `ShutdownHook` does not autosave a failed partial Board. A 3,000-tick boundary timeout uses the same fatal path. Ordinary close/EOF after a valid reset still use normal cleanup and can save only inside the disposable AI session.

## Observation implementation and freeze

[`ObserveAdventure`](../../src/Lawn/AIProcess.cpp) builds every snapshot on the game main thread from the current Board. It does not cache a prior response to conceal changes, advance updates, change revision, or access future spawn lists or RNG state.

| Observation | Source and mapping |
|---|---|
| Identity, phase, tutorial, tick | Session episode counter and completed reset ticks; verify `mGameMode`, `mGameScene`, `mLevel`, `mTutorialState`, pause/dialog and board-result invariants before reporting the supported boundary. Add the public string `tutorial:"level_1_pick_up_peashooter"`. |
| Grid and terrain | `Board::StageHas6Rows`, `MAX_GRID_SIZE_X`, `mPlantRow`, `mGridSquareType`, `StageHasRoof`. Export five displayed rows by nine columns. First-time 1-1 has grass only on row 2; rows 0, 1, 3, 4 are blocked. Terrain is not a replacement for future planting legality checks. |
| Layered occupancy, plants, zombies, features | Read live DataArrays and verify no nondead plants, on-board zombies or grid items exist at this untouched boundary. Then export empty arrays and null `base/main/armor/overlay` cells. Filter setup zombies with `Zombie::IsOnBoard`. Unexpected nonempty sets fail fatally rather than fabricating or hiding records. Nonempty plant/zombie/feature serialization, health-component mappings and visibility rules remain future work before `step` is enabled. |
| Sun | `Board::mSunMoney` and `CountSunBeingCollected`. Tested values are 150 and 0; neither is assigned by the adapter. |
| Seed packets | Real slot order, `mPacketType`, `mImitaterType`, `mActive`, `mRefreshing`, `mRefreshTime`, `mRefreshCounter`; cost through `Board::GetCurrentPlantCost`. Native Peashooter maps to `peashooter`, empty packets to null. Cooling ticks use `max(0, time-counter+1)` only while refreshing. Tested one active Peashooter costing 100 with cooldown 0. Other seed type mappings are not enabled. |
| Collectible sun | Iterate nondead sun coins not being collected; read native positions and `Coin::GetSunValue`. In-flight amounts appear in pending sun. Initial array is empty. |
| Mowers | Visible, nondead `mLawnMowers`; native row/position/type/state. Lawn maps to `lawn`; states map to `rolling_in`, `available`, `running`, `spent`. Tested one available mower on row 2. Tracking a removed mower is not implemented. |
| Waves and terminal fields | `mCurrentWave`, `mNumWaves`, Adventure `flags_completed:null`; verify nonterminal native Board/application invariants. Return `done:false`, `outcome:null`, `survival_stage:null`, `seed_selection:null`. General terminal latching is not implemented. |

Coordinates remain zero-based grid anchors and unscaled logical board pixels. Current entity IDs combine episode, entity kind and native DataArray ID (including generation); entity arrays sort lexicographically by ID, packets by slot, cells by row/column. Episode IDs are connection-scoped: dataset collectors must attach their own worker/run ID. All fields required by the current specification are emitted, even where the only supported value is an empty array or null.

Idle processing uses `PumpAIWindow` with a bounded event batch and repainting, never the real-time update scheduler. [`SexyAppBase::RehupFocus`](../../src/SexyAppFramework/SexyAppBase.cpp) bypasses pause/focus callbacks in AI mode. [`default/Input.cpp`](../../src/SexyAppFramework/platform/default/Input.cpp) also suppresses mouse-enter/leave callbacks, closing a window-event route into human gameplay input. Quit and window lifecycle events remain serviced.

The first runtime attempts exposed a macOS display-refresh stall after hello. A process sample identified `PumpAIWindow → DrawDirtyStuff → Cocoa_GL_SwapWindow` waiting on SDL's display-link condition. [`default/Window.cpp`](../../src/SexyAppFramework/platform/default/Window.cpp) now requests swap interval 0 for AI mode, retaining interval 1 for ordinary gameplay. The final smoke tests use the standard 5-second response deadline successfully. SDL, rendering and full updates remain present; this is not headless mode. The earlier timed-out children were reaped by the Python harness.

## Files and reproducible commands

| Files | Changes |
|---|---|
| `src/Lawn/AIProcess.cpp` | Restricted reset validation/dispatch, real lifecycle/capabilities, episode/tick bookkeeping, initial observation serializer and fatal engine handling. |
| `src/LawnApp.cpp`, `src/LawnApp.h` | Native reset routine, bounded event pumping, exact single-update AI iterations, resource exception propagation and failed-Board save suppression. |
| `src/SexyAppFramework/SexyAppBase.cpp` | AI-only focus and minimized-update behavior. |
| `src/SexyAppFramework/platform/default/Input.cpp`, `Window.cpp` | AI mouse-window input suppression and independent display refresh. |
| `scripts/ai/smoke_handshake.py` | Reuse process lifecycle; accept request args; update expected capabilities and unsupported-command list. |
| `scripts/ai/smoke_reset_observe.py` | Real reset/observe, idle equality, invalid arguments, repeated reset, close, delayed-resource failure and EOF checks using the existing harness and Python standard library. |
| `docs/ai/ENVIRONMENT_SPEC.md`, `PROTOCOL_SPEC.md`, `docs/reports/TASK_002_INTERFACE_DESIGN.md` | Separate implemented restricted boundary from future action/survival contracts and incomplete milestone items. |
| `docs/reports/TASK_003_PROCESS_HANDSHAKE.md` | Record the user's completed normal-mode 1-1 playthrough accurately and retain pending manual coverage. |

From the repository root, with the existing `build-mac/` configuration and access to a macOS graphical session:

```sh
cmake --build build-mac --parallel 8
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
```

The scripts create a private empty temporary save directory, launch the real executable with `-ai-env -resdir=<absolute-assets> -savedir=<absolute-session>`, drain stderr, enforce deadlines, check every protocol frame, wait for exit and remove the session. No mock engine is used. The extended reset checks copy resources to a private temporary tree and rename the archive entry `images/background1_gameover_mask.png` there; original resources are untouched. The damaged copy still completes hello, then fails on delayed loading during Board initialization. No resource payloads or temporary sessions are committed.

## Verification results

| Check | Result |
|---|---|
| macOS ARM64 Release build with existing vcpkg/Ninja configuration | **Passed.** Existing dependencies reused; no new ports or build settings. Build regeneration required access to the existing external vcpkg lock. |
| `hello → reset → observe → wait 1.5s → observe → reset → close` | **Passed repeatedly against the real process.** No manual name entry, menu click or tutorial completion. Each reset reached the native tutorial boundary at tick 856 with revision 0 and seed null. |
| Initial state and second reset | **Passed.** New episode ID, native 150 sun, one active Peashooter at cost 100, 5×9 grid with only row 2 grass, empty occupancy/entities, one available mower, valid nonterminal wave state. |
| Freeze and read-only observe | **Passed.** Complete JSON observation equality immediately after reset and after 1.5 seconds, including IDs, positions, tick and revision. Second episode also matches its immediate observe. |
| Wrong state and invalid arguments | **Passed.** Observe before hello/reset; unsupported level/fixture/mode; missing fields; boolean/float/string level; null mode; seed null/0; extra args/envelope fields. Existing observations remain identical after errors. |
| Capability/lifecycle and deferred commands | **Passed.** Hello changes from Ready to Playing; reset/observe are the only gameplay capabilities; unsupported commands remain rejected. |
| Fatal failure after Board creation | **Passed.** A private resource copy missing the delayed game-over mask completed hello, then reset returned fatal `ENGINE_ERROR` and exited 1 with no extra stdout or partial-Board autosave. |
| 3,000-tick boundary timeout | **Confirmed in source.** The bounded loop and fatal exit path are present. A deliberately stalled intro was not injected in runtime testing; do not treat this specific branch as dynamically covered. |
| Normal close and EOF after reset | **Passed.** Final close response and exit 0, including close while stdin stays open; EOF also exits 0. No extra stdout; session cleanup succeeds. |
| Existing handshake/error regression | **Passed.** Malformed JSON, duplicate keys, unsupported version/command, pre-hello close, oversized frame, invalid resource/save/overlap/symlink paths, corrupt archive and EOF. |
| Resource and human-profile integrity | **Passed.** Before/after file lists and SHA-256 contents unchanged for 7 resource files and 254 existing player-data files. Only disposable AI sessions/resource copies were written. |
| Prior normal-mode Adventure 1-1 | **User-reported pass for Task 003 plus `888b292`.** User finished the level and reported no abnormalities. Recorded separately in Task 003; not presented as a new Task 004 desktop test. |
| Task 004 normal desktop playthrough, targeted minimization/restoration, mouse input, window-close interaction | **Not executed; pending manual verification.** Source branches preserve ordinary behavior, but this is not a runtime regression pass. |

## Remaining limits and next work

- **Confirmed:** only the frozen initial Adventure 1-1 boundary is supported. No actions, legal queries, simulation `step`, terminal trajectories, survival mode control, seed control, RL integration, checkpoint or headless mode are advertised.
- **Inferred:** isolating update/focus/vsync changes behind `mAIProcess` preserves the desktop path. This needs fresh manual regression for Task 004, especially minimize/restore and pause/continue. AI-only rendering can still depend on platform graphics behavior; retain controller timeouts and test other platforms before enabling them.
- **Unknown:** cross-process randomness/determinism, later entity visibility/state/health mappings, removed-mower representation, minimized equivalence, complete end-of-level flows and survival transitions. No claim of deterministic replay follows from identical idle snapshots.
- **Next:** implement read-only legal actions, then a rule-preserving Peashooter plant and explicit full-tick step, including nonempty plant/zombie/feature snapshots. Test native debit to 50 sun, cooldown/tutorial progression, stale revisions and illegal-action atomicity. Only afterward expand to Pool Survival Normal and later modes. Task 002 milestone 2's legal-action discovery and old-episode action checks, milestone 3's plant/step, and milestone 5's survival remain incomplete.

Git delivery is limited to the source, smoke scripts and documentation listed above. Resources, player data, temporary trees, dependency directories and build products are excluded.
