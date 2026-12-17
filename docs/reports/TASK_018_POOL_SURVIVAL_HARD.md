# Task 018 · 泳池生存困难十旗与特殊僵尸应对基准

**困难模式已接通。唯一一次自然模型局完成 1/10 旗，停在阶段 0、已生成 19/20 波。** 第 196 次 Codex 调用返回 `error / permission`，没有产生可执行动作。最后确认的棋盘仍为 `playing`，游戏未判胜负。没有重试、接管、续跑或重开。

自然局未进入第一次重选，未观测到矿工，铲除和铲后重种均为 0。第 3 行有一只铁桶僵尸在水路失去护甲和头部，随后进入死亡阶段。保留下来的 22 株植物和 6 辆小推车没有可核实的战斗损失。本次无法评价模型能否针对后排威胁换卡、铲除或重建。**十旗结算、矿工反向行走和铲后同格种植均有独立工程证据**，不计入模型成绩。

## 1. 运行条件与边界

- 分支 `ai-dev`，开始时 HEAD 与 origin 均为 `5e642f8e618f917ab5a0f193990e673707e306fc`，工作区干净。macOS ARM64，CMake + Ninja。正式进程报告 `0.3.1-23-g5e642f8e618f`，构建包含本轮未提交的改动。
- `pool_survival_hard` 仅接受 `pool_survival_agent_10`。后缀指十个槽位，目标旗数另由 `wave.target_flags` 给出。沿用独立 AI 档案、通关冒险一次、八种升级植物、模仿者和四次卡槽升级，共解锁 49 种，无泳池清洁车。正式开局为空场、50 阳光，模型从 Task 017 原 16 种候选中自主选 10 种并排序。
- 游戏决策进程使用 Codex CLI，数字核心下限 `0.177.0`，实测 `0.178.0-alpha.5`，已有 ChatGPT 登录，指定 `gpt-6.2-sol`、推理强度 `low`。启动前一次本地预检通过，零预热。每次独立会话，关闭计划，无工具接管。温度与输出 token 上限未另设。开发 Codex 会话独立于游戏进程，其精确服务端配置未从游戏日志取得。
- 基线 `adventure-spatial-v4`、`lawn-layers-v2`、`pool-loadout-v1`、`pool-shovel-v1`。困难专用观测 `pool-hard-v1`，紧凑编码 `pool-hard-layers-v1`，规则 `pool-hard-rules-v1`。只补充模式、预览、场地与特殊状态说明。完整合法动作表、原顺序、原生费用和冷却保持。模型铲除 1–1,000 ticks，其余动作含选卡 100–1,000 ticks。思考和查询时冻结。一步只执行一个动作，边界可提前返回。

## 2. 原生接入

