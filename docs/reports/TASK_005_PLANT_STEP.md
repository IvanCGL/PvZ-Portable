# Task 005 — First planting and controlled waits

The work started on a clean `ai-dev` at `f43c922296525d486643f53bfa51749bdb358cdd` (Task 004), on PvZ-Portable v0.3.1, engine baseline `c2dfd82`. The existing macOS ARM64 Release build uses CMake, Ninja and vcpkg. There are no new dependencies or build settings.

## Implemented scope

**Confirmed on the real SDL process.** Python can start an isolated worker, enter the native Adventure tutorial, discover legal targets, plant a Peashooter, advance exact tick budgets, read the resulting state, reset again and shut down. The sole fixture remains `{"mode":"adventure","fixture":"adventure_smoke","level":1}`. The [v1 protocol](../ai/PROTOCOL_SPEC.md) and [environment specification](../ai/ENVIRONMENT_SPEC.md) describe the supported subset. The [Task 002 milestones](TASK_002_INTERFACE_DESIGN.md) track future work.

The handshake adds `get_legal_actions` and `step` to the existing reset and observe capabilities. It reports `step_actions:["plant","wait"]`, `max_step_ticks:1000` and only `adventure`. It retains the live Ready/Playing distinction. `get_legal_actions` takes an empty object and returns `episode_id`, `revision`, `actions` and `selection:null`. The initial query returned wait and nine legal positions on zero-based row 2. After the first purchase, only wait remained legal throughout the trace.

## Preflight and native commit

1. [`Session::Request` and `Session::Step`](../../src/Lawn/AIProcess.cpp) check the lifecycle, exact field sets, types, integer ranges and current episode/revision before changing the engine. `n_ticks` is an integer from 1 through 1000. The action is exactly wait or plant with signed 32-bit integer slot, row and col. Unknown actions and malformed fields return `INVALID_ARGUMENT`. Unknown commands return `UNSUPPORTED_COMMAND`. Missing episode context returns `WRONG_STATE`. A stale pair returns `STALE_STATE` with the current identity and revision.
2. [`AIAdventure::LegalActions` and `TryPlant`](../../src/Lawn/AIAdventure.cpp) share `PlayingBoard` and `PlantRejection`. The former validates a supported playing boundary, neutral cursor and tutorial. The latter checks bounds against the actual seed bank and displayed grid, packet type, refresh and activity, [`SeedPacket::CanPickUp`](../../src/Lawn/SeedPacket.cpp) and [`Board::CanPlantAt`](../../src/Lawn/Board.cpp). Native checks include current cost, `CanTakeSunMoney` including pending sun, planting prerequisites, dirt rows and existing layers. Query enumerates wait, then slots, rows and columns in ascending order. There is no per-episode plant quota.
3. Rule failures return `ILLEGAL_ACTION` with a stable `details.reason`. The checks never lift a card, try a purchase or roll back a trial planting. `InputState` compares hidden cursor fields, tutorial/timer/arrow, out-of-money counter, help flags and advice text/style/duration across enumeration and preflight. `MTAutoDisallowRand` adds an assertion guard in debug builds. No RNG state is sent to clients.
4. On success, `TryPlant` uses `GridToPixelX/Y` and the center of the native 80×100 day-lawn cell in logical coordinates. It checks the inverse `PlantingPixelToGridX/Y` mapping. `SeedPacket::MouseDown` performs the pickup, tutorial change and `Deactivate`. The adapter verifies the held card and calls `Board::MouseDownWithPlant` directly. This bypasses screen scaling, system mouse movement and the generic `Board::MouseDown` coin-hit path. Native code rechecks the target, calls `TakeSunMoney`, `AddPlant`, `WasPlanted`, sets the next tutorial state and clears the cursor. The adapter checks the same Board, the new normal-layer plant, one additional plant and card use, refresh start and cursor cleanup.
5. A recoverable rejection consumes zero ticks and leaves revision unchanged. Unexpected errors during pickup, planting, updates or observation trigger fatal `ENGINE_ERROR`. The dispatcher marks loading failed so [`LawnApp::ShutdownHook`](../../src/LawnApp.cpp) skips the partial save. The worker flushes the error, exits 1 and cannot accept a retry on mutated state.

## Time and observation

[`AIAdventure`](../../src/Lawn/AIAdventure.h) owns only connection-local episode identity and counters. Reset starts revision at zero and includes the completed intro ticks in the episode clock. Each successful step commits the selected action once before its first update. Wait has no input side effect.

```text
Session::Step
  validate → TryPlant once if requested → AIAdventure::Advance
    repeat n_ticks times
      LawnApp::UpdateAITick
        PumpAIWindow → LawnApp::UpdateFrames → ProcessSafeDeleteList
        verify the same live Board and exactly one Board update
      verify supported playing state → increment episode tick
    increment revision once
  AIAdventure::Observe → return budget, counts, empty events and full snapshot
```

