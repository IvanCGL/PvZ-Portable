# Task 001 — PvZ-Portable 游戏引擎架构分析

分析基线为 PvZ-Portable v0.3.1，分支 `ai-dev`，提交 `c2dfd82b1dfca4ae0cb6c9d967d818020baf3685`。目标平台为 macOS Apple Silicon，使用 CMake、Ninja 与 vcpkg Manifest Mode。分析时读取了现有构建缓存，确认构建配置为 `Release`、`PVZ_DEBUG=OFF`。以下源码链接相对于本报告。

- **Confirmed** 已通过源码确认。
- **Inferred** 根据源码提出的可行性判断或设计。
- **Unknown** 需要运行或进一步审计才能确认。

**Inferred** 建议在现有游戏进程内接入 C++ 环境适配层，在主线程按请求推进完整引擎 tick，通过子进程标准输入输出与 Python 通信。首版保留 SDL、资源加载、动画和原有规则。先验证泳池生存普通模式的种植、收阳光、终局与多阶段换卡，再接入 10 Flags 和泳池无尽。已有固定步长、局中存档和 Demo 回放。确定性续跑、无窗口运行与训练用 Checkpoint Pool 需要验证。

## A. 总体架构与生命周期

| 环节 | Confirmed |
|---|---|
| 入口与初始化 | `main()` 设置资源提取回调，创建全局 `gLawnApp`，执行 `SetArgs → Init → Start`。`LawnApp::Init` 解析参数，进入框架初始化，加载资源清单与 Init 资源组，读取玩家档案并建立标题界面。`LoadingThreadProc` 加载游戏系统，`LoadingCompleted` 切到主菜单。[src/main.cpp](../../src/main.cpp#L37) · [src/LawnApp.cpp](../../src/LawnApp.cpp#L1154) · [加载线程](../../src/LawnApp.cpp#L1641) |
| 主循环 | `LawnApp::Start → SexyAppBase::Start`。整数更新经 `Process → DoUpdateFrames → LawnApp::UpdateFrames → SexyApp::UpdateFrames / SexyAppBase::UpdateFrames → WidgetManager::UpdateFrame → Board::Update`。应用层先处理 Board 和特效删除队列，更新后执行音乐与 `CheckForGameEnd`。[框架调度](../../src/SexyAppFramework/SexyAppBase.cpp#L2374) · [框架更新](../../src/SexyAppFramework/SexyAppBase.cpp#L1588) · [应用更新](../../src/LawnApp.cpp#L1557) |
| 开局 | `LawnApp::PreNewGame` 设置模式，可先执行 `TryLoadGame`。新局经 `NewGame → MakeNewBoard → Board::InitLevel` 初始化背景、波次、阳光等。进入 `SCENE_LEVEL_INTRO` 后显示选卡界面。随后 `CutScene::Update → LawnApp::StartPlaying → Board::StartLevel`，进入 `SCENE_PLAYING`。[LawnApp.cpp](../../src/LawnApp.cpp#L343) · [Board.cpp](../../src/Lawn/Board.cpp#L1341) · [CutScene.cpp](../../src/Lawn/CutScene.cpp#L1360) |
| 每 tick | `Board::Update` 推进过场、光标、特效和教程，并按暂停、时间停止及场景判断后续更新。`UpdateGame → UpdateGameObjects` 依次更新植物、僵尸、投射物、掉落物、小推车、光标和卡槽，随后推进刷阳光、刷怪、冰道与进度。外层继续推进挑战和关尾逻辑。暂停时仍执行部分过场、光标与挑战代码。[对象更新](../../src/Lawn/Board.cpp#L4971) · [Board 更新](../../src/Lawn/Board.cpp#L5649) |
| 渲染与逻辑 | 框架有独立的 `DrawDirtyStuff` 和 `Redraw`，Board 更新会 `MarkDirty()`。模拟依赖部分表现系统的更新，僵尸行为可由 `Reanimation::ShouldTriggerTimedEvent` 驱动，`Board::UpdateZombieSpawning` 的大波次音效分支也读取音乐状态。[绘制](../../src/SexyAppFramework/SexyAppBase.cpp#L1656) · [僵尸动画事件](../../src/Lawn/Zombie.cpp#L9197) · [刷波次](../../src/Lawn/Board.cpp#L5253) |
| 胜利、失败与换卡 | `Zombie::TrySpawnLevelAward` 检查波次、剩余敌人和模式条件，设置 `BOARDRESULT_WON` 并生成奖励或开始阶段收尾。奖励收取可触发 `FadeOutLevel`，`UpdateLevelEndSequence` 设置 `mLevelComplete`，`CheckForGameEnd` 更新档案并切关。生存非最终阶段递增 `mSurvivalStage`，在同一 Board 上执行 `InitSurvivalStage`，重新生成波次、清空卡槽并进入换卡。失败经 `Zombie::CheckForBoardEdge → Board::ZombiesWon` 触发。[奖励](../../src/Lawn/Zombie.cpp#L7144) · [关尾](../../src/Lawn/Board.cpp#L1695) · [切关](../../src/LawnApp.cpp#L1402) · [换卡](../../src/Lawn/Board.cpp#L1267) · [失败](../../src/Lawn/Board.cpp#L5067) |
| 暂停与重开 | `DoPauseDialog`、`ModalOpen` 调用 `Board::Pause(true)`。`ModalClose` 或 `KillDialog` 在没有其他暂停原因时恢复。暂停可能触发存档。重开经 `FinishRestartConfirmDialog → PreNewGame(mode, false)`，删除该模式的当前及旧格式局中存档并重建 Board。[暂停](../../src/LawnApp.cpp#L668) · [恢复](../../src/LawnApp.cpp#L1089) · [Board::Pause](../../src/Lawn/Board.cpp#L4666) · [重开](../../src/LawnApp.cpp#L998) |

**Confirmed** 泳池生存对应 `GAMEMODE_SURVIVAL_NORMAL_STAGE_3`、`GAMEMODE_SURVIVAL_HARD_STAGE_3`、`GAMEMODE_SURVIVAL_ENDLESS_STAGE_3`，均映射到 `BACKGROUND_3_POOL`。生存每旗 10 波。普通每阶段 10 波，5 旗结束。困难每阶段 20 波，10 旗结束。无尽每阶段 20 波，无最终阶段。`mLevelComplete` 也在生存的阶段完成时置位，判定 episode 终局需要结合模式和阶段。 [背景映射](../../src/Lawn/Board.cpp#L950) · [每旗波数](../../src/Lawn/Board.cpp#L538) · [最终阶段](../../src/Lawn/Board.cpp#L5157) · [每阶段波数](../../src/Lawn/Board.cpp#L9412)

## B. 状态存储与读取

表中状态均为 **Confirmed**。**Inferred** 在 C++ tick 边界复制结构化观测，Python 侧只接收值和带代数的实体 ID。

| 状态 | 存储及访问 |
|---|---|
| 模式、场景、关卡 | `LawnApp::mGameMode`、`mGameScene`、`mBoardResult`。冒险的 `Board::mLevel` 来自 `PlayerInfo::mLevel`，其余模式初始化为 0。生存背景和阶段另读 `Board::mBackground`、`Challenge::mSurvivalStage`。[LawnApp.h](../../src/LawnApp.h#L89) · [Board::InitLevel](../../src/Lawn/Board.cpp#L1341) |
| 阳光 | `Board::mSunMoney` 是账面值。`CountSunBeingCollected()` 统计收取途中的阳光，`CanTakeSunMoney()` 使用两者之和。阳光对象在 `mCoins`，读取 `Coin::IsSun()`、`GetSunValue()`、`mDead`、`mIsBeingCollected`。[Board.cpp](../../src/Lawn/Board.cpp#L8503) · [Coin.cpp](../../src/Lawn/Coin.cpp#L426) |
| 草坪与地形 | `Board::mGridSquareType[x][y]`、`mGridItems`，结合 `IsPoolSquare`、`StageHas6Rows`、`GetGridItemAt`。同格多层植物由 `GetPlantsOnLawn` 或带 `PlantPriority` 的 `GetTopPlantAt` 读取。炮占用右侧格。[Board.h](../../src/Lawn/Board.h#L131) · [植物叠层](../../src/Lawn/Board.cpp#L2157) · [炮占位](../../src/Lawn/Board.cpp#L2312) |
| 植物 | `Board::mPlants` 为 `DataArray<Plant>`。读取 `mSeedType`、`mImitaterType`、`mPlantCol`、基类 `mRow`、`mPlantHealth`、`mState`、`mIsAsleep`、`mDead`。删除队列随后回收槽位。[Plant.h](../../src/Lawn/Plant.h#L176) · [GameObject.h](../../src/Lawn/GameObject.h#L47) · [删除队列](../../src/Lawn/Board.cpp#L8565) |
| 僵尸 | `Board::mZombies`。读取 `mZombieType`、`mRow`、`mPosX/mPosY`、`mZombiePhase`、`mFromWave` 及死亡状态。血量分 `mBodyHealth`、`mHelmHealth`、`mShieldHealth`、`mFlyingHealth`，适合分别导出。[Zombie.h](../../src/Lawn/Zombie.h#L93) · [血量字段](../../src/Lawn/Zombie.h#L135) |
| 卡槽、价格与冷却 | `Board::mSeedBank` 包含 `mNumPackets`、`mSeedPackets`。卡片有 `mPacketType/mImitaterType`、`mActive/mRefreshing`、`mRefreshCounter/mRefreshTime`。`GetCurrentPlantCost()` 取现价，无尽中升级植物每有一株同类在场加 50 阳光。`SeedPacket::WasPlanted()` 启动刷新或消费传送带卡。[SeedPacket.h](../../src/Lawn/SeedPacket.h#L34) · [WasPlanted](../../src/Lawn/SeedPacket.cpp#L875) · [现价](../../src/Lawn/Board.cpp#L9441) |
| 波次、旗数、进度 | `mCurrentWave`、`mTotalSpawnedWaves`、`mNumWaves`、`mZombiesInWave`、`mZombieCountDown` 位于 Board，`mProgressMeterWidth` 用于界面。`GetSurvivalFlagsCompleted()` 累计之前阶段并处理旗波刚派出、尚未进入收尾的情形。`SurvivalSaveScore()` 写历史最高纪录。单局评分直接取完成旗数。[Board.h](../../src/Lawn/Board.h#L164) · [旗数](../../src/Lawn/Board.cpp#L5027) · [进度 UI](../../src/Lawn/Board.cpp#L5437) |
| 小推车 | `Board::mLawnMowers` 的 `mRow`、`mMowerType`、`mMowerState`、`mPosX/mPosY`、`mDead`。已有 `FindLawnMowerInRow` 和 `CountUntriggerLawnMowers`。[LawnMower.h](../../src/Lawn/LawnMower.h#L43) · [按行读取](../../src/Lawn/Board.cpp#L9505) · [计数](../../src/Lawn/Board.cpp#L319) |
| 胜负与阶段 | 联合读取 `mGameScene`、`mBoardResult`、`mLevelAwardSpawned`、`mLevelComplete`、`mNextSurvivalStageCounter` 和 `IsFinalSurvivalStage()`。常规失败由有头僵尸越过类型对应的左边界触发。[边界检查](../../src/Lawn/Zombie.cpp#L4545) · [ZombiesWon](../../src/Lawn/Board.cpp#L5067) · [CheckForGameEnd](../../src/LawnApp.cpp#L1402) |

## C. 操作调用链与合法性

**Confirmed** 桌面 SDL 输入由默认平台 `Input.cpp` 交给 `WidgetManager::MouseDown/MouseUp`，再分发给 Board 或选卡控件。`Board::MouseDown` 处理时间停止、命中测试、挑战模式拦截、当前光标及目标对象。直接调用下层对象方法时需要处理原有调用方保证的前置条件。[平台输入](../../src/SexyAppFramework/platform/default/Input.cpp#L693) · [Board 分发](../../src/Lawn/Board.cpp#L4381)

| 动作 | Confirmed 调用链 | Inferred 接入方式 |
|---|---|---|
| 战斗选卡与种植 | `Board::MouseDown → SeedPacket::MouseDown` 拿起卡片，写入 `CursorObject`。落点经 `Board::MouseDownWithPlant → CanPlantAt → TakeSunMoney → 替换升级材料或受损植物 → AddPlant → SeedPacket::WasPlanted`。`SeedPacket::CanPickUp` 查询场景、暂停、卡片激活、费用及购买前置条件。[SeedPacket](../../src/Lawn/SeedPacket.cpp#L689) · [种植](../../src/Lawn/Board.cpp#L3603) | 按卡槽与格子提交一次动作，共享完整事务校验。落点检查或单独调用 `AddPlant` 只覆盖部分事务。保留升级替换、传送带消费、模仿者及冷却。 |
| 收阳光 | `Board::MouseDown → Coin::MouseDown → Collect → UpdateCollected → ScoreCoin → Board::AddSunMoney`。拾取与入账各有时点，在途阳光可支付。[拾取](../../src/Lawn/Coin.cpp#L1386) · [在途更新](../../src/Lawn/Coin.cpp#L608) · [入账](../../src/Lawn/Coin.cpp#L436) | 用 Coin ID 解析存活且未收取的阳光，走原收取入口。评估协议应明确按 ID 拾取是否允许选择被遮挡或难以点击的目标。 |
| 铲除 | `PickUpTool → MouseDownWithTool → ToolHitTest → Plant::Die`。同时增加铲除计数、推进教程。铲除受南瓜保护的香蒲时会补睡莲。[命中](../../src/Lawn/Board.cpp#L3970) · [铲除](../../src/Lawn/Board.cpp#L4000) | 复用工具的目标优先级和提交路径。若使用植物 ID，检查其是否符合当前铲子目标规则。 |
| 开局与阶段换卡 | `SeedChooserScreen::MouseDown → ClickedSeedInChooser/ClickedSeedInBank`，确认经 `OnStartButton → CloseSeedChooser`，过场再推进开局。确认包含阵容警告和升级卡搭配检查。[选卡输入](../../src/Lawn/Widget/SeedChooserScreen.cpp#L977) · [确认检查](../../src/Lawn/Widget/SeedChooserScreen.cpp#L610) · [提交](../../src/Lawn/Widget/SeedChooserScreen.cpp#L1089) | 显式处理档案解锁、槽位、卡片组合和警告确认。最初用通过正常选择规则的固定阵容。 |
| 玉米加农炮 | `Plant::MouseDown` 在 `STATE_COBCANNON_READY` 时进入瞄准，记录炮 ID 并设 30 tick 防误触窗口。`Board::MouseDownCobcannonFire` 检查点击和距离门槛，调用 `Plant::CobCannonFire`。后者断言就绪并启动发射状态、计数器与动画。[瞄准](../../src/Lawn/Plant.cpp#L4185) · [目标校验](../../src/Lawn/Board.cpp#L3582) · [发射](../../src/Lawn/Plant.cpp#L4461) | 首版保留选炮和发射两动作。若合并，明确瞄准延迟计入 tick 的方式。其他主动技能逐项追踪。 |
| 暂停与恢复 | 对话框路径使用 `Board::Pause(bool)`，同步音效和音乐，暂停可能写盘。[对话框](../../src/LawnApp.cpp#L1089) · [暂停实现](../../src/Lawn/Board.cpp#L4666) | 等待 Python 输入时停止调度 tick。只有模拟玩家暂停菜单时才走游戏暂停入口。 |

**Inferred** 可以绕过 OS 鼠标事件，直接进入合法动作逻辑。建议 UI 和环境命令共用校验与提交方法，`get_legal_actions()` 查询并由 `step()` 在提交时复核。泳池生存先行，随后覆盖冒险教程、传送带、奖励拾取及特殊关卡。

## D. 模拟、时间控制与并行

| 能力 | 判断与证据 |
|---|---|
| 内部步长及真实时间 | **Confirmed** `SexyAppBase::mFrameTime = 10` ms，标称 100 个整数更新每秒。`Process` 根据墙钟、VSync、更新倍率和积压调度整数更新，另有分数更新和绘制路径。阳光、波次和卡片规则主要以 tick 计数器推进。[默认步长](../../src/SexyAppFramework/SexyAppBase.cpp#L218) · [调度](../../src/SexyAppFramework/SexyAppBase.cpp#L2374) · [游戏更新](../../src/Lawn/Board.cpp#L5649) |
| 加速与减速 | **Confirmed** `LawnApp::UpdateFrames` 快进时执行 20 次更新，慢放时每 4 次外层更新执行 1 次。`Board` 的 6/7 调试键依赖调试配置，现有构建关闭该配置。已有开关未提供执行指定 tick、返回观测或在决策边界停止的接口。[LawnApp.cpp](../../src/LawnApp.cpp#L1557) · [调试键](../../src/Lawn/Board.cpp#L8076) · [CMakeLists.txt](../../CMakeLists.txt#L119) |
| `step(n_ticks)` | **Inferred，高可行** 资源就绪后抽取正常应用更新的一次迭代，保留删除队列、Widget、动画、音乐状态及 `CheckForGameEnd` 的更新顺序。以应用整数更新为 tick，同时返回实际执行数与 `mMainCounter` 增量，区分战斗时间与过场。单独调用 `Board::UpdateGame()` 会跳过全套更新的其他环节。**Unknown** 固定 seed 和动作能否逐 tick 得到相同状态。[应用更新](../../src/LawnApp.cpp#L1557) · [Board 更新](../../src/Lawn/Board.cpp#L5649) |
| Headless | **Confirmed** `SexyAppBase::Init` 调用 `MakeWindow()`，默认平台创建 SDL 窗口。最小化时框架跳过 Widget 更新。**Inferred** 先保留初始化并验证减少或跳过呈现。真正无窗口需要替换视频和输入初始化，保留模拟所需资源、动画和音频状态接口。**Unknown** Apple Silicon 下隐藏窗口、不呈现或无显示环境的行为等价性和吞吐。[最小化分支](../../src/SexyAppFramework/SexyAppBase.cpp#L1588) · [初始化](../../src/SexyAppFramework/SexyAppBase.cpp#L3319) · [SDL 窗口](../../src/SexyAppFramework/platform/default/Window.cpp#L65) |
| 多实例 | **Confirmed** 存在全局 `gLawnApp`、`gSexyAppBase`、`gMTRand` 和快慢速状态，框架接受 `-savedir` 和 `-resdir`，应用有单实例标志。**Inferred** 一 worker 一进程，使用独立档案目录，可共享只读资源。**Unknown** 当前构建是否触发单实例限制，多窗口、音频与图形上下文的并发上限。[入口](../../src/main.cpp#L45) · [框架全局](../../src/SexyAppFramework/SexyAppBase.cpp#L89) · [全局 RNG](../../src/SexyAppFramework/Common.cpp#L37) · [目录](../../src/SexyAppFramework/SexyAppBase.cpp#L3161) · [单实例标志](../../src/LawnApp.cpp#L1154) |

## E. 存档、回放与确定性

- **Confirmed 局中存档。** `Board::SaveGame/LoadGame → LawnSaveGame/LawnLoadGame`。V4 是带版本、长度与 CRC 的 TLV，保存 Board 字段、植物、僵尸、投射物、掉落物、小推车、格物、动画和特效相关数据、光标、卡槽、Challenge 与 Music。对象数组保存空闲链、ID 和 `mNextKey`。`FixBoardAfterLoad` 修复对象指针，加载设置 `SCENE_PLAYING`，Board 再加载背景、清理更新积压并更新图层。旧格式有独立读取路径。`TryLoadGame` 按模式和玩家 ID 选择文件并进入继续对话框。[数组序列化](../../src/Lawn/System/SaveGame.cpp#L1404) · [修复](../../src/Lawn/System/SaveGame.cpp#L2056) · [读写](../../src/Lawn/System/SaveGame.cpp#L2731) · [Board 恢复](../../src/Lawn/Board.cpp#L379) · [TryLoadGame](../../src/LawnApp.cpp#L388)
- **Confirmed 随机数来源。** `Sexy::Rand/SRand` 使用全局 `MTRand`，普通初始化以 `SDL_GetTicks()` 播种。`LawnApp::mAppRandSeed` 在普通会话来自 `time(nullptr)`。Board 另存 `mBoardRandSeed`，`GetLevelRandSeed()` 混入玩家 ID、关卡或生存阶段等上下文，供局部 `MTRand` 使用。粒子代码另用 C 库 `srand/rand`。`MTRand::Serialize()` 与字符串恢复方法可作为保存当前 MT 状态的基础。[全局 RNG](../../src/SexyAppFramework/Common.cpp#L37) · [MT 恢复](../../src/SexyAppFramework/misc/MTRand.cpp#L89) · [MT 导出](../../src/SexyAppFramework/misc/MTRand.cpp#L196) · [框架播种](../../src/SexyAppFramework/SexyAppBase.cpp#L3293) · [应用播种](../../src/LawnApp.cpp#L139) · [关卡种子](../../src/Lawn/Board.cpp#L788) · [粒子 RNG](../../src/PvzpLib/PvzpParticle.cpp#L556)
- **Confirmed Demo 录制与回放。** 框架接受 `-record` 和 `-play` 等参数。`ReadDemoBuffer` 恢复 `mRandSeed`，Demo 会话中的 `LawnApp::Init` 使用该种子初始化应用种子。`ProcessDemo` 按更新计数分派命令。还有文件读取同步、加载完成时序和版本差异提示。**Unknown** 长局回放稳定性和环境 API 动作是否能进入当前 Demo 命令流。[读取 Demo](../../src/SexyAppFramework/SexyAppBase.cpp#L436) · [处理 Demo](../../src/SexyAppFramework/SexyAppBase.cpp#L1912) · [参数](../../src/SexyAppFramework/SexyAppBase.cpp#L3056) · [应用种子](../../src/LawnApp.cpp#L1173)
- **Confirmed 快照缺口与副作用。** V4 保存 `mBoardRandSeed`，写入路径未保存全局 MT 流当前位置，也未覆盖完整的应用、档案和过场状态，加载强制切到 `SCENE_PLAYING`。`TryToSaveGame` 可能暂停音乐、更新分数，或在关尾进入 `CompleteEndLevelSequenceForSaving()`。生存换卡前会自动存档。现有路径提供局中恢复，无法据此保证完整局面的任意时点确定性续跑。[Board 字段](../../src/Lawn/System/SaveGame.cpp#L1664) · [V4 恢复](../../src/Lawn/System/SaveGame.cpp#L2218) · [自动保存](../../src/Lawn/Board.cpp#L334) · [关尾](../../src/Lawn/Board.cpp#L1695)
- **Inferred Checkpoint Pool。** 以 V4 为底层，仅从稳定战斗边界收录首批 checkpoint。封装构建和资源版本、模式、档案基线、实际 RNG 状态、应用 tick 及验证中发现的附加状态。加载到上下文匹配的新 Board，逐步比较保存后原分支与恢复分支，覆盖阳光入账、下一波、炮击、换卡。**Unknown** 完整字段清单、粒子 C RNG 对玩法的影响、跨进程和跨版本一致性。无尽后期的快照需通过上述比较后再进入训练池。

## F. 最小侵入集成设计

**Inferred** 建议在 `src/Lawn/` 新增会话适配层，例如 `src/Lawn/AIEnvironment.*`，由 `LawnApp` 持有并绑定当前 Board 生命周期。应用层提供整数 tick 驱动、场景事件和档案隔离。Board、SeedPacket、Coin、Plant 与 SeedChooser 继续承担各自规则。在 `src/main.cpp` 和 `LawnApp` 添加显式环境模式，沿用现有 macOS CMake 应用目标。[入口](../../src/main.cpp#L37) · [Board 生命周期](../../src/LawnApp.cpp#L357) · [整数更新](../../src/LawnApp.cpp#L1557) · [CMake 目标](../../CMakeLists.txt#L151)

| 接口 | Inferred 推荐契约 |
|---|---|
| `reset()` | 指定模式、种子和档案基线，冒险关卡由档案上下文提供。调用引擎新局流程，返回选卡或可操作战斗状态。使用独立档案目录隔离 `PreNewGame`、`KillBoard`、暂停自动存档与破纪录写盘。 |
| `observe()` | 返回场景、tick、棋盘、实体、阳光与卡槽、波次、完成旗数和阶段事件。区分胜利候选、阶段收尾、换卡与终局。在 Board 销毁或改写前保留必要结果。 |
| `step()` | 主线程校验并提交动作，再推进指定 tick。终局或待选阵容等决策边界提前返回实际 tick 数。提供 `wait` 动作。 |
| `get_legal_actions()` | 与提交共用规则，按阶段返回卡槽与格子组合、可拾阳光 ID、可铲目标、就绪炮和可选阵容。提交时再复核实体 ID、场景与资源。 |
| `save_checkpoint()` / `load_checkpoint()` | 先开放已验证的战斗边界，复用 V4 并补齐会话状态。恢复流程失败时保留可用会话或能恢复的状态。以逐步状态比较作为进入训练池的验收条件。 |

**Inferred 通信方式。** 首版每个 worker 运行一个 C++ 子进程，通过 stdin/stdout 传带协议版本和请求 ID 的 JSON Lines，日志走 stderr。游戏主线程执行协议命令，Python 管理进程、批量调度和策略调用。一套协议可接 LLM、RL 或混合策略。若实测序列化成为瓶颈，可增加批量动作或二进制消息。进程内 `pybind11` 需先解决共享全局状态、SDL 生命周期及线程所有权。

### 已有能力与新增能力

| 已有（Confirmed） | 待新增或验证（Inferred / Unknown） |
|---|---|
| 程序生命周期、整数更新、对象状态与原版动作校验 | 显式环境模式、确定 tick 调度、结构化观测、共享动作适配层及终止事件 |
| 冒险、普通/困难生存及泳池无尽，阶段换卡与存活旗数统计 | 可配置阵容、隔离档案、单局评估协议及跨阶段执行 |
| V4 局中存档、Demo 录制回放、可序列化 MT 对象 | RNG 注入与全局流恢复、环境动作日志、checkpoint 封装与恢复对比 |
| SDL 桌面运行、资源与存档目录参数 | 少绘制或无窗口的等价性验证、并行进程调度和吞吐测量 |

### 推荐 MVP 顺序

1. **固定档案与时间驱动。** 独立评估档案、正常合法阵容、泳池普通生存。保留 SDL 和完整应用更新，提供观测、`wait`、阶段事件和终局捕获。
2. **验证原版规则一致性。** 接种植、收阳光、铲除和动作查询。对比 UI 与内部动作提交后阳光、实体、冷却和教程状态，覆盖在途支付、叠层铲除、动态价格与非法动作。
3. **打通阶段和评分。** 接首轮选卡、阶段换卡和炮击。跑通泳池 5 Flags、10 Flags、无尽，以 `GetSurvivalFlagsCompleted()` 记录单局成绩。冒险补齐教程、关尾奖励与档案关卡推进。
4. **验证可复现性，再开放 checkpoint。** 固定构建、资源、档案、seed 与动作日志，先比较冷启动，再比较存档分支和恢复分支，覆盖选卡边界与长局。区分观测一致和完整模拟一致的验收范围。
5. **测试吞吐并扩展并行。** 对比有窗口、少绘制、跳过呈现与多 worker 的吞吐和状态差异，据此决定是否拆除窗口初始化或改进通信。

## 原始分析的 Git 检查与验证范围

**Confirmed** 分析开始和结束均位于 `ai-dev`、基线 `c2dfd82`，本地上游跟踪状态为 `+0 / -0`。两次工作区与暂存区差异均为空，未报告非忽略的未跟踪文件。原始分析只读取源码、Git 状态与既有 CMake 缓存。**Unknown** 未启动游戏、运行回放或执行存档往返实验。运行时确定性、无窗口等价性和并行吞吐仍待验证。