入口及字段见 [协议](../ai/PROTOCOL_SPEC.md#pool-survival-hard) 与 [环境](../ai/ENVIRONMENT_SPEC.md#pool-survival-hard)。

| 路径 | 依据和实现 |
|---|---|
| 启动与重置 | `src/Lawn/AIProcess.cpp` 的 hello、reset 分发与 `src/LawnApp.cpp::ResetAIEpisode` 直接调用原生 `PreNewGame(GAMEMODE_SURVIVAL_HARD_STAGE_3, false)` 对应路径。普通泳池保留固定与自主两个入口。 |
| 时间与阶段 | `src/Lawn/AIAdventure.cpp::Advance` 逐 tick 运行 `LawnApp::UpdateAITick`，保留原生倒计时、棋盘和冷却，核对 Board 身份。普通为每阶段 10 波 1 旗，困难为每阶段 20 波 2 旗，均为阶段 0–4。困难选卡累计旗数为 0、2、4、6、8。同一 episode、revision 和预算一直累计。 |
| 计分与终局 | `src/Lawn/Board.cpp::GetSurvivalFlagsCompleted` 在刚生成旗波时暂扣该旗。阶段内第 10 波生成后仍等下一波，第 20 波后等交接倒计时或淡出。结合 `Board::IsFinalSurvivalStage`、`Zombie::TrySpawnLevelAward`、`LawnApp::CheckForGameEnd`、`AIAdventure::State/Advance` 校验最终奖励、结算完成及累计 10 旗。中间的 `BOARDRESULT_WON` 不终止 episode。 |
| 预览 | `src/Lawn/CutScene.cpp::PlaceStreetZombies` 放置街头实体。`AIAdventure::Selection` 仅在选卡时读取活的 `ZOMBIE_WAVE_CUTSCENE`，按类型去重排序，缺失为 null。预览可能多展示鸭子。无数量、未来波表、允许列表或 RNG。战斗过滤使用 `Zombie::IsOnBoard`。选卡风险确认沿用原生路径。 |
| 客户端 | `scripts/ai/evaluate.py`、`pvz_ai/environment.py`、`protocol.py`、`agents.py`、`runner.py` 接入模式、工程构建隔离和阶段校验。`pvz_ai/llm_prompt.py` 编码，`read_trajectory.py` 独立核对，`summarize_survival.py` 与 `review_loadouts.py` 从已确认状态提取统计和关键节点。 |

### 敌人范围、方向和地形

`src/Lawn/Challenge.cpp::InitZombieWaves` 对困难首阶段启用普通、路障、铁桶。后续 `InitZombieWavesSurvival` 在普通及读报或路障的基础上随机扩展，排除当前泳池的蹦极、十旗前的红眼巨人、雪人、植物僵尸、单独的鸭子和仅派生类型等。伴舞、小鬼等仍可由其它实体生成。`Board::IsZombieTypeSpawnedOnly` 将雪橇列为非直接抽取，`Board::CanAddBobSled` 还会检查冰道。保留雪橇映射，本轮未证实它在自然困难局实际生成。

`AIAdventure.cpp` 的 `ZombieName/ZombieState` 保留普通、旗手、路障、撑杆、铁桶、读报、铁门、橄榄球、舞王、伴舞、鸭子、潜水共 12 类。新增 11 类和 38 个特殊阶段映射，详细名称与 `src/ConstEnums.h` 中的 `PHASE_*` 对应。普通行走、啃食、失头、死亡、烧焦、被碾及进入房屋等状态另行保留。

| 类型 | 额外区分 |
|---|---|
| 矿工 | 潜行、出土、眩晕、反向步行，含失镐时的暂停、出土与步行 |
| 气球、海豚、跳跳 | 飞行、爆破、步行，海豚入水、骑乘、跳跃、落水后步行等六阶段，跳跳九个弹跳阶段 |
| 冰车、雪橇、投石车 | 行驶，雪橇滑行、登车、碰撞，投石车发射与装填，允许原生篮球弹体 |
| 梯子、玩偶匣 | 携梯与架梯，奔跑与开匣 |
| 巨人、小鬼 | 投掷与砸击，小鬼被抛与落地 |

- 由 `src/Lawn/Zombie.cpp::IsWalkingBackwards` 取朝向，`GetZombieRect` 取身体中心。零基行向下、列向右，左行时小列在前，右行时大列在前。保留越界值。出土和眩晕时朝右不代表已经在行进。精灵原点、身体中心、啃食距离分别处理。
- 困难僵尸紧凑行追加 `facing, space, eating, chilled`。`health.flying` 为 HP。`space` 对照 `Zombie::EffectedByDamage` 区分地面、地下、空中、潜水和暂时离地。气球飞行是 air，小鬼被抛和矿工出土是 off_ground。根据 `src/Lawn/Plant.cpp::GetDamageRangeFlags`，豌豆、瓜、香蒲、樱桃或辣椒的攻击类别掩码分别为 1、13、11、127。香蒲包含空中，瓜覆盖潜水，樱桃和辣椒含地下与离地类别。还需考虑射程、状态及碰撞，不提供统一命中保证。
- `board.features` 保留冰道左右像素和由 `Board::IsIceAt` 求得的第一个禁种列（可空），以及 `GetLadderAt` 的真实格子。`Plant::Squish` 残体保留独立 ID、HP 和 `squished`，不占层，紧凑层为 null。防线统计与铲除目标排除残体，同格新植物另计。
- 已知映射之外的原生敌人、阶段、弹体、植物、格子对象或拾取物走 `Unsupported`，以模式、类型、阶段和 tick 说明环境错误，停止 worker。未改原生战斗、抽怪概率或随机数。

## 3. 工程证据

共两个隔离工程进程，均无模型。每个上限 2,000 步、50,000 执行 ticks、180 秒。只有编译宏 `PVZP_AI_HARD_TEST` 启用 `HardFixture`，握手带 `engineering_fixture=hard_boundaries`，正式客户端在 reset 前拒绝。无正式协议入口可摆阵。工程局预放敌人和植物、降低巨人起始 HP、定位到关键波并清敌，随后走正常应用更新。不能据此计算自然通关率。

| 本地记录 | Run ID | 确认步 / step ticks / Runner 秒 | 结果 |
|---|---|---|---|
| `engineering-1.jsonl` | `ab9dff0e968141ecb61e940c866e90a0` | 367 / 12,147 / 1.523 | 加速边界验证 `won / terminal` |
| `engineering-2.jsonl` | `795a1856afe44220a1890b46c2b02b15` | 4 / 675 / 0.567 | 复核首帧，预设四步后 `interrupted / decision_limit` |

1. 第一份记录中，累计 0/2/4/6/8 旗对应选卡 tick 426/3,973/5,885/7,797/9,709。四次交接沿用同一株向日葵。阶段 4 在 tick 10,697 已生成 20 波，尚为 9 旗，进入结算。tick 12,573 最终 10 旗，没有第六次选卡。五次预览均从原生街头取得，工程阶段 1、2 预览含矿工，未用预览推算出怪数量。
2. 同一只矿工在 tick 1,089 地下朝左，1,201 出土朝右，中心列 −0.1875，1,331 地面眩晕朝右，1,681 进入朝右行走，随后中心列增加。气球在空中，巨人原生投掷，小鬼在 1,201 离地、1,371 着陆。状态通过观测、紧凑输入和解码核对。
3. 工程起点在 (4,0) 放置已压扁的坚果、高坚果和梯子。tick 1,089 用 1 tick 铲高坚果，确认移除梯子。1,090 在原格种向日葵，1,091 压扁残体与新主层共存。另有 (5,7) 的坚果在 1,121–1,131 之间被冰车压扁，1,171 可见禁种冰道。
4. 首份工程数据在 tick 1,089 预置矿工和冰车时只更新了精灵位置，身体矩形晚一帧同步。首帧位置不作方向证据，原始记录未改，页面有提示。修正仅针对工程摆放，同步整数原点后由第二个进程复测。前三个战斗状态的身体中心相对整数原点偏移分别稳定为 64 和 76.5 px。正式局不使用该夹具。

## 4. 唯一自然局

Run `b525a66558d04e05ada8068f3915bd92`，episode `ep1`，日志 SHA-256 `a7597b6f3dae699340056b8d44da277d52f28fcf7f6e16eea18a20fd3c31b429`。记录来自 `logs/task018/game.jsonl`。仅有阶段 0 的数据。

**选卡与预览。** 当时街头为铁桶、路障、鸭子、普通。选卡顺序（槽 0–9）为向日葵、豌豆射手、荷叶、香蒲、双发射手、西瓜投手、冰西瓜、双子向日葵、坚果、樱桃炸弹。无选卡警告。未达 2 旗，无换入、换出或调序机会。阶段 1–4 无预览或战斗数据。

**实战敌人。** 在已确认快照按 ID 去重，观测到普通 29、路障 13、铁桶 5、旗手 1。首次出现的 tick 分别为 2,889、9,589、19,489、19,489。没有单独记录到鸭子类型。快照可能漏过两次决策间的短暂对象。没有观测到矿工、气球或巨人等后续特殊威胁，不能将其解读为成功拦截。

**从开局到停止。** 下列坐标均为（行，列）。种植时间为提交前的观测 tick，快照显示推进后的确认状态。

| 时段 | 已确认的操作和变化 |
|---|---|
| 426–6,039 | 选卡入场用 663 ticks。先在 0、1、5、4 行的第 0 列种向日葵。5,039 首株豌豆射手落在 (4,1)，随后余额从 125 变为 25。 |
| 7,589–14,539 | 在 (2,0) 与 (3,0) 放荷叶，分别于 8,689 和 14,439 升为香蒲。13,139 在 (0,0) 首次升级双子向日葵。 |
| 19,489–21,689 | 第 10 波已生成时原生累计仍为 0。花 300 在 (2,1) 的荷叶上种西瓜，21,389 第 11 波时已计 1 旗。21,589 将其升级冰西瓜，余额 225 降至 25。 |
| 22,689–23,289 | 第 3 行铁桶 `ep1-zombie-67633155` 在中心列 4.0875 时身体 270、头盔 82。两次收阳光分别推进 500 和 100 ticks。中间中心列 3.1625，头盔 0、身体 41、失头。最后中心列 3.025，身体 0，进入死亡阶段。余额 125 → 150 → 175。未观察到植物损失，无法仅凭这些状态确定是哪株植物击中。 |
| 33,989–34,289 | 最后三次确认动作均为收阳光。第 3 行另一只铁桶 `ep1-zombie-68878345` 的头盔由 60 降到 0，身体由 270 降至 170，中心列从 4.2375 降至约 3.7875，仍在行走。之后无确认步骤，不能判定它是否被消灭。 |

28 次种植包括向日葵 9、豌豆射手 4、荷叶 4、西瓜投手 5、香蒲 2、双子向日葵 3、冰西瓜 1。最后三类合计六次升级替换。双发、坚果和樱桃没有种下。193/195 次确认决策有铲除目标，实际铲除 0 次，无铲后重种。最后一次失败调用没有提交动作，不计入决策分母。

| 行 | 最后阵容，从列 0 向右连续列出，同行其余位置为空 |
|---|---|
| 0 | 双子向日葵、双子向日葵、向日葵、豌豆射手、西瓜投手 |
| 1 | 双子向日葵、向日葵、豌豆射手、西瓜投手 |
| 2 | 香蒲、荷叶上有冰西瓜 |
| 3 | 香蒲、荷叶上有向日葵 |
| 4 | 向日葵、豌豆射手、向日葵、西瓜投手 |
| 5 | 向日葵、豌豆射手、西瓜投手 |

最后为 revision 195、tick 34,289、阳光 375、在途 0、22 株、6 个僵尸实体。逐步比对存活 ID 与 HP，扣除六次原生升级后没有额外消失或同一株 HP 下降的证据。后排按列 0–1 统计，未见受损。小推车六行均保持 available，没有战斗触发，也未进入结算移除阶段。模型在已有阵容上增加了水路与草地火力，零铲除不足以推断换阵偏好。

### 预算、耗时与停止原因

| 项目 | 实际 / 上限或口径 |
|---|---|
| 正式尝试 | 1 / 1。原生终局 0，预算中断 0，技术错误 1，胜率 N/A |
| 模型调用 | 196 / 2,000，含失败 1。日志有 196 个不同的会话散列，195 次取得有效输出。重试、后备、人工操作、重开均为 0 |
| 决策与 step | 195 / 2,000，全部获引擎确认。选卡 1、收阳光 155、种植 28、等待 11、铲除 0。收阳光占 155/195 = 79.49% |
| 时间推进 | reset 已推进 426 ticks。后续 33,863 / 360,000，含入场 663。无交接及结算推进 |
| 墙钟 | Runner 从 hello 成功后、reset 前开始，676.054 / 10,800 秒。评估程序计时 677.639 秒，外层 time 端到端 677.73 秒 |
| 单次调用 | 上限为 90 秒与剩余时间较小者。196 次含失败累计 672.086 秒，平均 3.429、中位 3.217、最长 7.424 秒 |
| 用量 | 195 次已报告输入 2,527,195、输出 6,392 tokens。其中缓存输入 44,160、推理输出 2,328 为子项。失败请求用量与全局精确合计未知，不按 0 计 |

调用累计占 Runner 用时约 99.4%。收阳光占大多数决策，频繁独立请求是本次主要时间开销。本轮没有改变收取机制。

第 196 次调用时仍有 166 个合法动作。CLI 启动完成约 0.003 秒，首个 CLI 事件约 0.057 秒，未观测到最终响应或 turn 完成。约 2.732 秒结束，清理用时约 0.007 秒，评估进程退出码 3。首事件不等于首个模型 token。`scripts/ai/pvz_ai/codex_cli.py::classify` 将多种权限字样或状态码归在 `permission`。本地预检已通过，脱敏记录无法进一步确认具体权限来源、HTTP 状态或服务端原因。没有依据归为游戏失败、上下文超限、配额耗尽或机器休眠。下一步可先细分脱敏错误来源，不保存未过滤的诊断或凭据。未另发探测。

## 5. 离线复核与运行命令

在仓库根目录执行。便携 JSON 足以生成离线页面，无需游戏、Codex、网络、图片或完整轨迹。

```sh
python3 -B scripts/ai/review_loadouts.py --from-json scripts/ai/diagnostics/pool_review.json
open logs/review/pvz_review.html
```

页面默认显示正式局最后确认状态。顶部和记录项区分 LLM 正式对局、工程验证脚本。可切换 11 个正式节点及两组工程记录，查看选卡街头预览、全阶段实见类型、当前敌人 HP 与方向、占层、压扁、冰道、梯子和铲除事件。全阶段实见类型为离线汇总，未提供给模型。历史 8 条记录逐条与起点 JSON 相同。全部 11 条共 172 个快照。已用本机 WebKit 按 390 和 1,360 px 宽度逐个切换，核对来源、棋盘、卡组、2,832 处植物层信息、249 个敌人快照条目及铲除跳转。两种宽度均无页面横向溢出。页面只提供轨迹快照，不支持连续回放或恢复。

以下均为离线检查。三份 JSONL 和 HTML 留在本地忽略目录。原始轨迹重建结果与入库 JSON、由 JSON 生成的 HTML 分别逐字节一致。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task018/game.jsonl
python3 -B scripts/ai/summarize_survival.py logs/task018/game.jsonl --details
python3 -B scripts/ai/smoke_hard.py logs/task018/engineering-1.jsonl --check
python3 -B scripts/ai/smoke_hard.py logs/task018/engineering-2.jsonl --check
python3 -B scripts/ai/review_loadouts.py --export logs/task018/rebuilt.json --html logs/review/rebuilt018.html
cmp scripts/ai/diagnostics/pool_review.json logs/task018/rebuilt.json
cmp logs/review/pvz_review.html logs/review/rebuilt018.html
(cd scripts/ai && python3 -B -m unittest test_hard test_review_loadouts test_survival test_loadout test_shovel test_codex_pool test_codex_cli test_llm_agent)
```

本机 59 项通过，包含模式与边界负例、工程握手拒绝、类型与阶段枚举核对、预览来源、压扁占层、方向、轨迹与新旧快照比对。完整日志未入库，缺少本地文件时对应源数据比对会跳过。普通五旗和冒险未重跑整局，未验证所有特殊类型的自然出现、所有状态组合或困难模式自然结算。引擎随机种子不可控。

### 构建和实际进程命令

以下记录本轮执行方式。真实进程额度已用完。以后独立实验需使用新日志文件名，已有轨迹按独占创建规则保留。正式和工程构建均成功，工程宏仅在独立构建目录使用。

```sh
cmake --build build-mac -j 4
cmake -S . -B build-mac/hard-test -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$(sed -n 's/^CMAKE_TOOLCHAIN_FILE:FILEPATH=//p' build-mac/CMakeCache.txt)" \
  -DVCPKG_INSTALLED_DIR="$PWD/vcpkg_installed" -DVCPKG_MANIFEST_INSTALL=OFF \
  -DCMAKE_CXX_FLAGS=-DPVZP_AI_HARD_TEST
cmake --build build-mac/hard-test -j 4
```

工程命令会各启动一个测试进程，无模型调用。第二次只复核首帧修复。

```sh
mkdir -p logs/task018
python3 -B scripts/ai/smoke_hard.py logs/task018/engineering-1.jsonl
python3 -B scripts/ai/smoke_hard.py logs/task018/engineering-2.jsonl --entry-only
```

正式命令会启动真实游戏和 Codex 决策，配置与本轮一致。

```sh
/usr/bin/time -p /usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_hard --loadout agent --agent llm --backend codex --episodes 1 \
  --prompt baseline --max-retries 0 --max-calls 2000 --max-decisions 2000 \
  --max-ticks 360000 --max-seconds 10800 --trajectory logs/task018/game.jsonl
```

单次技术停止不能估计十旗胜率，也不能推断模型的无尽生存能力。
