# Task 010 — First-time Adventure 3-1 and board coordinates

## Evaluation budget

The first Rule episode won after 30,801 executed ticks. At the model's 100-tick minimum this takes about 309 decisions before allowing for different play or short steps. Before starting the sole live LLM attempt we fixed the limits at 400 decisions, 450 calls including retries, 40,000 ticks and 900 seconds. Planning is disabled. The fixed six-card loadout is part of the fixture.

## Scope and setup

The new `adventure_pool` fixture starts first-time Adventure 3-1 directly at internal level 21. The existing JSONL v1 worker advertises levels 1, 4 and 21. The public decisions remain `plant`, `collect_sun` and `wait`. See the [environment](../ai/ENVIRONMENT_SPEC.md) and [protocol](../ai/PROTOCOL_SPEC.md) for the wire fields.

The local ARM64 build was made from the Task 010 working tree on `a86e5ac`. It reported `0.3.1-12-ga86e5ac74335`. These were real SDL process runs in private sessions. No human profile, manual selection, model fallback or save restore was required.

1. [LawnApp::ResetAIAdventure](../../src/LawnApp.cpp) clears the isolated profile with `PlayerInfo::Reset`, sets level 21, calls `BoardInitForPlayer` and enters Adventure through `PreNewGame` without loading a save. Purchases are empty. The reset checks both the packet upgrade and pool cleaner. Only this AI fixture initializes the animation clock left unset by the [chooser constructor](../../src/Lawn/Widget/SeedChooserScreen.cpp).
2. The native award sequence through level 20 unlocks 17 regular seeds. Repeater and Lily Pad are seed types 7 and 16. `LawnApp::GetSeedsAvailable`, `HasSeedType` and [Board::GetNumSeedsInBank](../../src/Lawn/Board.cpp) allow six slots with no purchases.
3. Between full application ticks [AIAdventure::AdvancePoolIntro](../../src/Lawn/AIAdventure.cpp) confirms visible Dave messages through [CutScene::KeyDown](../../src/Lawn/CutScene.cpp) with Return. It checks each seed against native availability and chooser restrictions, calls `ClickedSeedInChooser`, waits for flights to finish, verifies each slot with `FindSeedInBank` and submits `OnStartButton`. The original cutscene proceeds to Playing. The 3,000-tick guard still applies.
4. The observed reset boundary was tick 1,242, revision 0, tutorial off, no blocking dialog, 50 sun, zero pending, 0/10 waves, six ordinary lawn mowers and an empty 6 × 9 board. Rows 2 and 3 are water. Rows 0, 1, 4 and 5 are grass. The 55 initial choices were wait, 36 Sunflower cells and 18 Lily Pad cells. Intro duration is measured on each reset.

The trajectory records the requested level and `fixture_setup` with first-Adventure status, fixture selection, ordered deck and empty purchases. The actual initial packets were as follows.

| Slot | Seed | Sun | Active | Remaining cooldown ticks |
|---:|---|---:|---|---:|
| 0 | Peashooter | 100 | yes | 0 |
| 1 | Sunflower | 50 | yes | 0 |
| 2 | Cherry Bomb | 150 | no | 3,500 |
| 3 | Wall-nut | 50 | no | 2,000 |
| 4 | Lily Pad | 25 | yes | 0 |
| 5 | Repeater | 200 | yes | 0 |

## Coordinates, layers and combat

The previous model view gave plants grid indices and zombies sprite pixels without their shared column mapping. [AIAdventure::Observe and TryPlant](../../src/Lawn/AIAdventure.cpp) now derive the origin and pitches from `Board::GridToPixelX/Y`. Rows increase downward from zero and columns increase rightward from zero. All positions are logical board pixels. Window scaling has no effect.

| Surface | Top left | Cell size | Plant target at row r and column c |
|---|---|---|---|
| Day lawn | (40, 80) | 80 × 100 | (80 + 80c, 130 + 100r) |
| Pool | (40, 80) | 80 × 85 | (80 + 80c, 122 + 85r) |

The integer target uses half the native pitch rounded down. Both `PlantingPixelToGrid` inverses must return the requested cell before pickup. Query and commit share the native packet and `CanPlantAt` checks. `SeedPacket::MouseDown` and `Board::MouseDownWithPlant` perform the purchase and planting. The resulting plant must be in the expected layer.

