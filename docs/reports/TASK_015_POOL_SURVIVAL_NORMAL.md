# Task 015　泳池生存普通模式

**工程验收通过。唯一一次 Codex 实战在阶段 4 取得原生 `won`，5/5 旗，
443 次调用、443 次有效响应和 443 个已确认 step。** 零重试，未重开。
首旗交接的 20 株里，17 个原始实体留到终局，其余 3 株双发射手均已升级。
这是一局固定卡组记录，不能估计稳定胜率、自动组卡能力或无尽表现。

## 实战前冻结的配置

起点为 ai-dev `6810e41adff03d8ec0a5292883f229f8e2c4281f`。模式为原生
`GAMEMODE_SURVIVAL_NORMAL_STAGE_3`，目标五旗。仅为隔离 AI 生存档案设置一次已完成冒险、
生存已解锁，挑战记录从零开始。可用池为 40 种冒险植物、8 种商店升级植物和模仿者。
购入九个植物项目及四次卡槽扩展，其他购买为零，包括泳池清洁车、钉耙和坚果包扎术。
不修改冒险档案。首选及每次重选由 fixture 按下表固定，模型只在已选卡组上决策。

| 零基槽 | 卡片 | 用途或前置 |
|---|---|---|
| 0 | Peashooter 豌豆射手 | 低成本单行输出 |
| 1 | Sunflower 向日葵 | 持续经济 |
| 2 | Cherry Bomb 樱桃炸弹 | 局部应急清场 |
| 3 | Wall-nut 坚果 | 低成本阻挡 |
| 4 | Lily Pad 荷叶 | 水上种植底座、香蒲前置 |
| 5 | Repeater 双发射手 | 水陆持续输出、机枪射手前置 |
| 6 | Cattail 香蒲 | 升级空荷叶，跨行输出和对空 |
| 7 | Gatling Pea 机枪射手 | 升级双发射手，增加单格火力 |
| 8 | Tall-nut 高坚果 | 阻挡跳跃 |
| 9 | Jalapeno 火爆辣椒 | 整行应急清场 |

选卡时已考虑完整可用池。保留低价基础输出和两种应急范围，升级卡均能在这套卡组内完成前置。
`Challenge::InitZombieWavesSurvival` 对普通模式随机候选的上限为潜水僵尸，卡组有对空能力，
本场不以遭遇气球僵尸为验收条件。无自主选卡或铲除。

冻结顺序为离线检查、一次冒险 3-1 短回归、至多两次生存 Rule 工程验证（第二次只处理未决问题）。
只有真实跨阶段且承接和继续行动验证通过，才发起一次 Codex 实战。禁止额外探测或重开。

## 档案、动作与原生边界

- [AIProcess.cpp](../../src/Lawn/AIProcess.cpp) 只接受 v1 中的
  `{"mode":"pool_survival_normal","fixture":"pool_survival_fixed_10"}` 这一种生存 reset。
  [LawnApp::ResetAIEpisode](../../src/LawnApp.cpp) 先清空临时档案。
  [PlayerInfo::Reset](../../src/Lawn/System/PlayerInfo.cpp) 把冒险进度置回 1、购买和挑战记录清零。
  生存分支设 `mFinishedAdventure=1` 和 `mHasUnlockedSurvivalMode=true`，将
  `STORE_ITEM_PLANT_GATLINGPEA` 至 `STORE_ITEM_PLANT_IMITATER` 各设为 1，
  `STORE_ITEM_PACKET_UPGRADE=4`。九项依次为机枪射手、双子向日葵、忧郁蘑菇、香蒲、冰瓜、
  吸金磁、地刺王、玉米加农炮、模仿者。逐一检查 `HasSeedType` 的 49 个结果。
  `GetSeedsAvailable` 及 [Board::GetNumSeedsInBank](../../src/Lawn/Board.cpp) 计算实际卡槽数。
  模仿者可用但不在本卡组。未给生存积分或手动调节阳光，`PreNewGame(mode,false)` 不查找续关。
