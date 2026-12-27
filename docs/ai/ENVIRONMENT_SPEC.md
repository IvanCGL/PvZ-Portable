# PvZ AI environment specification

This is a proposed v1 contract for PvZ-Portable v0.3.1 at engine baseline `c2dfd82`. Python owns a standalone C++ subprocess. The game main thread owns engine state, actions, and simulation. LLM, RL, and hybrid agents use the same environment. See the [wire protocol](PROTOCOL_SPEC.md), [implementation and acceptance plan](../reports/TASK_002_INTERFACE_DESIGN.md), and [engine evidence](../reports/TASK_001_ENGINE_EXPLORATION.md).

Task 003 implements isolated startup and shutdown. [Task 004](../reports/TASK_004_RESET_OBSERVE.md) adds repeated reset and frozen observations. [Task 005](../reports/TASK_005_PLANT_STEP.md) implements legal queries, `plant` and `wait`. [Task 006](../reports/TASK_006_ADVENTURE_EPISODE.md) adds `collect_sun`, combat, settlement and terminal snapshots for first-time Adventure 1-1. [Task 017](../reports/TASK_017_SHOVEL_AND_REBUILD.md) enables targeted shoveling in Pool Survival Normal. [Task 018](../reports/TASK_018_POOL_SURVIVAL_HARD.md) adds Pool Survival Hard. [Task 019](../reports/TASK_019_POOL_SURVIVAL_ENDLESS.md) adds Pool Survival Endless. [Task 020](../reports/TASK_020_FULL_PLANT_SUPPORT.md) adds the full plant catalog and manual Cob Cannon targeting. [Task 022](../reports/TASK_022_STAGE_CHECKPOINTS.md) adds same-build Endless chooser checkpoints. Seed control and headless execution remain planned.

[Task 007](../reports/TASK_007_AGENT_FRAMEWORK.md) documents the reusable Python client, policy interface, episode budgets, trajectory format and evaluation CLI. The worker still uses protocol v1. A Python policy seed affects only the policy's random choices.

[Task 008](../reports/TASK_008_LLM_AGENT.md) adds an on-device language model policy to that runner. It uses public observations and the same legal actions. Its model-call records and budgets are Python-side only.

[Task 009](../reports/TASK_009_MULTI_LANE_ENVIRONMENT.md) extends the same worker, agent interfaces and recorder to first-time Adventure 1-4. The CLI accepts `--level 1` (default), `--level 4` and `--level 21`. Python accepts `Environment(executable, resources, level=4)` and `env.reset(level=1)`. A successful explicit switch sets the selection for subsequent resets.