[`LawnApp::UpdateAITick`](../../src/LawnApp.cpp) is shared with reset and declared in [`LawnApp.h`](../../src/LawnApp.h). Each full application update runs the app counter and deletion queues, superclass Widget updates, Board, cutscene, gameplay and effects, music and `CheckForGameEnd`. Board identity is checked before dereferencing the post-update Board. Events are pumped every tick. Step requests allow a repaint on the first tick and every 32 ticks thereafter. Between requests only event processing and repainting continue, with no real-time simulation or catch-up. [The platform input gate](../../src/SexyAppFramework/platform/default/Input.cpp) keeps human gameplay input out of AI sessions. [The framework update guard](../../src/SexyAppFramework/SexyAppBase.cpp) runs commanded Widget updates while minimized.

Remaining in Playing consumes the entire budget. Each successful response has `requested_ticks == executed_ticks == new.tick - old.tick`, `new.revision == old.revision + 1`, `stop_reason:"budget"` and `events:[]`. Unsupported transitions fail closed. No terminal result or stage event is synthesized.

| Observation | Native source and semantics |
|---|---|
| Tutorial | `Board::SetTutorialState` moves from `level_1_pick_up_peashooter` through the transient planting state to `level_1_refresh_peashooter`. `SeedPacket::FlashIfReady` checks affordability. The tutorial stays in refresh at 50 sun even when the card activates. `Board::UpdateZombieSpawning` holds spawning during this tutorial. |
| Plants and occupancy | [`AIAdventure::Observe`](../../src/Lawn/AIAdventure.cpp) reads live Peashooters from `mPlants`. It maps the native seed, Imitater, row, column, HP, `STATE_NOTREADY` (idle) and sleep flag. `GetPlantsOnLawn` supplies base, main, armor and overlay IDs. The planted cell's main ID matches its plant record. |
| Seed packet | Actual slot, activity, seed, Imitater and `GetCurrentPlantCost`. [`SeedPacket::Update`](../../src/Lawn/SeedPacket.cpp) activates only at `mRefreshCounter > mRefreshTime`. While refreshing the observation uses `max(0, mRefreshTime - mRefreshCounter + 1)`, otherwise zero. |
| Sun | `mSunMoney` and `CountSunBeingCollected` supply balance and pending. `Board::UpdateSunSpawning` creates natural sky sun. [`Coin::Update`, `UpdateFall`, `GetSunValue` and `UpdateFade`](../../src/Lawn/Coin.cpp) drive position, age, value and lifetime. Live, uncollected sun is reported until it dies. No automatic pickup or credit. |
| Identity | Episode, kind and [native DataArray ID](../../src/PvzpLib/DataArray.h) preserve slot generation. Sky sun additionally uses its birth tick derived from episode tick minus native age to disambiguate generation wrap. Reads assign no new IDs. Entity arrays sort by ID, packets by slot and cells by row then column. |
| Scope guards | No unsupported live plant, on-board zombie, spawned wave, projectile, grid item or non-sun collectible is silently serialized as empty. Street-preview zombies remain excluded. The reachable fixture is nonterminal. Removed-mower tracking, full combat mappings and terminal latching remain pending. |

## Reproduce the committed tests

Run from the repository root in a macOS graphical session with the existing build configuration.

```sh
cmake --build build-mac --parallel 8
python3 scripts/ai/smoke_plant_step.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
```

[`smoke_plant_step.py`](../../scripts/ai/smoke_plant_step.py) reuses the standard-library [subprocess harness](../../scripts/ai/smoke_handshake.py) and [reset and observation assertions](../../scripts/ai/smoke_reset_observe.py). They launch the actual executable with `-ai-env`, absolute resource paths and fresh private save directories, drain stderr, enforce deadlines and check exit status, trailing stdout and cleanup. The previous smokes expect the expanded handshake, reserve only unimplemented commands for unsupported-command checks and verify critical JSON types. The decoder rejects duplicate keys and non-finite values, including exponent overflow. Error comparisons distinguish integer, floating-point and boolean values. Resource failure and overlap tests use disposable copies or temporary invalid paths.

## Results on macOS ARM64

**Confirmed with the regular build.** All four commands above passed. The version reported during validation was `0.3.1` with pre-commit build identifier `0.3.1-5-gf43c92229652`.