- [AIAdventure::AdvancePoolIntro](../../src/Lawn/AIAdventure.cpp) 按选卡器允许的顺序调用
  `ClickedSeedInChooser`，等待每张卡动画结束，复核槽序后调用 `OnStartButton`。
  [SeedChooserScreen](../../src/Lawn/Widget/SeedChooserScreen.cpp) 每次重选前按植物保存刷新状态，
  `CloseSeedChooser` 恢复对应卡的刷新计数。卡槽原生暂空期间观测按固定顺序显示选卡器持有的
  冷却，标记不可用。选择不由模型控制。合法性仍由 `SeedPacket::CanPickUp` 和
  `Board::CanPlantAt` 判定，`MouseDownWithPlant` 完成扣费和替换。香蒲取代空荷叶，
  机枪射手取代双发射手，升级后使用新实体 ID。未修改植物、僵尸或商店的原生实现。
- `survival_stage` 为 0–4，`wave.spawned` 是本阶段已生成波数。
  `Board::GetNumWavesPerSurvivalStage` 与 `GetNumWavesPerFlag` 在此均为 10。
  `wave.flags_completed` 直接读取 `GetSurvivalFlagsCompleted`。旗帜波已出但尚未开始下阶段倒数
  或最终淡出时，原生计算先减去这一波。中间阶段即使仍有敌人，倒数开始时也可能已经计旗。
- [Zombie::TrySpawnLevelAward](../../src/Lawn/Zombie.cpp) 在中间阶段也可能写入
  `BOARDRESULT_WON`。另一路由 `Board::UpdateZombieSpawning` 在阶段末倒数到零时进入
  `FadeOutLevel`。两者均通过 `mNextSurvivalStageCounter` 识别过场。
  `LawnApp::CheckForGameEnd` 在非末阶段继续原生分支，递增 `mSurvivalStage`，
  调用同一 Board 的 `InitSurvivalStage`。阶段原生存档只写入会话目录。
  `AIAdventure::Advance` 每 tick 核对 Board 地址，`UpdateAITick` 验证完整应用更新。
- 进入过场返回 `stage_transition`。剩余倒数期间如有可收阳光，仍由控制器主动收取。
  选卡时只有等待。阶段编号可能先变，复战首 tick 返回 `stage_started` 和 `playing`。
  每次 step 增加一次 revision。过场/结算每段各有 3,000 ticks 守卫，分多次 step 也累计。
  预算内没到边界则返回 `budget`。没有额外推进，查询和模型思考不执行逻辑 tick。
- 第五阶段真实奖杯出现才进入 `finishing`。等待在途或未点击阳光结清或消失，
  点击落地奖杯，经原生淡出和结算，要求 `IsFinalSurvivalStage()`、`mLevelComplete`
  和五旗才锁存 `won`。原生 `Board::ZombiesWon` 进入失败场景后锁存 `lost`。
  终局保留快照再释放 Board。超时或技术问题不写入游戏胜负。

## 工程验证

已有 macOS ARM64、CMake/Ninja、vcpkg 配置编译通过。游戏自报
`0.3.1-19-g6810e41adff0`，包含本轮工作区改动。真实对局前 46 项离线测试通过，
含 [test_survival.py](../../scripts/ai/test_survival.py) 的档案隔离、分层编码、旗帜波、
中间与最终结算、预算裁剪和通信异常检查。离线构造的边界只作契约验证。

| 真实进程 | 用量与结果 | 证据 |
|---|---|---|
| 冒险 3-1 Rule，1/1 | 初始化 1,242，77 步，5,000 执行 ticks，Runner 1.125 秒，端到端 2.729 秒 | 六卡、空购买，5 种植、9 收集、63 等待。按预定 tick 上限中断，未评通关 |
| 普通生存 Rule，1/2 | 初始化 1,088，1,550 步，99,660 执行 ticks，Runner 7.219 秒，端到端 8.448 秒 | 守住 4 旗，阶段 4 生成 2/10 波，原生 lost。已满足工程门槛，未启动第二次 |

两次均零模型调用。生存开局 50+0 阳光，六辆普通小推车。槽 0–9 的实际价格依次为
`100 50 150 50 25 200 225 250 125 125`，开局剩余冷却为
`0 0 3500 2000 0 0 3500 3500 2000 3500`。卡片原生计数在刷新计数严格大于刷新时间时完成。
[SeedPacket::SetPacketType](../../src/Lawn/SeedPacket.cpp) 的初始冷却与使用后的刷新不同。

### Rule 的四次真实转换

同一 run `809dfb4be8d64062bcaa93569741e65c`，episode `ep1`。下表从进入过场到重新
Playing，tick 含初始入场。金额为账面加在途。冷却只列非零项，槽号从 0 开始。
每次都由两个已确认的 step 推进 1,000 + 531 ticks，合计 6,124，已计入上表。
每次前后均为同序十卡，波次从 10/10 变为 0/10，已守旗数不回退。