The authoritative lane is the zombie's native row. Sprite `x_px,y_px` stay intact. `body_x_px` is the horizontal midpoint of [Zombie::GetZombieRect](../../src/Lawn/Zombie.cpp), based on the native rectangle. The model sees `body_col = (body_x_px - 40) / 80 - 0.5`. Integer values coincide with cell centers and half-integers with edges. This coordinate can fall outside the grid. Smaller columns lie ahead of a left-moving center and larger ones behind it. Peashooters and Repeaters fire right. This comparison alone cannot establish contact, bite range or a future hit.

- On 1-4 the test observed row 1 at body x 550, column 5.875. Column 3 was ahead and column 7 behind. The Wall-nut landed in column 3.
- On 3-1 a row 4 sprite at x about 714.16 had body x 771, column 8.6375, beyond the right edge at 8.5. The value was preserved. The water test placed a pad and bomb in row 3, column 8 at logical target (720, 377).
- `Board::GetPlantsOnLawn` supplies separate `base` and `main` IDs for a pad and its occupant. Each retains independent HP, state and lifetime. The [compact encoder](../../scripts/ai/pvz_ai/llm_prompt.py) resolves the layer by matching each ID in that cell and emits a tuple per plant. The [independent reader](../../scripts/ai/read_trajectory.py) verifies unique references, coordinates, layers, model tuples and all choice indices against the original observation and legal actions. It allows less than 1e-12 difference for equivalent floating-point center calculations.
- [Plant::UpdateLilypad and UpdateShooter](../../src/Lawn/Plant.cpp) control the temporary pad protection and paired firing. Native zombie types here are normal, conehead and flag. The `water` field distinguishes dry, entering, in-pool and leaving independently of combat and armor. Pool emergence from `Board::SpawnZombiesFromPool` uses the native rising phase.
- [LawnMower::Update](../../src/Lawn/LawnMower.cpp) removes an ordinary mower when it runs into the pool. The model gets the mower type, row, state and sinking rule. A removed mower leaves the live array. Remaining mowers can separately disappear during win bonuses.
- `Zombie::TrySpawnLevelAward` produces the level-ending seed packet (Squash). The existing worker acknowledges the landed reward after ordinary sun clears, then drives native fade and profile settlement. Coin drops are permitted on this level and stay separate from collectible sun. There is no money action. The final observation is retained before Board disposal, with no transition to 3-2.

## Run

From the repository root, use the existing macOS CMake, Ninja and vcpkg configuration and an active graphics session. The LLM needs Apple Intelligence and the Task 009B Foundation Models helper. The helper was already available in this test. The Swift command below builds it if needed. Use fresh trajectory paths on subsequent runs.

```sh
cmake --build build-mac --parallel 8
mkdir -p logs/task010
xcrun swiftc -module-cache-path logs/task010/swift-cache scripts/ai/foundation_models.swift -o build-mac/pvz-foundation-models

python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent rule --episodes 1 --max-ticks 45000 --trajectory logs/task010/rule.jsonl
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent random --episodes 1 --seed 42 --max-decisions 1000 --max-ticks 40000 --trajectory logs/task010/random.jsonl
python3 scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent llm --episodes 1 --llm-config scripts/ai/llm.example.json --max-decisions 400 --max-calls 450 --max-ticks 40000 --max-seconds 900 --trajectory logs/task010/llm.jsonl

for agent in rule random llm; do
  python3 scripts/ai/read_trajectory.py "logs/task010/$agent.jsonl"
done
```

## Recorded evaluations

The same Environment, Runner and recorder ran each policy once. Episode seconds exclude process startup and shutdown. Executed ticks exclude the intro. All three stop reasons were `terminal`.

| Agent | Native result | Waves spawned | Decisions | Executed ticks | Final tick | Episode seconds | Plant / collect / wait |
|---|---|---:|---:|---:|---:|---:|---:|
| Rule | won | 10/10 | 496 | 30,801 | 32,043 | 2.506 | 39 / 80 / 377 |
| Random | lost | 8/10 | 284 | 22,603 | 23,845 | 1.757 | 30 / 35 / 219 |
| LLM | lost | 8/10 | 134 | 22,604 | 23,846 | 191.985 | 37 / 60 / 37 |

