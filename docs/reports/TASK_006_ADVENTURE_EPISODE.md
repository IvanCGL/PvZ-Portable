# Task 006 — Complete Adventure 1-1 episode

**Confirmed.** The Python rule player won first-time Adventure 1-1 without user input, read the final observation after Board teardown and reset to a clean 1-1 in the same real macOS ARM64 process. Work started on clean `ai-dev` at `ba4c41c4d5b1826496dd0bfe9c108fe4d7c74bf9`. The existing v0.3.1 CMake/Ninja and vcpkg build was reused. No new packages, resource changes or protocol version change were needed.

## Run

From the repository root in a macOS graphical session, use the existing build directory and Python standard library.

```sh
cmake --build build-mac --parallel 8
python3 scripts/ai/play_adventure.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_adventure_episode.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_plant_step.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
```

[`play_adventure.py`](../../scripts/ai/play_adventure.py) launches an isolated SDL worker through the existing harness. It takes a legal sun first, otherwise the leftmost legal Peashooter cell, otherwise waits 80 ticks in play or up to 1000 during settlement. It uses only public observations and actions. It logs purchases, pickups, wave and phase changes, prints the outcome, verifies the final snapshot, resets and closes. Exit codes are 0 for a win, 1 for a loss, 2 for interruption and 3 for a protocol, engine or validation failure. Add `--max-steps 1` to exercise an intentional interruption. Local validation logs are under ignored `build-mac/`.

### Recorded regular-build run

| Boundary | Observed result |
|---|---|
| Reset | `ep1`, tick 856, revision 0, 150 sun |
| First plant | Tick 857, col 0, 50 sun |
| Second plant | Tick 1820, col 1, balance −25 and pending 25. Native credit then brought both to 0. |
| Combat | Four waves, eight explicit sun pickups over the episode, three Peashooters planted |
| Finishing | Tick 5825, revision 73, no live enemies, 50 sun, outcome still null |
| Won | A 1000-tick wait executed 659 ticks. Tick 6484, revision 74, `stop_reason="terminal"`, `done=true`, `outcome="won"`. Repeat observe matched. |
| New episode | `ep2`, tick 856, revision 0, 150 sun, original tutorial and empty lawn. Close exited 0. |

These counts describe one run. Random positions and exact finishing times can differ.

## Implementation

- [`Session::Step`](../../src/Lawn/AIProcess.cpp) accepts `{"type":"collect_sun","id":"<current token ID>"}` alongside plant and wait. It checks exact fields, types, episode and revision before commit. [`AIAdventure`](../../src/Lawn/AIAdventure.cpp) shares the same ID-ordered, native hit-tested sun view between observation, legal query and pickup. Missing or ill-typed IDs return `INVALID_ARGUMENT`. Unavailable, expired, duplicate and foreign IDs return `ILLEGAL_ACTION` with `sun_unavailable`. No failed preflight advances time.
- [`Coin::MouseDown → Collect → UpdateCollected → ScoreCoin`](../../src/Lawn/Coin.cpp) handles pickup, flight and credit. [`Board::CanTakeSunMoney`](../../src/Lawn/Board.cpp) includes pending sun. Native card refresh, spending and the second planting complete the tutorial and release spawning.
- Live Peashooters expose firing state, HP and matching occupancy IDs. Normal zombies expose native position, row, walking, eating, head loss, death, mower or house-entry state and four health components. Dead entries and street previews are excluded. Native array generations distinguish successive occupants. The [environment](../ai/ENVIRONMENT_SPEC.md) and [protocol](../ai/PROTOCOL_SPEC.md) define the mappings and legal order.
- [`Zombie::TrySpawnLevelAward`](../../src/Lawn/Zombie.cpp) marks the first Finishing boundary. Planting stops. Remaining sun can be collected explicitly or left to expire. The worker waits for the final seed packet to land and for ordinary sun, including in-flight tokens, to clear. Only then does it invoke the reward's native pickup. This prevents `Board::FadeOutLevel` from sweeping ordinary sun. All waiting and fade ticks consume requested budget.
- [`LawnApp::CheckForGameEnd`](../../src/LawnApp.cpp) runs native profile settlement on level completion. AI mode defers Board removal and skips award UI. Loss requires `Board::ZombiesWon`'s lost result and corresponding scene. [`AIAdventure::Advance`](../../src/Lawn/AIAdventure.cpp) counts complete application updates, increments revision once, copies the final snapshot and then calls `KillBoard`. Terminal queries return no actions and further steps return `WRONG_STATE`. A valid reset clears the latch. AI shutdown skips the save shortcut that would otherwise settle an interrupted fade.

## Verification and limitations

**Regular build.** All commands above passed. [The episode smoke](../../scripts/ai/smoke_adventure_episode.py) verified stale, malformed, expired, foreign and duplicate pickups, in-flight spending, occupied-cell rejection, full-state equality on errors, combat freeze, movement, damage, stable IDs, entity removal, finishing, terminal rejection and reset. An exposed right-side planting exercised plant damage and removal. Tasks 003–005 passed with the updated handshake and action lists, including delayed-resource failure, EOF, stdout purity and cleanup.

Separate real-process checks reached Finishing with two sky tokens. Explicitly collecting one and waiting credited exactly 25 sun. Close and EOF during fade produced no outcome or partial Board save. A zero response deadline discarded the worker without retry. A one-step controller limit returned 2. Before and after testing, file lists, modification times and SHA-256 contents matched for 7 original resource files and 254 existing player-data files.

**Failure coverage.** Ten additional right-side episodes still won with mower assistance. Natural defeat through public actions was not observed. A temporary diagnostic build invoked the native `ZombiesWon` path on a live zombie. The 1000-tick wait stopped after 99 ticks with `lost`, a stable snapshot, no legal actions and a successful reset. A separately injected exception immediately after sun pickup returned fatal `ENGINE_ERROR`, exit 1 and no partial save. These are injected-path tests. No diagnostic hooks ship in the worker.

**Desktop coverage.** Ordinary-mode diagnostic runs with the original swap interval timed out. A process sample showed a wait inside `Cocoa_GL_SwapWindow`. With vertical sync disabled only in a temporary test build, ordinary WidgetManager input, planting, pause/resume, combat, Board disposal, the native award screen and profile advancement passed using an isolated test profile. A separate minimize/restore attempt did not confirm the window flags. Default desktop display behavior, physical input and minimization remain pending manual verification. Launch without `-ai-env` using a fresh temporary `-savedir`, play 1-1, pause and restore the window, and check the reward screen. Production desktop display settings are unchanged.

**Scope.** Only `adventure_smoke` level 1 is enabled. Other levels, survival, shovel, chooser, model and RL integration, checkpoints, headless execution and deterministic replay remain outside this task.