| 阶段 | 旗 | tick | 阳光 | 植物 | 非零冷却变化 | 留存小推车行 |
|---|---:|---|---|---|---|---|
| 0→1 | 1 | 26831→28362 | 25+0→25+0 | 29→29 | 槽 4 余 239→0 | 0–5 |
| 1→2 | 2 | 44635→46166 | 225+0→225+0 | 41→41 | 槽 3 余 222→0 | 0–5 |
| 2→3 | 3 | 67044→68575 | 100+25→125+0 | 41→41 | 全 0 | 0、2、3、4、5 |
| 3→4 | 4 | 95430→96961 | 25+0→25+0 | 25→23 | 槽 0、3、4 余 76、153、558→0、0、58 | 0、2、3 |

首轮 step 434 之前已生成第十波，仍是 0 旗。再走 30 ticks 才计 1 旗。
revision 434→436 时 29 株的 ID、层、行列、类型、HP 均一致。其中 (2,0) 的荷叶和
豌豆射手分别在 base、main，(2,3) 荷叶仍为 248 HP，(5,4) 坚果仍为 2460 HP。
step 437 在 (3,4) 合法种下荷叶，至 step 447 新阶段已生成一波、在场三只僵尸。

前三次转换的植物身份和 HP 全部一致。第四次进入过场时还有吃植物的僵尸。
倒数期间 (0,3) 射手和 (2,2) 荷叶消失，(1,2) 同一射手由 300 降到 244 HP。
`Board::UpdateGameObjects` 在倒数期间仍运行，`RemoveZombiesForRepick` 不清空全部敌人。
换卡中间点荷叶冷却余 59，复战余 58。消耗的小推车没有恢复。第三次的 25 在途到账，
可支付总额仍为 125。Rule 共实际升级三次机枪射手，step 1072 的 (1,4) 由双发射手替换，
225+25 支付 250 后变成 −25+25，执行一 tick 后冷却余 5,000。

## Codex 正式实战

一次新建的隔离进程，run `63bc87bc7978405c90cfc36ce3172c17`。
[CodexCLI](../../scripts/ai/pvz_ai/codex_cli.py) 逐次检查 CLI 0.177.4 和 ChatGPT 登录，
请求 `gpt-6.2-sol`、low。未切换 API 计费。温度和生成上限沿用 CLI，无法独立确认服务端内部设置。
沿用 Task 014 的 `adventure-spatial-v4` 基线、`lawn-layers-v2` 编码。
[生存规则段](../../scripts/ai/pvz_ai/llm_prompt.py) 替换冒险关卡介绍，增加模式、阶段、五旗、
自动换卡和新增卡片功能事实。原始完整合法动作按原序编号，单次最多观察到 215 项。
每次独立会话，禁止项目读取、历史及工具操作。无计划、额外问答、预热、后备 Agent 或人工游戏输入。

| 预算或结果 | 实测 | 上限 |
|---|---:|---:|
| 真实 Codex episode | 1 | 1 |
| 生成尝试 / 有效响应 | 443 / 443 | 1,000 次尝试 |
| 决策 / 已确认 step | 443 / 443 | 1,000 次决策 |
| 执行 ticks | 84,784 | 180,000 |
| Runner 墙钟秒 | 1,783.479 | 7,200 |
| 最慢调用秒 | 8.868 | 90 或剩余时间，取较小值 |
| 应用重试、错误、中断 | 均为 0 | 无重试或重开 |

[Runner](../../scripts/ai/pvz_ai/runner.py) 从 hello 后、reset 前计时，包含模型调用、环境交互及
日志写入，截止终局，不含进程启动和最终关闭。Evaluation 从开始运行到清理完毕
**1,784.715 秒**（约 29 分 45 秒），进程返回 0。本次命令使用临时 `caffeinate -i`。
轨迹无可见的中断、超时或会话复用，没有服务端内部重试数据。

调用累计 1,770.335 秒，均值 3.996 秒，中位 3.686 秒。CLI 报告输入 5,604,459、
输出 14,586 tokens，其中缓存输入 141,312、推理输出 5,495 为对应分项。
未单列的 `total_tokens` 保持 null。不估算价格。独立读取器核对了动作、事件边界、
实体层和 tick/revision 链。汇总器又从每次公开状态、合法列表及实际剩余调用数重建输入，
443 条一致，会话摘要互异。两种检查均未重新调用模型。