[Task 009B](../reports/TASK_009B_LLM_CONTEXT_BUDGET.md#run) gives the LLM a compact view of those public states and all legal actions. Rebuild the Swift helper before using the updated CLI. `--agent llm` uses no memory by default. Add `--plan` or use `LLMAgent(backend, planning=True)` with the shared Runner to carry one short model-written plan across confirmed steps. Preflight checks include the output reserve. The C++ wire format is unchanged.

[Task 010](../reports/TASK_010_POOL_ENVIRONMENT.md) adds the first pool level. Use `Environment(executable, resources, level=21)` or `env.reset(level=21)` to load it. The same three actions apply. The LLM prompt is `adventure-spatial-v4` with `lawn-layers-v2` encoding. Planning remains opt-in.

### Pool Survival Normal

[Task 015](../reports/TASK_015_POOL_SURVIVAL_NORMAL.md) adds `--mode pool_survival_normal`
and `Environment(executable, resources, mode="pool_survival_normal")`. Omit the Adventure level.
By default reset uses `pool_survival_fixed_10` on a new isolated profile with one Adventure completion,
zero challenge records, all 49 chooser seeds including the eight shop upgrades and Imitater,
and four packet upgrades for ten slots. No pool cleaner or other purchases. Six rows,
water in rows 2 and 3, 50 initial sun. The fixture selects the six Adventure 3-1 cards below
followed by `cattail`, `gatling_pea`, `tall_nut`, `jalapeno` each time. The fixed order and
purchases are part of the trajectory metadata.

The original chooser restores cooldowns by seed. During repick the bank temporarily holds
empty packets. At that point the snapshot shows the fixed destination slots with native
chooser cooldowns and active false. A populated packet reports its native activity, which
alone does not establish legality. Cattail replaces a bare Lily Pad in water and occupies
the main layer with no pad below it. Gatling Pea replaces Repeater and leaves any supporting
pad intact. Upgrade entities have their own IDs. Both shooters report idle or shooting.
Tall-nut uses the Wall-nut damage states. Jalapeno uses arming. The normal mode zombie
mapping also covers pole vaulters, bucketheads, newspapers, screen doors, football,
dancers, backup dancers, ducky tubes and snorkels. Special phases use the native phase
name in lowercase without the `PHASE_` prefix. The public state excludes loot, projectiles,
chooser previews and future waves.

### Agent-directed Pool Survival loadouts

[Task 016](../reports/TASK_016_AUTONOMOUS_LOADOUT.md) adds `--loadout agent` or
`Environment(executable, resources, mode="pool_survival_normal", loadout="agent")`.
The default `--catalog legacy16` fixture `pool_survival_agent_10` uses the same 49 unlocks and purchases. It reports
`loadout_control:"agent"`. It offers 16 supported seeds in stable identifier order and requires
ten distinct available seeds in slot order. The other 33 remain unlocked outside this fixture.
The chooser does not require an economy plant, water support, or a matching prerequisite in the
same deck. A suitable plant on the lawn can satisfy an upgrade. Board entities survive deck
changes under normal game rules. A seed omitted at the previous chooser has no saved recharge
when selected again. A retained seed carries its own counter even when moved to another slot.

Reset stops at the first actionable `seed_selection`. The bank is empty and the descriptor
is in `observation["seed_selection"]`. Python checks the matching legal query descriptor
and returns the empty indexed action list. Submit the whole deck in one step, as in the
[wire example](PROTOCOL_SPEC.md#agent-directed-selection). Native animation and entry consume
explicit updates. In `starting`, only wait is legal. Before installation, displayed slots show
the committed order, inactive, with carried timers. After installation they show the actual
packets. The first playing tick returns `stage_started`. After each intermediate stage,
`stage_transition` leads to another actionable chooser in the same episode. Normal with the legacy catalog exports no preview.

The six additional plants use the native planting and combat code. Twin Sunflower replaces
Sunflower, with idle or flashing state. Winter Melon replaces Melon-pult. Both melon types
and Snow Pea report idle or shooting. Pumpkin reports the Wall-nut damage states in `armor`
and can share a water cell with a pad and a main plant. Torchwood is a passive main plant
reported as idle. In its row it converts passing snow peas to plain peas and plain peas to
fire peas. A second conversion needs another torch. Melons and Cattail spikes are unaffected.

The Codex adapter uses `pool-loadout-v1` alongside the existing spatial encoding. Its chooser
reply contains `seeds` (ten distinct stable strings) and `n_ticks`. In combat it uses the usual
`choice` and `n_ticks`, with rule text for current cards and live plants. The chooser catalog
is omitted in combat. Planning is disabled. Rule and Random can use this fixture independently.

### Full plant catalog

Use `--loadout agent --catalog full49` (Python `catalog="full49"`) for Pool Survival
Normal, Hard or Endless. The separate `pool_survival_full_10` fixture uses the same
profile, empty start, 50 sun and ten slots. Each agent run records the candidate IDs
and catalog version in `fixture_setup`. Existing commands default to `legacy16-v1`.
See the [coverage table](../reports/TASK_020_FULL_PLANT_SUPPORT.md) and
[wire format](PROTOCOL_SPEC.md#full-plant-actions).

- `full49-v1` follows native ID order through Imitater. The chooser offers 48 concrete
  cards plus one Imitater with 40 possible targets. The target list comes from the
  range in `ImitaterDialog::SeedHitTest`. A card available in the chooser can have
  no current planting sites. This includes Grave Buster on the grave-free pool board.
  Only street actors visible at selection supply the preview, including in Normal.
- Price comes from `Board::GetCurrentPlantCost`. The bank keeps separate identities
  for an original and Imitater. `SeedChooserScreen::CloseSeedChooser` reuses the
  previous packet's refresh counter but recomputes its duration for the new target.
  The chooser reports the carried time for each alternative. Refresh finishes on
  the first tick strictly past the duration. A carried counter already past the
  new duration still needs the next update. No chooser simulates intro time.
- `Board::GetPlantsOnLawn` supplies actual links. Coffee Bean uses `overlay`.
  A Flower Pot or Lily Pad uses `base`. A transforming copy uses its target's
  layer. `Plant::ImitaterMorph` creates a new ID, with `imitated:true` and the
  new type. A Cob Cannon uses one ID at the left and right main positions.
  A jumping Squash, a lifted plant and a squished entity have no occupied layer.
- `state` reports the native PlantState name in lower case without its prefix.
  `squished` takes precedence. For STATE_NOTREADY the adapter distinguishes
  `potato_arming`, `imitater_preparing`, `shooting` and `arming`. The remaining
  `notready` denotes the engine's default state, independent of card cooldown.
  `working` means present and enabled. It excludes detached, grabbed, sleeping,
  waking and still-copying entities. Specific readiness, digestion, production,
  one-shot triggers, growth and reload depend on the current state and counters.
  `state_ticks`, `special_ticks`, `shooting_ticks` and `wake_ticks` are current
  counters. Animation-driven phases can have zero counters.
- The compact extensions are `pool-loadout-v2`, `pool-full-layers-v1` and
  `pool-full-rules-v1`. The former spatial base versions remain recorded.
  Cards append `imitates`. After the seven base columns plants append
  `id,type_layer,bungee_state,working,width,imitates,imitated,state_ticks,special_ticks,shooting_ticks,wake_ticks`.
  All three modes include the four Hard zombie columns, followed by
  `side,frozen,buttered` before any Bungee fields. Side comes from
  `mMindControlled` independently of facing. The board can contain a
  `crater` at a specific row and column. No spawn plans are exported.
  Only the chooser gets the catalog. During combat, rules cover current
  packets, live plants and their copy targets.

### Pool Survival Hard

Use `--mode pool_survival_hard --loadout agent` or
`Environment(executable, resources, mode="pool_survival_hard", loadout="agent")`.
The underlying mode is `GAMEMODE_SURVIVAL_HARD_STAGE_3`. It retains the same isolated
49 unlocks, 16 default candidates or 49 with `full49`, 10 ordered slots, 50 sun, empty initial lawn and purchases.
The same board persists for five stages of 20 waves, with two flags per stage. See
[flag and settlement boundaries](PROTOCOL_SPEC.md#pool-survival-hard). The
[Task 018C archive](../reports/TASK_018C_POOL_HARD_SUCCESS.md) links the verified ten-flag
LLM win and explains how to view the snapshots offline.

- Only at `seed_selection`, `enemy_preview` is the sorted set of living street types
  from `ZOMBIE_WAVE_CUTSCENE`, or null if absent. Pool previews can include an extra
  ducky tube. There are no counts, future wave data or hidden allowed lists.
  Preview actors are excluded from combat zombies. The preview does not forecast all threats.
- Hard adds `zamboni`, `bobsled`, `dolphin_rider`, `jack_in_the_box`, `balloon`, `digger`,
  `pogo`, `ladder`, `catapult`, `gargantuar`, `imp`. Native special phase names use lowercase
  without the prefix, including `digger_tunneling`, `digger_rising`, `digger_stunned` and
  `digger_walking`. Normal-phase vehicles report `driving`. Death states remain observable.
- Hard zombie fields append `facing` (left or right from `IsWalkingBackwards`), `space`
  (ground, underground, air, submerged, off_ground), `eating` and `chilled` (booleans).
  `health.flying` remains HP. `space` follows the phase and submersion branches of
  `Zombie::EffectedByDamage`. A popping balloon or thrown Imp is off_ground.
  Position categories alone cannot establish a valid target, collision or hit.
  Facing gives orientation. A rising or stunned Digger faces right before walking.
  For rightward motion, larger center columns are ahead. Preserve centers outside 0–8.
- `board.features` lists visible `{"type":"ladder","row":r,"col":c}` and
  `{"type":"ice","row":r,"left_px":x,"right_px":800,"first_col":c}`.
  The track starts at the native ice cap and extends to the right edge of the playfield.
  The first blocked cell comes from `Board::IsIceAt`. It can be null before the track
  reaches a cell. Blocked columns run from that cell through 8.
- `Plant::Squish` can leave a `state:"squished"` object with its own ID and HP.
  No occupancy layer references it. Its compact layer is null. Another plant can occupy
  that cell. The residue provides no defense and cannot be shoveled.
- Hard requests extend the baseline with `hard_rules:"pool-hard-rules-v1"` and
  `hard_encoding:"pool-hard-layers-v1"`. The compact zombie tuple appends
  `facing,space,eating,chilled` in that order. Features are passed through unchanged.
  The candidate directory and street preview only appear on chooser requests.
  Histories without these versions use the original representations.

### Pool Survival Endless

Use `Environment(executable, resources, mode="pool_survival_endless", loadout="agent")`.
The game uses `GAMEMODE_SURVIVAL_ENDLESS_STAGE_3`. Reset reuses the same isolated profile,
50 initial sun, 49 unlocks, ten slots, the same catalog options, purchases and autonomous chooser as Hard.
The same board carries plants, sun and native recharge across pairs of flags. The zero-based
stage can exceed four. The engine has no last stage or final victory. Only a native defeat
ends play. The repick countdown and a retained board result cannot end the episode.

The CLI accepts `--mode pool_survival_endless --loadout agent --evaluation-flag-cap 20`.
This positive even cap defaults to 20 for Endless in the CLI. With Python use
`Budgets(evaluation_flag_cap=20, ...)` to request this stop. The Runner counts decisions,
model attempts, executed ticks and elapsed time across the whole episode. At the first
actionable chooser with the requested native flag count, it stops before asking the agent
to repick. The [protocol](PROTOCOL_SPEC.md#pool-survival-endless) describes the boundary.
The cap is recorded in the episode budgets and never sent as a game rule.

- Observation `pool-endless-v1` inherits the Hard preview, terrain features, residues,
  facing, space and combat states. `redeye_gargantuar` starts with 6,000 body HP and
  shares the giant's smash and throw phases. Thrown Imps are separate entities.
- A `bungee` has a grid target (`row`, `target_col`) and native `altitude_px`.
  Its phases include `bungee_diving`, `bungee_diving_screaming`, `bungee_at_bottom`,
  `bungee_grabbing`, `bungee_rising` and `bungee_hit_ouchy`. The generation-qualified
  `target_plant_id` is null unless the native handle identifies a live held plant.
  An aim can miss, and a hold can end before the next observation.
- Each plant records `type_layer`, nullable `occupied_layer`, `bungee_state` and
  boolean `working`. A grabbed plant normally still occupies its layer. A rising
  plant retains its ID but releases its layer. Both stop working. A new occupant can
  share the old coordinates. Count output and economy using the working gate, which
  also excludes sleeping and squished entities. Idle shooters remain eligible.
  When lifting a Cattail under Pumpkin the engine supplies a Lily Pad automatically.
- `Board::GetCurrentPlantCost` supplies current packet and candidate prices and governs
  planting. For accelerated upgrade prices the native count includes every non-dead plant
  of that type, even a stopped or detached one. Counts for pricing and activity can differ.
- `pool-endless-rules-v1` and `pool-endless-layers-v1` extend the existing compact
  input. The plant tuple retains its nullable occupancy element and appends
  `id,type_layer,bungee_state,working`. Bungees append `target_col,target_plant_id,altitude_px`
  after the Hard zombie fields. Shovel entries use
  `[choice,seed,row,col,type_layer,occupied_layer,plant_id]`. Use the full legal list
  even if an offered target has left the occupancy grid.

### Optional stage planning in Endless

[Task 021](../reports/TASK_021_STAGE_PLANNING_MEMORY.md) adds `--stage-plan` to
`scripts/ai/evaluate.py`. It requires `--backend codex --agent llm --mode pool_survival_endless
--loadout agent --catalog full49`, the baseline prompt and zero retries. Omitting it keeps
the existing independent requests without controller memory. The older `--plan` option
remains separate. Each decision starts a fresh isolated CLI session in either mode.

- `StageMemory.observe` takes a copy of the current chooser preview from the public
  observation before the model replies. Its source includes episode, stage, tick and
  revision. It expires on a stage change. A null preview means unknown. An explicit
  empty list means no types were shown. The controller never fills gaps from waves.
- `prior_plan` carries only the last confirmed intention and its source stage. It can
  refer to a future deck. During a handoff the next chooser gets that intention and
  the **new** preview. It must supply an updated plan with its own ordered ten cards.
  A wait, entry animation or stage change does not itself replace the intention.
- At most four strings of 300 characters each are sent alongside current public state
  and all legal actions. A goal has no effect on placement, legality or budgets. Each
  response supplies exactly one decision. No separate planning call occurs.
- Reset drops the preview, pending update and committed intention even when a new
  worker reuses an episode ID. An evaluation flag cap ends the run at the chooser
  before asking for more cards. Trace and review files are output only.

See [the model and log contract](PROTOCOL_SPEC.md#stage-planning-in-the-python-controller).

### Optional formation review

For the full49 Codex Endless run above, add `--formation-review` alongside
`--stage-plan`. It works with the existing `--experience` option. Each chooser,
including the first one after a restore, gets the [formation guide](FORMATION_REVIEW_GUIDE.md),
a compact supplement to the 49 plant descriptions and [last-stage facts](PROTOCOL_SPEC.md#formation-review).
The controller freezes both texts at startup. Combat requests, action lists and
plan confirmation follow the existing path. Omit the option to keep legacy inputs.
The guide asks for a comparison within the existing four fields. Neither the comparison
nor the feedback adds a model call or a prescribed layout.

Edit the guide and bump its method version for a new method. Maintain the common
mechanics text and its version separately in [formation_review.py](../../scripts/ai/formation_review.py).
Keep readers for recorded versions. Historical reconstruction uses the archived texts.
For an isolated offline example see [Task 032](../reports/TASK_032_FORMATION_REVIEW.md).

#### Sources for pool-space-v1

These anchors cover the day pool. All ranges use game coordinates. Eligibility,
row filters, body overlap, target motion, animation and terrain still matter.
These notes describe checks, without predicting DPS, impacts or exact readiness.

| Comparison | Native sources and scope |
| --- | --- |
| Space, layers, upgrades | [Board.cpp](../../src/Lawn/Board.cpp) `GetPlantsOnLawn`, `CanPlantAt`, `IsValidCobCannonSpotHelper`, `IsValidCobCannonSpot` and `MouseDownWithPlant`. [Plant.cpp](../../src/Lawn/Plant.cpp) `IsUpgradableTo`, `IsNocturnal`, `IsFlying` and `PlantInitialize`. Check the base, main, armor and overlay separately. One cannon consumes two horizontal Kernel-pults, with matching flower-pot status and neither cell armored. |
| Setup and recovery time | `Plant::PlantInitialize`, `UpdateShooting` and `UpdateCobCannon`. The mine starts with a 1,500 counter. Cannon arming starts at 500 and rearming at 3,000. Animation completion gates readiness. Consult the actual available actions. |
| Local, row and ranged effects | `Plant::GetPlantAttackRect`, `FindTargetZombie`, `DoRowAreaDamage`, `FindSquashTarget`, `StarFruitFire` and `UpdateMagnetShroom`. Offsets start at plant origin. Puff/Sea and Fume use widths 230 and 340 from x+60. Gloom starts at x−80 with width 240 across its own and adjacent rows. Metal acquisition tests rectangle overlap with a radius of 270 or 320 for eating targets within two rows. |
| Impacts and terrain | `Plant::DoSpecial`, `KillAllPlantsNearDoom`, `Board::KillAllZombiesInRadius` and [Projectile.cpp](../../src/Lawn/Projectile.cpp) `IsZombieHitBySplash` and cob impact. Fire pea splash checks the same row, melon splash also the adjacent rows. Cherry and cob use radius 115 with row difference ≤1, Doom 250 with difference ≤3. |
| Protection | `Board::FindUmbrellaPlant` and [LawnCommon.cpp](../../src/Lawn/LawnCommon.cpp) `GridInRange` include diagonals within one cell. [Zombie.cpp](../../src/Lawn/Zombie.cpp) `BungeeLanding` checks the target tile. The basketball path in `Projectile.cpp` checks the plant's origin column and row. |
| Quotes and working counts | `Board::PlantUsesAcceleratedPricing`, `GetCurrentPlantCost`, `CountPlantByType` and `Plant::GetCost`. Endless upgrades add 50 for each same-type non-dead entity. [AIAdventure.cpp](../../src/Lawn/AIAdventure.cpp) `Selection`, `Observe`, `PlantRejection` and `TryPlant` supply current quotes, legality and receipts. `working` excludes asleep, waking, transforming, grabbed and off-ground entities. Never derive a price from this count. |

### Optional action experience

For a Codex evaluation, add `--experience scripts/ai/experiences/task026-v1.json`
to select [one historical summary](../reports/TASK_027_ACTION_EXPERIENCE.md). This switch
works independently of `--stage-plan`. The controller validates and reads the selected
file once before preflight. All requests in that run, including repicks, receive the
same text as optional advice. Omit the option for the original requests. There is
no automatic selection, accumulation, execution or checkpoint import of experience.
Use `--trajectory` to retain the configuration and requests for [offline checks](PROTOCOL_SPEC.md#action-experience).

### Endless stage checkpoints

Opt in with `--checkpoint-dir logs/<experiment>/checkpoints` and a new
`--trajectory`. Use one episode and the Codex full49 Endless `--stage-plan`
combination above. With neither checkpoint option the ordinary reset and play
path remains unchanged. On each confirmed return to the chooser the Runner
saves **before** the cumulative flag cap check. Initial selection, combat and
intermediate transition states are ineligible. The controller never requests a
model decision to save, resume or verify the handoff.

Use `--resume-checkpoint logs/<experiment>/checkpoints/<id>` in a new worker.
Specify `--max-calls`, `--max-decisions`, `--max-ticks`, `--max-seconds`
and the **cumulative** `--evaluation-flag-cap` explicitly. Add `--checkpoint-dir`
to save further handoffs. Use a separate trace for each branch. Deduct the
source segment's actual episode totals from any shared limits. Runner time
starts after the handshake, covers reset or load, steps and publication, and
ends before worker close. The restored absolute tick includes prior play.
The new tick budget charges only the subsequent executed ticks.

Only load trusted, unchanged local files under the checkout's ignored `logs/`
tree, which is denied to model sessions. The directory name is the SHA-256 of
canonical `manifest.json`. It binds the binary digest, build, platform, architecture,
engineering marker, fixture, protocol, stage-plan versions, source identity, flags,
tick, revision and file hashes. Integrity checks detect damage but do not authenticate
external files. The asset installation must remain the same. No assets or human
profiles travel with the checkpoint.

* `boundary.v4` uses the native board serializer. `handoff.cbor` adds the chooser
  counters, cutscene, AI deck, controller-facing identity and full engine random
  stream. Only session copies are passed to the engine. UI reconstruction does
  not advance simulation. Audio playback and wall-clock rendering can still
  differ, so a repeatable starting state offers no guarantee of identical future play.
* The four required files must be regular files, never symlinks. Only the named
  files are read and only the two native files are copied to the worker. Other
  files such as `.DS_Store` are ignored. A damaged or unreadable `controller.json`
  fails validation even if no plan is needed. Its complete observation must
  match the loaded chooser exactly after episode ID remapping.
* Missing or unusable optional intent is cleared with a warning. Valid confirmed
  intent from a previous or current stage is retained. Unconfirmed steps or
  pending proposals still block saving. The current chooser supplies the public
  preview. Replacing a stale cache is recorded separately. Only a matching model
  call establishes delivery. The import record leaves the source receipt intact.
* Publication uses a verified sibling staging directory and atomic rename. A
  failure ends the attempt. Source files remain independent of the new worker.
  Logs and review snapshots alone cannot be loaded, including Tasks 019–021.

Use `python3 scripts/ai/read_trajectory.py BRANCH.jsonl --source SOURCE.jsonl`
to verify the link offline. See the [protocol](PROTOCOL_SPEC.md#controller-only-endless-checkpoints)
and [Task 022 report](../reports/TASK_022_STAGE_CHECKPOINTS.md) for the exact run commands.

### Implemented Adventure episodes

| Fixture | Integer level | Playable rows | Starting sun | Waves | Reset tutorial | Reward |
|---|---:|---|---:|---:|---|---|
| `adventure_smoke` | 1 | 2 | 150 | 4 | `level_1_pick_up_peashooter` | Seed packet |
| `adventure_multi_lane` | 4 | 0–4 | 50 | 10 | `off` | Shovel |
| `adventure_pool` | 21 | 0–5, water in 2–3 | 50 | 10 | `off` | Seed packet (Squash) |

Adventure reset accepts exactly `mode` equal to `adventure`, `fixture` and its matching integer `level`. Missing, extra or mismatched fields, including any `seed` value (even null), fail before discarding the current episode. The worker keeps its isolated AI Session identity. It calls `PlayerInfo::Reset`, sets the requested profile level, clears the per-player tutorial latch via `BoardInitForPlayer` and creates a new Board through `PreNewGame(GAMEMODE_ADVENTURE, false)`. It never loads a human profile or resumes a saved game.

The independent menu opening movie is skipped. The native level intro and tutorial remain enabled. After every complete `LawnApp::UpdateFrames` tick, reset checks for `SCENE_PLAYING`, the requested level and its reset tutorial state, an unpaused Board and no dialogs. It stops at the first such boundary, with a hard limit of 3,000 ticks. Failures after mutation are fatal `ENGINE_ERROR` and retire the worker. Success returns a new connection-scoped episode ID, revision 0, seed null, and a tick count that includes the intro. It does not set the phase, sun or card cost manually.

Of the five displayed rows and nine columns, only row 2 (zero-based) has grass in first-time 1-1. Other rows are `blocked` based on native row and square types. A fresh 1-1 Board has 150 sun and an active 100-sun Peashooter packet. The first purchase leaves 50 sun. Uncollected sky sun falls, rests and disappears without increasing either balance or pending sun. Explicit pickups first increase pending sun. Native affordability includes that amount, so the second plant can be purchased before the second token reaches the bank.

First-time 1-4 has five grass rows, nine columns, five mowers and four native slots. Peashooter and Sunflower are active initially. Cherry Bomb and Wall-nut start cooling. With 50 sun only the Sunflower can be purchased. The level has no seed chooser or usable shovel. The native later sunflower reminder can appear from wave five if fewer than three Sunflowers remain and the packet is available. Spawning does not require two tutorial plants here.

First-time 3-1 uses an empty purchase history and six native slots. The AI reset confirms Dave's dialogue through the cutscene, picks unlocked seeds in order and submits the chooser after their animations. The fixture supplies slots 0–5 as `peashooter`, `sunflower`, `cherry_bomb`, `wall_nut`, `lily_pad`, `repeater`. No agent chooses cards. The controller sees Playing with 36 legal grass Sunflower targets and 18 water Lily Pad targets. The episode metadata records `fixture_setup` with first-Adventure status, the fixed ordered deck, fixture selection and no purchases.

[`AIAdventure::Observe`](../../src/Lawn/AIAdventure.cpp) exports live plants, four-layer occupancy from `Board::GetPlantsOnLawn`, on-board zombies, packets, sun, mowers and wave progress. The combat list excludes street previews and dead objects. Peas run through native updates. The v1 observation has no projectile array. Unsupported entity types, uncleared card cursors and inconsistent native results are fatal `ENGINE_ERROR` conditions.

The implemented Adventure phases are `playing`, `finishing`, `won` and `lost`. The native level reward marks entry into Finishing. Collecting the shovel reward does not enable a shovel action. The controller may wait or explicitly collect remaining sun. The worker acknowledges the landed reward only after all ordinary sun has expired or reached the bank. This avoids the automatic sweep in [`Board::FadeOutLevel`](../../src/Lawn/Board.cpp). The fade and native profile settlement run on the isolated profile. At level completion the worker snapshots the Board before disposal and suppresses the award screen and next level. Defeat is latched on the complete tick reporting `BOARDRESULT_LOST` and `SCENE_ZOMBIES_WON`.

The final snapshot survives Board teardown. It preserves the last tick's entities, including any uncollected sun on defeat. Terminal observe returns that snapshot, legal queries return no actions, and step returns `WRONG_STATE`. A valid reset clears the latch and starts a new supported episode. An interrupted or failed worker supplies no synthetic outcome.

Repeated `observe` and `get_legal_actions` read the frozen state without ticking or incrementing revision. Waiting pumps bounded SDL events and repaints. AI mode blocks gameplay input and focus-triggered pauses, disables vertical sync, and permits commanded Widget updates while minimized. Normal mode retains its existing focus, timing, input and vertical-sync behavior.

## Independent retrospectives

Use [the retrospective guide](RETROSPECTIVE_GUIDE.md) as the single source of the analysis method.
From the repository root, prepare an **offline** request for a range of confirmed steps in a
single full49 Pool Survival episode. Both endpoints are inclusive, starting at step 1.

```sh
python3 -B scripts/ai/retrospective.py logs/task025/game.jsonl --steps 591 610
```

The controller validates the trajectory, includes the opening observation, confirmed actions,
plan changes and successive observations, and includes the stop reason only when the range
reaches the last confirmed step. Detailed entity records can be large. Check the printed input
size in bytes and choose a suitable window before authorizing a request. No automatic splitting
or truncation occurs.

For a stage-planned run, use `--overview` in place of
`--steps`. The offline request includes the experience text if loaded, the actual stop
reason, stage summaries, confirmed selections and their plans, and a timeline of planting,
shoveling and cannon actions. Repeat `--window FIRST LAST` to add detailed observations for
selected intervals. Each window starts from its own complete observation. For example,
`--overview --window 67 68 --window 97 98` expands four steps in the Task028 trajectory.

For a continuous full49 branch, give the first trajectory as the source and list the
remaining trajectories in order after `--chain`. The reader checks each continuation
against its parent's final chooser tick and checkpoint receipt. Steps are local to
each run. The compact request keeps working lineups with HP, confirmed selections
and their plans, stage finances, construction, shovel and cannon receipts, and losses.
An optional `--facts` text file can supply local observations and corrections. Label
any quotations separately from observations. This example prepares input offline.

```sh
python3 -B scripts/ai/retrospective.py logs/task034/game.jsonl \
  --chain logs/task035-retry/game.jsonl logs/task036/game.jsonl --facts logs/task037/facts.txt
```

**Only for a separately authorized review**, add `--send --timeout 120` to the command for
the chosen trajectory and range. This prepares a fresh input and makes at most one isolated
Codex request, with zero application retries. The timeout in seconds includes local preflight.
Neither mode starts the game or feeds the answer into a policy. Each invocation prints a new
directory under `logs/retrospectives/`. Use `--out logs/<new-directory>` to name it explicitly.

The controller reads the current guide once. `request.json` records its path, version, byte length
and SHA-256 alongside the scope and request hashes. The first `method_bytes` bytes of `input.txt`
are the complete, unchanged guide. The transport schema in `schema.json` wraps free prose in
`review`. A live run records the attempt and result separately, preserving the first visible
message in `first_response.json` if received and the confirmed text in `first_review.txt`.

To prepare a separate **offline** distillation, point the same entry at an archived review
directory. The optional facts file supplies corrections and evidence limits.

```sh
python3 -B scripts/ai/retrospective.py logs/task026 --distill task026-v1 --facts logs/task027/facts.txt
python3 -B scripts/ai/retrospective.py logs/task028/review --distill task028-v2 --prior-experience scripts/ai/experiences/task026-v1.json --facts logs/task029/facts.txt
```

To merge one previous version, pass its project file with `--prior-experience` during
distillation. The controller checks the digest and sends the previous text alongside
the review and any corrections. The request archive records the prior path, version and
hashes separately from the review source. The resulting game file keeps the original
schema. Each decision receives only its selected experience text.

This checks the archived text against the first response and its receipt. Only an explicitly
requested `--send` makes a fresh call. A confirmed response also produces `experience.json`
with the unedited text, provenance and hashes. Use a new version for a new artifact.
Generating a file never enables it for play.

To change the method, edit only the guide, increment the number in its unique
`方法版本` line and briefly explain why in its change log. The next preparation reads that revision.
Keep archived inputs unchanged. Guide versions are independent of game prompts, stage plans,
engine builds and checkpoint formats. Run the offline checks with
`cd scripts/ai && python3 -B -m unittest test_retrospective`.

## Lifecycle

| State | Entry and exit |
|---|---|
| Initializing | Opt-in launch validates isolation before any profile or registry access. Initialize SDL, resources, and the game systems. Finish loading at a safe main-thread boundary. The initial `hello` response is held until Ready or a startup error. |
| Ready | Resources and an isolated player context exist. No episode or observation exists. Accept `reset` to start a level. |
| Resetting | Validate the requested mode, level, and fixture before discarding the old episode. Start a fresh Board through the normal level initialization and advance the intro as needed. Return at an actionable Seed selection or Playing boundary. Reset can also replace a nonterminal or terminal episode. Limit automatic intro advancement to 3,000 ticks. If the expected boundary cannot be reached, respond with a fatal engine error instead of hanging or skipping game logic. |
| Seed selection and starting | Initial selection or a survival repick. Accept a complete ordered loadout. Commit through chooser rules and continue the intro on subsequent ticks. Submission enters `starting`. Only wait is legal until Playing. |
| Playing | Apply one supported action and advance the simulation. Return control when a decision boundary is reached or the tick budget is exhausted. |
| Survival stage transition | Enter `stage_transition` when the existing nonfinal round-end sequence starts. Further steps drive the countdown and either a fixed repick or a stop at `seed_selection`. The stage index can advance before play resumes. Return to Playing with stop reason `stage_started`. Keep the same episode and Board. Preserve plants, sun, and any carried cooldowns according to engine rules. |
| Finishing | Final Adventure or finite survival award/fade sequence. Wait drives the remaining updates. In AI mode acknowledge only the game-generated level-ending reward through the original collection path, after it is ready to collect. No general auto-collection. |
| Won / Lost | A final-level win completes at the application’s terminal transition. A loss latches when the engine marks defeat, before loss UI can recycle the Board. Latch the final snapshot and score before teardown or replacement. Terminal observations remain readable. Reset or close can follow. |
| Shutting down | `close`, stdin EOF, or a window close ends the session. Stop accepting new work, finish cleanup on the game thread, release SDL, and exit. |
| Error | Recoverable request errors leave state intact. If engine initialization, reset after mutation, or a tick fails unexpectedly, retire the process. The client starts a new process and episode. |

Health, scoring, and termination are separate concepts. In survival, a round can set `mLevelComplete` or `BOARDRESULT_WON` and still require a repick. Use `Board::IsFinalSurvivalStage()` plus the application transition to distinguish a final win. Use `Board::GetSurvivalFlagsCompleted()` for the current and latched survival score, including loss in the middle of a stage. An interrupted run is a client-side truncation and earns no invented win or loss. Adventure v1 treats a single level as an episode. [Board progress and stage rules](../../src/Lawn/Board.cpp#L5027) · [LawnApp::CheckForGameEnd](../../src/LawnApp.cpp#L1402)

### Profile and resource ownership

Python creates a private, unique, empty writable session directory. All Adventure and Survival fixtures are constructed in memory by the engine. Future fixtures must also be AI-owned. Resolve canonical paths before launch and again in the environment startup path. Require an explicitly prepared session save directory and a distinct resource root. Reject missing paths, unsafe symlink traversal in the writable tree, or overlap with the resource tree or human saves. Install the save root before framework registry and profile reads. Never implicitly fall back to the user's save location or import a human profile. Treat resources as read-only and keep profile data, autosaves, settings, and any other writes under the session root. Check platform preferences and shutdown paths as part of implementation.

Fixture IDs name configured AI profiles and their unlocks. They cannot resolve arbitrary paths from JSON. Start each ordinary reset from the same selected fixture state, including profile ID and progress, with no carried-over records or resumable saves. Reset must restore the fixture through controlled profile reinitialization in the session root. A failed restoration retires the worker. Delete only the launcher-owned session directory after process exit. The first Adventure fixture targets first-time Adventure 1-1 with its original tutorial, 150 initial sun and a 100-sun Peashooter, and the first survival fixture unlocks Pool Normal and a usable seed lineup. Select paths in the launcher, with no environment fallback to a human profile. Engine path hooks already exist as `-resdir` and `-savedir`; isolation across all write paths remains an acceptance gate. [Directory options](../../src/SexyAppFramework/SexyAppBase.cpp#L3161) · [Initialization](../../src/SexyAppFramework/SexyAppBase.cpp#L3281) · [Profile load/save](../../src/Lawn/System/PlayerInfo.cpp#L217)

## Observations

Every snapshot is taken on the main thread. Fields below are required. Arrays can be empty. Nullable fields use JSON null. Object keys are stable and categorical values are protocol strings, independent of engine enum ordinals. Use stable mappings to the engine types and deterministic array ordering (row-major for cells, slot order for packets, ID order for entities). Numbers are finite. Integers are exact within the interoperable JSON range.

- Grid coordinates use zero-based `row` and `col`, top to bottom and left to right. `terrain[row][col]` and `occupancy[row][col]` cover displayed lawn dimensions, including blocked tutorial rows. Terrain alone is not a complete legal-action test. A multi-cell plant can appear in several occupancy cells under the same ID. Its plant record gives the anchor cell.
- `x_px` and `y_px` are logical board pixels in the engine's unscaled coordinates, positive right and down, with the origin at the logical board's top left. These are entity positions, can be fractional or off-board, and do not include window scaling or screen shake.
- For these flat boards, `board.geometry` contains integer `left_px=40`, `top_px=80`, `cell_width_px=80` and `cell_height_px` of 100 (day) or 85 (pool). Planting uses the native top-left plus half the pitch in each axis, rounded down to integer pixels, then checks both planting inverses.
- Zombie `x_px,y_px` retain the native sprite position. `body_x_px` is the horizontal midpoint of `Zombie::GetZombieRect()`. `body_col = (body_x_px - left_px) / cell_width_px - 0.5` is continuous and unclipped. Column centers have integer coordinates, their boundaries are half-integers. Use the native `row` for lane membership. Smaller column centers lie ahead of a left-moving zombie's center. Shooters fire right. This comparison describes positions only. Damage and bite tests use other native geometry.
- Entity IDs are opaque strings scoped to an episode and entity kind. Use the native DataArray slot and generation. Sky and plant sun IDs also include their birth tick derived from tick and coin age, so generation wrap cannot alias a previous sun. Reading a snapshot allocates no new identity. An episode ID plus a revision binds a request to a snapshot. Revision starts at zero on reset and increments once per successful step.

| Field | Type and meaning |
|---|---|
| `episode_id`, `revision`, `mode`, `phase`, `tick` | String, nonnegative integer, mode string, phase string, nonnegative integer. Implemented phases are `seed_selection`, `starting`, `playing`, `stage_transition`, `finishing`, `won`, `lost`. Tick is completed application updates since Board initialization, including reset-driven intro updates. |
| `adventure_level`, `survival_stage` | Nullable integers. One-based Adventure level and zero-based survival stage respectively. |
| `tutorial` | Initial `level_1_pick_up_peashooter` changes through transient `level_1_plant_peashooter` during commit to `level_1_refresh_peashooter`. With an active affordable packet, the prompt returns to pickup. The second plant sets `level_1_completed` and releases native wave spawning in 1-1. In 1-4 and 3-1 the initial state is `off`. The reminder uses `more_sun_pick_up_sunflower`, transient `more_sun_plant_sunflower`, `more_sun_refresh_sunflower` and `more_sun_completed`. |
| `board` | `rows`, `cols` positive integers, `geometry` as above, `terrain` matrix of strings (`grass`, `water`, `roof`, `blocked`), and `occupancy` matrix of objects with nullable entity IDs `base`, `main`, `armor`, `overlay` corresponding to under-plant, normal, pumpkin and flying layers. `features` exports ice and ladders in Hard and Endless and is empty in the other modes. |
| `sun` | `balance`, `pending` integers in sun units. `balance` can be negative during in-flight spending because the engine checks balance plus pending, then debits balance. |
| `plants` | Array of `{id,type,imitates,row,col,hp,state,asleep}`. 1-1 exports `peashooter`, null imitates, integer HP, boolean sleep and the same ID in the main layer. State is `shooting` during a positive shooting counter and `idle` otherwise. 1-4 adds `sunflower` (idle or flashing), `cherry_bomb` (arming) and `wall_nut` (idle, cracked or heavily_cracked). 3-1 adds `lily_pad` (initially `invulnerable`, then `idle`) and `repeater` (idle or shooting). A pad occupies `base`, a separate supported plant occupies `main`. The model gets one tuple per plant with its actual occupancy layer. Dead plants disappear from both representations. |
| `zombies` | Array of `{id,type,row,x_px,y_px,body_x_px,body_col,water,state,health}`. 1-1 exports type `normal`. 1-4 and 3-1 also support `conehead` and `flag`. Water status is `dry`, `entering`, `in_pool` or `leaving` independently of combat state. State is `rising` (emerging from water), `walking`, `eating`, `headless` (lost its head), `dying`, `burned`, `mowered` or `entering_house`. Health contains native integer `body`, `helmet`, `shield` and `flying` values. Zero body health can precede removal. A mower victim may retain positive body health during its death animation. |
| `seed_packets` | Array of `{slot,seed,imitates,cost_sun,cooldown_ticks,active}`. Slot is a zero-based integer. An actionable chooser reports an empty array. Cooldown is remaining integer update ticks to become active for a cooling packet, zero when no timer is running. For the standard inactive/refreshing path, use `max(0, mRefreshTime - mRefreshCounter + 1)` because the engine activates on strict greater-than. `active` reflects card state, while affordability and target rules come from the action query. |
| `collectible_sun` | Array of currently collectible `{id,x_px,y_px,value_sun}`. 1-4 and 3-1 also supply `source` equal to `plant` or `sky` from native coin motion. Both use the same pickup action. Full sun values are integers. In-flight sun is included only in the aggregate pending balance. |
| `mowers` | Array of `{id,row,x_px,y_px,type,state}`. State distinguishes `rolling_in`, `available`, `running`, and `spent`; Task 004 exports visible, nondead lawn mowers with type `lawn`. IDs use the native DataArray slot generation and the episode ID and are sorted lexicographically. A running mower disappears from the array when the engine removes it. On 3-1 ordinary water-row mowers sink on entering the pool. There is no cleaner purchase. Surviving mowers can also disappear during native win settlement. No historical entry is retained. |
| `wave` | `spawned` and `total` are nonnegative integers for the current stage or level. `flags_completed` is the engine's cumulative completed flag count in survival and null in Adventure. `target_flags` is 10 on Hard and null on Endless. |
| `terminal` | `done` boolean and `outcome` null, `won`, or `lost`. |
| `seed_selection` | Null outside an actionable chooser. Otherwise `count:10`, `ordered:true`, `distinct:true`, `imitater` (true for full49), `previous` (ordered stable strings), `candidates` (cost, availability and recharge by seed), `enemy_preview` (nullable type array on Hard, Endless and full49 Normal, null elsewhere). |

Player-visible scope includes present lawn state and current seed information. Omit preview-only/off-board setup zombies and hide entities that the current game visibility rules conceal. Current HP and cooldown are structured gameplay information by design. Future spawn lists, countdowns that predict hidden events, RNG state, engine counters used only for diagnosis, and profile paths are excluded from v1 responses. Privileged diagnostics, if later required, belong in a separately enabled developer channel outside benchmark observations and training traces.

## Actions and legality

While playing, return `wait` first, then every legal `plant` in ascending slot, row and column order, then each `collect_sun` in ID order. Full49 inserts `fire_cob` groups by cannon ID, row and column. Pool Survival appends legal `shovel` choices in lexicographic target ID order. Selection is null. Query and commit call the same read-only `PlantRejection` before pickup. It checks index bounds, refresh and activity, `SeedPacket::CanPickUp` (including native cost and pending funds) and `Board::CanPlantAt` on the active board. A commit converts the target to a native logical cell center, verifies the inverse mapping, and calls `SeedPacket::MouseDown` then `Board::MouseDownWithPlant` once. This preserves deactivation, tutorial transitions, purchase, creation, `WasPlanted`, refresh and cursor cleanup. Any unexpected failure from pickup onward is fatal.

`CollectibleSuns` builds one ID-ordered view for observation, legal actions and commit using [`Coin::MouseHitTest`](../../src/Lawn/Coin.cpp) on each live sun. Only a matching token receives `Coin::MouseDown`. The token leaves the list immediately, contributes to pending during flight, and credits the balance through `ScoreCoin`. Subsequent requests cannot collect it again.

| Action | Fields and validation |
|---|---|
| `wait` | No extra fields. Advances simulation in Playing, Starting, Stage transition or Finishing. Seed selection requires a loadout to progress. |
| `plant` | `slot,row,col` integers. Requires an enabled packet, a playable cell, engine affordability, and the engine's terrain, occupancy, upgrade, Imitater, and mode restrictions. Commit through the original purchase, replacement, planting and packet-use rules. |
| `collect_sun` | `id` for one currently collectible sun. Selects by ID among active visible sun objects, independent of overlap with other targets. Reuse original pickup and in-flight credit timing. |
| `fire_cob` | Full49 Playing only. `target_id` selects one ready cannon. `row,col` select a grid centre. The engine aims and fires during the step. See [timing](PROTOCOL_SPEC.md#full-plant-actions). |
| `shovel` | One nonempty string `target_id` from the current legal list. Pool Survival playing only. No cost or refund. |
| `select_seeds` | Ordered `seeds` array of `{seed,imitates}` and `accept_warnings` boolean. Validate full length, availability, distinct supported identities, copy target rules and chooser warnings before committing. An unaccepted warning returns a recoverable error with stable warning identifiers. Confirming a warning only permits selections that the original chooser would accept after confirmation. Carry over cooldowns via chooser rules. |

Query legal actions at a stable revision without changing state. Share validation between query and commit. For seed selection the query gives the candidate set and loadout constraints, avoiding enumeration of all combinations. Validate the complete action against the expected episode and revision before making any change, including cursor, tutorial, balances, upgrades, collection, cooldowns, RNG use and tick count. A rejected action makes no partial mutation and advances zero ticks. An unexpected failure after commit invalidates the session. [Planting and tools](../../src/Lawn/Board.cpp#L3603) · [Card checks](../../src/Lawn/SeedPacket.cpp#L689) · [Chooser confirmation](../../src/Lawn/Widget/SeedChooserScreen.cpp#L610)

### Targeted shovel

[AIAdventure](../../src/Lawn/AIAdventure.cpp) uses `ShovelAvailable` and `ShovelTargets`
for both fixed and agent loadouts. The worker first needs a stable episode. It excludes
repick countdowns and intros, settlement, terminal snapshots, hidden tools, paused or
blocked interaction. `Board::CanInteractWithBoardButtons` checks the native button state.
A normal cursor is required at a decision boundary. Only a current `playing` Survival
observation can report `shovel_available:true`. This does not guarantee any legal target.

The read-only plant branch of [Board](../../src/Lawn/Board.cpp) uses the same digging
priority with a normal or held shovel cursor in this mode. Probe logical offsets (40,40)
from the plant origin for mains and pads, (40,70) for Pumpkin's outer ring and
(40,10) for Coffee Bean's flying hit circle. Removing a flying plant leaves the ladder intact.
`MouseHitTestPlant` and `ToolHitTestHelper` must resolve that exact entity. This avoids
coin pickup and excludes hidden pads. All live plants are considered regardless of deck.
At commit, `PickUpTool` is followed by a second identity check with the shovel held and
one `MouseDownWithTool` call. Native statistics, [Plant::Die](../../src/Lawn/Plant.cpp),
ladder removal, cursor cleanup and Cattail's replacement pad are preserved. Unexpected
changes after pickup are fatal. The [confirmation event](PROTOCOL_SPEC.md#shovel-in-pool-survival)
records direct effects before any updates. Planting again uses fresh legality, sun and cooldown checks.

The compact adapter adds `pool-shovel-v1` to current Survival requests. Shovel entries are
`[choice,seed,row,col,layer]` in the original appended order. The controller resolves the
choice to the matching action and ID. The default `n_ticks_range` is 100–1000. With targets,
`shovel_n_ticks_range` is 1–1000 and the model schema covers the union. Codex checks the
first shovel index and the agent checks the selected action type before execution.
One tick allows a prompt next decision. Other durations are honored within normal boundaries.
No automatic replacement, policy handoff or zero-tick action is provided.

## Exact tick contract

Reset and step share [`LawnApp::UpdateAITick`](../../src/LawnApp.cpp). Each tick pumps window events, runs the full application update, processes safe deletions and checks Board identity and one Board update. Drawing can be batched. A step stops on first entry into Finishing, a terminal phase or a stage transition, and on re-entry into Playing. Otherwise it consumes the full budget. Tick increases by actual updates, revision by one and `events` records accepted chooser warnings, native shovel effects, supported planting receipts and cannon commands or cancellations. Phase, stop reason, stage and flag count identify each boundary. The initial reset intro is accounted separately. The 3,000 tick guard for each transition or settlement spans requests and provides no extra ticks.

1. When waiting for Python, pump platform events and repaint the last state as needed. Stop wall-clock simulation, catch-up, and fractional updates. Do not use `Board::Pause` as the idle mechanism. During AI mode consume human gameplay input, pause shortcuts and debug shortcuts without applying them. Handle quit and window lifecycle events on the main thread. Idle focus and drawing must not alter simulation state.
2. At a stable boundary, validate the action and `n_ticks`; commit once before the first tick. `n_ticks` requests 1 to 1000 application updates. A state change due to `select_seeds` starts the intro immediately, and the same request can advance it. An invalid request advances zero ticks.
3. Each executed tick follows one normal `LawnApp::UpdateFrames` iteration, including application counter, Board and effect deletion queues, superclass Widget and system updates, Board/cutscene/effect/gameplay updates in existing order, music, and `CheckForGameEnd`. Preserve transition data before Board teardown. One tick nominally represents 10 ms of engine time. SDL rendering can happen between ticks or batches, without adding simulation updates. Bypass user speed toggles in this mode.
4. Stop after the update that reaches an actionable chooser, returns to Playing from an intro, first enters a stage transition or final finishing sequence, or latches a terminal outcome. If a lifecycle event and budget exhaustion coincide, the event takes priority. Return requested and executed ticks, stop reason, snapshot, and the events array. Terminal steps are rejected.
5. Minimized windows suppress drawing. Commanded AI ticks still run Widget updates. Task 005 verified tick and cooldown behavior with SDL minimization on macOS ARM64 in a temporary instrumented build. Honor SDL quit between requests or at tick boundaries. Retire the process on quit, including during an in-flight request, and let Python mark the rollout truncated. Never leave a half-applied action available for retry.

Full application updates and repeatable tick accounting are part of the design. Cross-run determinism is an empirical requirement for future benchmark qualification. [Application update loop](../../src/LawnApp.cpp#L1557) · [Minimization guard](../../src/SexyAppFramework/SexyAppBase.cpp#L1588) · [Board update](../../src/Lawn/Board.cpp#L5711)