[Rule](../../scripts/ai/pvz_ai/agents.py) uses visible pressure, terrain and current legal slots to build income, prepare water cells and place defenders. It planted 19 pads, 11 Peashooters, five Wall-nuts and four Sunflowers over the episode. It entered Finishing at tick 31,371 with all six mowers and reached Won after settlement. Repeater fire was checked separately. Random sampled the complete list with Python seed 42. Engine RNG is uncontrolled.

The sole model attempt used local `SystemLanguageModel.default`, temperature 0.6, timeout 15 seconds per call, at most one retry, 100–1,000 ticks per decision, prompt `adventure-spatial-v4` and encoding `lawn-layers-v2`. No plan was supplied or carried forward. All 134 calls led to confirmed steps with zero retries, context errors or other technical failures. Including worker startup and shutdown, the run took 193.207 seconds. A normal zombie reached the house in row 4. Three mowers remained in rows 0, 2 and 3.

The largest legal list had 88 choices. The SDK prospective transcript count matched the subsequent input count on every call. The peak input was 2,191 tokens against capacity 4,096 with output reserve 80 and margin 128. Peak measured whole transcript was 2,209. SDK totals across independent calls were 212,017 input, 2,963 output and 214,444 whole-transcript tokens. The SDK counts the three views separately, so their totals need not add up.

### Spatial observations from the LLM trace

The model planted 16 pads, 15 Sunflowers, five Wall-nuts and one Peashooter over the game. These are counts of actions, including replacements. Each example below uses the observation before the decision and its confirmed placement.

| Decision | Observed lane and placement | Relative position |
|---:|---|---|
| 64 | Row 1 Wall-nut at column 1, x 160 | Centers 1.25 and 3.3625 were still to its right. |
| 75 | Row 1 Peashooter at column 3, x 320 | The eating and walking centers at 1.25 and 1.7875 were already to its left. |
| 91 | Row 0 Wall-nut at column 8, x 720 | One center at 5.575 had passed that column. Another at 8.7625 was approaching. |
| 94 | Row 2 Sunflower at column 1 | A distinct main plant appeared on an existing pad. |

The new representation and executed targets agreed in these samples. A shooter could still face later arrivals and a wall can intercept a different zombie. This trace cannot establish the model's intent or isolate the cause of earlier placements. No tactical prompt changes or extra model attempts were made.

## Regression checks and limits

```sh
python3 scripts/ai/smoke_pool.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_adventure_episode.py build-mac/pvz-portable assets
python3 scripts/ai/smoke_multi_lane.py build-mac/pvz-portable assets
python3 -B scripts/ai/test_llm_agent.py -q
```

- The pool smoke passed. It rejected a mismatched fixture, a land pad, an unsupported bare-water planting, duplicate pad and occupied upper layer without changing state. Pad protection expired after 100 ticks. With enough funds and ready cards, all five upper plants were legal. A stacked Cherry Bomb disappeared after 100 ticks, preserving the original pad ID and reopening the upper layer.
- An isolated Repeater showed shooting and two health decreases on the same row 0 zombie at ticks 4,749 and 4,774. Exposed water stacks suffered damage and removal. Both ordinary water-row mowers ran and disappeared during Playing. The test saw all four water states and a native loss. An additional Rule run within this smoke won. Both terminal snapshots remained readable, rejected further steps and allowed clean resets with stale requests rejected.
- The same worker switched back to 1-1 and 1-4. Both dedicated day-level smokes also passed. The 1-4 Rule run won in 22,222 executed ticks. All 14 offline tests passed, including layer corruption, unclipped coordinates and plan handling.
- The reader accepted all three new files and historical Task 008, Task 009 and both Task 009B samples, including the recorded Task 009 context failure. A separate encoding check reconstructed the full legal lists for all 780 Rule and Random decisions with planning off. Local logs stay under ignored `logs/`.
- File names, modification times and content digests in the original resources and existing player data matched before and after the tests. Human desktop play and the pending manual observation were not repeated. Spawns, timings and outcomes can vary between runs.

These episodes verify a fixed loadout and a narrow set of flat-board mechanics. Autonomous selection, longer-term planning, other aquatic families, survival, shovel actions, checkpoints and deterministic replay remain outside the implementation. The small sample does not support a strategy ranking.