### 五阶段账目

过场耗时归入刚守住的阶段，直至 `stage_started`，含自动十卡重选。
第一行墙钟含 reset，tick 只计 step。第四次复战后的阶段 4 包括最终领奖。
每行调用、有效响应、决策、确认步数相同。阳光和阵容为复战首 tick 或获胜快照。

| 阶段 | 旗 | 调用 | 执行 ticks | 其中过场或结算 | 墙钟秒 | 阳光起→止 | 收集 / 种植 / 等待 | 交接或终局阵容 |
|---|---:|---:|---:|---:|---:|---|---|---|
| 0 | 1 | 121 | 22,610 | 1,531 | 493.884 | 50→125 | 93 / 23 / 5 | 向日葵 10、豌豆 4、双发 3、香蒲 3 |
| 1 | 2 | 85 | 15,994 | 1,531 | 345.084 | 125→250 | 72 / 12 / 1 | 向日葵 10、豌豆 4、双发 4、香蒲 6、机枪 1、高坚果 1、荷叶 1 |
| 2 | 3 | 94 | 15,856 | 1,531 | 350.903 | 250→300 | 79 / 12 / 3 | 向日葵 12、豌豆 4、双发 2、香蒲 9、机枪 4、高坚果 1 |
| 3 | 4 | 90 | 15,270 | 1,531 | 367.714 | 300→475 | 77 / 11 / 2 | 向日葵 12、豌豆 4、香蒲 10、机枪 7、高坚果 2、荷叶 1 |
| 4 | 5 | 53 | 15,054 | 980 | 225.893 | 475→75 | 42 / 10 / 1 | 向日葵 12、豌豆 4、香蒲 10、机枪 8、高坚果 2、荷叶 1 |

初始入场 1,088 ticks 单列。请求 87,967 ticks，实际执行 84,784，终局 tick 85,872。
428 个决策开始于 Playing、14 个开始于过场、1 个开始于结算。
336 次选择 100 ticks，21 次选择 1,000 ticks。全局共收取 363 份每份 25 阳光，
种植 68 次，等待 12 次。可支付金额在决策前最高为 575。
按下单时的卡价核对，50 + 363 × 25 − 9,050 = 75，终局在途为 0。

四次过场的起止 tick 分别为 22167→23698、38161→39692、54017→55548、69287→70818。
每对快照内所有植物 ID、行列、层、HP 和小推车 ID、状态相同。植物动画允许变化。
四次过场的阳光分别为 50→125、200→250、300→300、375→475，期间有 3、2、0、4 次显式收取。
四次均为同序十卡。下列冷却以槽号列出，未列项目均为 0。

| 交接 | 进入过场 → 复战首 tick 的剩余冷却 |
|---|---|
| 0→1 | 双发 5 号 525→25，香蒲 6 号 2375→1875 |
| 1→2 | 香蒲 6 号 2538→2038，辣椒 9 号 3138→2638 |
| 2→3 | 樱桃 2 号 2726→2226，香蒲 6 号 3827→3327，机枪 7 号 2026→1526 |
| 3→4 | 樱桃 2 号 3513→3013，香蒲 6 号 862→362，机枪 7 号 2913→2413 |

过场每段执行 1,531 ticks，但这些冷却仅减少 500。
[SeedPacket::Update](../../src/Lawn/SeedPacket.cpp) 在非 Playing 场景提前返回，
选卡时长不等价于卡槽刷新时长。

### 代表片段与解释

以下行列从零开始，step 从 1 开始。只比较已确认状态。

1. **经济和早期火力**。第一步用 50 阳光在 (0,0) 种向日葵。到 step 12，
   tick 3839 时第 1 行有一只僵尸，100 阳光买入 (1,2) 的第一株豌豆射手，100 ticks 后余额为 0。
2. **水路升级**。step 35 在 (2,2) 花 25 放荷叶。step 43 收取后 200→225。
   step 44 同格升级，底层 `ep1-plant-66191369` 消失，主层新 ID 为
   `ep1-plant-66256906`，香蒲 HP 300，执行 300 ticks 后余额 0、冷却 4701。