| Check | Observed result |
|---|---|
| Fresh reset and legal discovery | Reset reached the original tutorial at tick 856 in these runs. Initial 5×9 board, one active packet, 150 sun, 100 cost. Repeated query and observe returned identical typed snapshots and stable action order before and after a 1.1-second idle interval. |
| All nine advertised targets | An additional regular-build run used one worker and nine fresh episodes. In each, wait 1000 ticks before planting, verify unchanged candidates, then submit one of the nine columns with a 1000-tick plant budget. All nine commits produced one plant in the advertised cell, the matching occupancy ID, revision 2 and 50 sun. |
| One-tick plant | First listed plant at row 2, col 0. Exactly one awake Peashooter, HP 300, matching main-layer occupancy, 50 balance, 0 pending, inactive card with 750 ticks remaining, refresh tutorial. Tick increased by 1 and revision by 1. Native cursor and pickup checks passed. |
| Controlled waits | Wait budgets included 1, 10, 12, 17, 340, 381, 440 and 1000. All executed exactly, each with one revision change. At elapsed tick 750 after submission, 1 cooldown tick remained. At 751 the packet was active with 0 remaining. Query still returned only wait. A plant on a different empty grass cell returned `insufficient_sun`. |
| Natural sun | No sun through elapsed tick 399. At 400 one 25-sun entity appeared. Its ID was stable as it fell and rested on the ground. Two 1000-tick waits verified expiry of the original ID. No balance increase, automatic collection or plant ID change. Post-advance idle snapshots remained identical. |
| Rejection and recovery | Wrong state before reset, malformed JSON, duplicate nested keys, non-finite/overflow numbers, bad slot, coordinates, blocked row, wrong types and ranges, missing/extra fields, unsupported actions, cooldown, insufficient funds, stale revision and prior episode at matching revision. Complete observations and legal results stayed unchanged across recoverable errors. Legal steps still succeeded. |
| Combined constraints | While cooling, the packet is also unaffordable. That request accepts either applicable rejection reason. The trace verifies cooldown progression directly and isolates insufficient funds after activation. A funds-sufficient cooling packet and a funds-sufficient occupied target cannot be isolated with these actions. |
| Reset and shutdown | A 410-tick plant at the opposite edge committed once. With a live plant, 341 cooldown ticks and a falling sun, reset produced a new episode, revision 0, fresh tutorial, 150 sun, empty entities and the original card. Close and a separate EOF after planting exited 0 with protocol-only stdout and removed temporary directories. |
| Prior regressions | Task 004 reset twice at 856 ticks, idle equality for 1.5 seconds, invalid reset inputs, fatal delayed-resource fault with no partial save, and EOF passed. Task 003 handshake, version, framing, invalid paths, symlink and overlapping-root rejection, corrupted archive and clean EOF passed. Eight additional malformed response frames were rejected in a local decoder check. |
| Isolation | Before and after the runs, relative file lists, modification times and SHA-256 contents matched for all 7 original resource files and 254 existing player-data files. Temporary diagnostics, profiles, resource copies and binaries are excluded from the commit. |

### Additional runtime checks with temporary test builds

The following checks used separate executables linked from the same build's objects with temporary source copies for instrumentation. They ran the native engine and SDL on macOS. No test hooks, fixture overrides, new protocol commands or probe binaries ship in this change. The four commands above run the regular tests only.

- **AI minimization and input.** The probe requested `SDL_MinimizeWindow` before stepping and `SDL_RestoreWindow` after the waits. It required agreement between `SDL_WINDOW_MINIMIZED` and `mMinimized` on each step tick and verified restoration. The plant smoke passed under these conditions, including tick deltas, refresh boundaries, idle freeze and stable IDs. A repeat queued SDL mouse and Space events between requests and passed the same checks. Comparisons use native timing relationships within a run. Random sky coordinates can differ between workers.
- **Read-only RNG.** In-process comparisons of the global `MTRand::Serialize()` before and after observation, legal queries and recoverable errors matched. The probe kept the bytes internal. This check covers the tested request paths only.
- **Failure after commit.** In separate runs the probe threw immediately after native planting or removed the Board with `KillBoard` at that point. Both returned fatal `ENGINE_ERROR`, exited 1 without extra stdout and left no `userdata/game*` save.
- **Normal gameplay.** The ordinary executable was launched with a private temporary save directory. Desktop automation could not attach reliably. A separate normal-mode test build ran without `-ai-env`, used a disposable new profile, entered native Adventure 1-1 through `PreNewGame` and exercised ordinary `WidgetManager` mouse down/up for card and lawn. It verified the tutorial, plant, cursor, debit and refresh. Space paused gameplay and the refresh counter for 25 updates. Space resumed both. SDL minimized and restored the window, verified both flags and confirmed continued play with the plant and 50 sun. The process exited 0. This coverage starts inside the game input layer.

### Pending manual checks and limits

Physical mouse/keyboard delivery, menu navigation, visual rendering and native window controls in the uninstrumented build still need a manual pass. To repeat with a disposable normal profile, run the following from the repository root.

```sh
session=$(mktemp -d)
build-mac/pvz-portable "-resdir=$PWD/assets" "-savedir=$session"
```

Create a test player, enter Adventure 1-1, lift the Peashooter and plant on the middle row. Check the tutorial, empty cursor, 50 sun and card shading. Press Space to pause and resume. Minimize and restore through the desktop, check the board and cooldown resume, then close. Discard only that temporary session. No earlier manual playthrough is counted as a Task 005 result.

**Remaining work.** This fixture cannot collect sun or afford a second Peashooter on the observed path. There is no shovel, chooser, active ability, other level, survival, seed control, checkpoint, headless mode, model or RL integration. Cross-process determinism, physical window-close interruption and lost-response recovery remain unverified. A future collection action will need native hit eligibility, in-flight credit and safe preflight. Add combat visibility and health mappings and terminal latching before enabling trajectories that can reach those states.