3. **阶段截断**。step 117 在 (5,4) 种双发射手，申请 500 ticks，走 226 即计第一旗。
   接下来三步收取，step 121 的等待从 1,000 截至 331 ticks 后复战。
   首旗 20 株到第二次交接仍全部存在。第三次交接及终局仍有 17 个原始 ID，其余三株双发均有对应的机枪升级动作。
4. **局部清场**。step 281 时已生成该阶段第十波，在场 28 个僵尸实体。
   325 阳光在 (4,8) 放樱桃，100 ticks 后余额 175，实体降到 19。
   其中包含死亡动画及其他火力影响，不能将差值全记为樱桃击杀。
5. **尾波与结算**。step 440、441 先在 (2,6) 放辣椒再在 (0,8) 放樱桃，
   余额 325→200→50，在场僵尸 27→21→6。step 442 收取后只走 762 ticks，
   tick 84892 清场，进入 `finishing`，已生成 10/10 波、仍为 4 旗、六车可用。
   step 443 等待 980 ticks 后得到 5 旗、`won/terminal`。终局车数组为空，
   [Board::UpdateLevelEndSequence](../../src/Lawn/Board.cpp) 会把剩余车辆转为结算金币并移除。
   前 442 个确认步后六辆车均可用，不能将终局清空当成六行失守。

**观察**。首旗的经济与火力大部留到了终局，后续又新增向日葵、跨行香蒲和机枪升级。
在观测边界之间排除已确认的升级后，另有 3 株香蒲、1 株双发和 1 片荷叶消失。
最后阶段第 3 行连续少了植物。不能仅凭快照断定每株的具体死因。

**解释与限制**。持续收集、前置升级和应急消耗与本局守住五旗同时出现。
没有固定引擎随机种子，也没有逐项移除植物的对照，无法判断哪些选择是必要条件。
没有验证临场换卡、模仿者上场或全部商店植物的战斗行为。Rule 只做工程验证，其决策间隔、
策略和本局出怪均不同。两条轨迹不构成胜率对比。未扩展困难、无尽、铲除、训练或存档回退。

## 复核与复现

[小型阶段摘要](../../scripts/ai/diagnostics/pool_survival_normal.json) 包含两条生存轨迹的 SHA-256、
配置、预算、每阶段用量和承接数据。完整日志只在本机忽略目录 `logs/task015/`。
[汇总脚本](../../scripts/ai/summarize_survival.py) 的 `--details` 提供过场两端的
`[row,col,layer,type,hp,id]`、按槽排序的 `[seed,active,cooldown_ticks]` 和
`[row,state,id]` 小推车列表。初始入场不计入已执行预算。

以下命令只做离线检查，不启动游戏或模型。

```sh
python3 -B -m unittest discover -s scripts/ai -p 'test_*.py'
python3 -B scripts/ai/read_trajectory.py logs/task015/adventure.jsonl
python3 -B scripts/ai/summarize_survival.py logs/task015/rule.jsonl --details
python3 -B scripts/ai/summarize_survival.py logs/task015/game.jsonl --details
python3 -B scripts/ai/compare_backends.py followup logs/task013b
python3 -B scripts/ai/compare_backends.py pool logs/task014b/snapshots
python3 -B scripts/ai/read_trajectory.py logs/task014b/game.jsonl
```

Task 012 的锁文件只刷新了共享编码器和读取器两个源文件摘要。原始锁可从本报告起点提交读取。
未改动题目、样本、动作顺序、标签或历史结果。上述历史日志复核通过，包含 Task 014 的
32 条冻结请求指纹。未发起新的快照或 Apple 请求。没有重复全套旧关卡和人工回归。

以下为实际构建和真实游戏命令，均从仓库根目录使用现有配置。轨迹文件以独占方式新建，
原文件存在时拒绝覆盖。仅最后一条会发起真实 Codex 调用，重新执行需要独立预算。

```sh
cmake --build build-mac -j 6
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --level 21 --agent rule --episodes 1 --max-decisions 100 --max-ticks 5000 --max-seconds 60 --trajectory logs/task015/adventure.jsonl
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --mode pool_survival_normal --agent rule --episodes 1 --max-decisions 3000 --max-ticks 200000 --max-seconds 300 --trajectory logs/task015/rule.jsonl
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --mode pool_survival_normal --agent llm --backend codex --episodes 1 --prompt baseline --max-retries 0 --max-calls 1000 --max-decisions 1000 --max-ticks 180000 --max-seconds 7200 --trajectory logs/task015/game.jsonl
```
