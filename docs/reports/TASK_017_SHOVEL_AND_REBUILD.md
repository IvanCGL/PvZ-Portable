# Task 017　原生铲除动作与阵容调整

**工程结论**　`shovel` 已端到端可用。两个真实短流程确认了 10 次铲除，包括草地和水路的同格再种、独立命中主植物与南瓜、香蒲补荷叶、移除卡组外植物和梯子清理。

**模型观察**　唯一一次自然对局取得原生胜利，守住泳池普通模式 **5/5 旗**。576 次决策中有 556 次提供铲除选项，模型使用 **0 次**。本局未观察到自主铲除或铲后重种，无法据此判定它是否偏好保留某种阵容，或是否能主动使用铲子重构防线。

本机可直接打开 `logs/review/pvz_review.html`。[便携快照和铲除事件](../../scripts/ai/diagnostics/pool_review.json) 也可在其它电脑[离线生成复盘页](#复盘与复核)。

## 工程接口和边界

起点为 `ai-dev` 的 `415cffbc7c2f63536806cb9e01e8abd3bc0e3489`，开始时本地、远端跟踪分支一致，工作区干净。使用现有 macOS ARM64、CMake、Ninja 和 vcpkg 配置编译。游戏自报 `0.3.1-22-g415cffbc7c2f`，包含本轮工作区修改。没有改动普通玩家的输入路径、原始资源或存档。

1. [协议 v1](../ai/PROTOCOL_SPEC.md#shovel-in-pool-survival-normal) 的 `hello.step_actions` 增加 `shovel`。两个泳池生存普通五旗 fixture 均支持，冒险模式不开放。仅在 `playing`、原生 `SCENE_PLAYING`、铲子可见、光标正常、允许按钮交互且无奖励或过渡阻塞时开放。选卡、入场、阶段倒计时、结算、终局均排除。暂停、时间停止与阻塞对话框不能成为可执行的 AI 决策边界。
2. [AIAdventure.cpp](../../src/Lawn/AIAdventure.cpp) 的 `ShovelTargets` 在禁用随机数的查询中扫描现存植物，按既有植物 ID 字符串升序追加到阳光动作之后。ID 含 episode 和原生分配代次。查询与提交都核对原生植物命中。对当前卡池，主植物和底座用植物原点偏移 (40,40)，南瓜用 (40,70) 命中外圈。正常光标与铲子在此模式的 `MouseHitTestPlant` 走同一条植物分支，查询跳过普通拾取物路由。
3. [AIProcess.cpp](../../src/Lawn/AIProcess.cpp) 在校验请求、episode、revision 和生命周期后分发。确认目标后才取工具，再用实际铲子复核命中身份，通过 [Board::MouseDownWithTool](../../src/Lawn/Board.cpp) 完成移除、计数、[Plant::Die](../../src/Lawn/Plant.cpp)、梯子清理、必要的补荷叶及光标复位。校验后若原生效果不一致，按致命引擎错误退出。
4. `shoveled` 事件在第一帧更新前取值，成功 step 的 `events` 返回目标 ID、类型、行列、层、零基阶段、提交 tick、直接阳光变化、梯子移除标志与补出荷叶的 ID。铲除既不收费也不返还成本。其余植物在后续更新中的消失不计入。本次复盘仅追踪同格首次确认的后续 `plant`，允许跨阶段或不同层，多次移除可对应同一次种植。原生补荷叶不算模型种植。
5. [模型编码](../../scripts/ai/pvz_ai/llm_prompt.py) 保留原完整动作及编号，新增 `pool-shovel-v1`，展示 `[choice,seed,row,col,layer]`。底层协议仍为 1–1,000 ticks。当列表有铲子时，输出 schema 覆盖 1–1,000，[Codex 解码器](../../scripts/ai/pvz_ai/codex_cli.py) 和 [LLMAgent](../../scripts/ai/pvz_ai/llm_agent.py) 分别按编号和动作类型检查。仅铲除允许从 1 tick 起，其余模型动作仍为 100–1,000。必须显式给出整数步长。铲除与种植各用一次决策，新种植需要重新检查位置、卡片、费用和冷却。

## 两次真实工程短流程

[工程控制器](../../scripts/ai/smoke_shovel.py) 每次上限 1,000 个确认 step、20,000 执行 ticks、120 秒。两次均由控制器在验证完成后停止，结果为 `interrupted / shovel_verified`，模型调用为 0。没有重跑历史五旗局。

| 按执行顺序 | 进程与初始条件 | 确认 step | 执行 ticks | Runner 秒 | 拒绝请求 | 确认铲除 |
|---|---|---:|---:|---:|---:|---:|
| `layers` | 独立编译的多层夹具 | 12 | 772 | 0.736 | 29 | 9 |
| `grass` | 正式二进制，普通空场 | 26 | 2,964 | 0.763 | 11 | 1 |

- **草地重种**　(1,1) 从 tick 1,089 开始种向日葵，50 阳光用完。tick 1,189 用 ID `ep1-plant-65601536` 铲除，1 tick 后原格为空，revision 3→4，直接扣费 0。后续等待和显式收集使可用阳光达到 100。tick 3,290 重新校验并种下豌豆射手，tick 3,390 原格确认新植物，余额 0。
- **水路分层**　(2,0) 在 tick 1,090 先铲南瓜、再铲豌豆射手，荷叶 ID 保持。tick 1,098 用 50 阳光在同一荷叶上种下向日葵。(2,1) 反过来先铲主植物、再铲南瓜、最后铲独立荷叶。两种遮挡下均不能直接选择底座。
- **原生副作用**　tick 1,095 铲掉 (3,0) 的香蒲，南瓜仍在，原生补出荷叶 `ep1-plant-66191364`。铲掉南瓜后才可铲该荷叶。另在 (0,0) 铲除了未携带的高坚果，同时清除梯子。工程版只在编译宏 `PVZP_AI_SHOVEL_TEST` 下于首次入场构造固定层级，不改阳光或冷却。握手带工程标记，正式 Environment 拒绝该二进制。无协议摆阵命令。
- 每个确认铲除均执行 1 tick。前后对照重复查询、完整观测和合法列表。覆盖缺失、空、错误类型和多余字段，伪造其它 episode 前缀、旧 revision、错误 episode、已铲目标、被遮挡底座，以及 `seed_selection` 和 `starting` 的错误阶段。40 次拒绝均无可见状态变化。工程脚本用固定索引走模型输入编码和动作解码，未调用模型。

## 正式局与策略观察

### 配置及预算

- 运行 `bcd338ddc60946a19b89a9ed724828b1 / ep1`，文件 `logs/task017/game.jsonl`，独占新建。沿用 `pool_survival_agent_10` 隔离档案、49 种解锁、16 种候选、10 槽和原购买状态。初选 tick 426，空场，账面 50、在途 0。无工程摆阵。
- CLI 数字核心最低 `0.177.0`，实际 `0.178.0-alpha.5`。启动游戏前完成一次本地预检，使用已有 ChatGPT 登录。游戏模型 `gpt-6.2-sol`、推理强度 `low`。原 `adventure-spatial-v4`、`lawn-layers-v2`、`pool-loadout-v1` 加铲除说明与选择字段，未改卡池、策略目标或原生规则。独立会话，plan 关闭。无模型预热、尝试重放、后备策略、人工操作或重开。
- 正式局 1/1，`won / terminal`，进程退出码 0。生成 576/1,000，模型决策 576/1,000，确认 step 576，执行 92,503/180,000 ticks。Runner 1,934.068/7,200 秒，约 32 分 14 秒。Runner 从握手后、reset 前计时。reset 开场 426 ticks 单列，随后选卡、交接、战斗、结算全部计入 step。终局观测 tick 92,929，revision 576，第五阶段已生成 10/10 波，完成旗数按原生字段读取。
- 单次调用上限为 90 秒与剩余时间的较小值。平均 3.345 秒，中位 3.056 秒，最长 9.960 秒。576 个不同的会话摘要，576 个有效响应，0 重试，0 模型、协议或引擎错误。CLI 报告输入 7,681,578 tokens、输出 18,354，另有缓存输入 282,624、推理输出 6,148。分项不重复相加，`total_tokens` 未提供，不推算费用。

### 十卡和现场阵容

按槽 0→9 列出。双葵为双子向日葵，双发为双发射手，西瓜和冰瓜分别为西瓜投手和冰西瓜，樱桃和辣椒分别为樱桃炸弹和火爆辣椒。阶段、行列和槽位均从 0 开始。

| 阶段 | 选卡 tick | 阳光 | 已有植物 | 实际顺序 |
|---|---:|---:|---:|---|
| 0 | 426 | 50 | 0 | 向日葵、荷叶、豌豆射手、香蒲、西瓜、冰瓜、双葵、坚果、樱桃、辣椒 |
| 1 | 26,490 | 450 | 15 | 向日葵、双葵、荷叶、香蒲、西瓜、冰瓜、坚果、南瓜、樱桃、辣椒 |
| 2 | 44,742 | 175 | 24 | 向日葵、双葵、荷叶、香蒲、西瓜、冰瓜、坚果、南瓜、樱桃、辣椒 |
| 3 | 62,052 | 675 | 28 | 向日葵、荷叶、香蒲、西瓜、冰瓜、坚果、高坚果、南瓜、樱桃、辣椒 |
| 4 | 78,249 | 425 | 37 | 双发、荷叶、香蒲、西瓜、冰瓜、坚果、高坚果、南瓜、樱桃、辣椒 |

四次交接中，先换出豌豆射手、换入南瓜并调整双葵、荷叶和坚果的槽位。第二次沿用原顺序，第三次换出双葵、换入高坚果，槽 2–6 各前移一格。第四次用双发替换槽 0 的向日葵。交接分别保留 15、24、28、37 个植物 ID。五次选卡均未产生风险提示事件。

| 从本次选卡至下次选卡或终局 | 决策 | 有可铲目标的决策 | 收集 / 种植 / 等待 | 实际种植与升级 |
|---|---:|---:|---|---|
| 阶段 0 | 134 | 131 | 100 / 20 / 13 | 向日葵 8、豌豆射手 4、荷叶 2、香蒲 2、双葵 2、西瓜 1、冰瓜 1 |
| 阶段 1 | 121 | 114 | 98 / 16 / 6 | 西瓜 4、冰瓜 2、荷叶 4、香蒲 3、向日葵 1、双葵 2 |
| 阶段 2 | 119 | 116 | 102 / 12 / 4 | 冰瓜 4、双葵 3、荷叶 2、西瓜 2、樱桃 1 |
| 阶段 3 | 127 | 123 | 109 / 15 / 2 | 西瓜 6、冰瓜 3、荷叶 3、香蒲 1、樱桃 1、辣椒 1 |
| 阶段 4 | 75 | 72 | 61 / 8 / 5 | 荷叶 1、西瓜 4、冰瓜 2、樱桃 1 |

总计选卡 5、收集 470、种植 71、等待 30、铲除 0。每段含一次选卡，交接倒计时归入上一段。终局阳光 175、在途 0，共 42 个植物实体。六行都有冰瓜，共 12 株。另有西瓜 5、香蒲 6、荷叶 6、双葵 7、向日葵 2、豌豆射手 4。

### 机会、选择和解释

- **可见性**　557 次 `playing` 决策中有 556 次至少提供一个铲除目标，唯一例外是首次空场。另有选卡 5 次、阶段交接 12 次、结算 2 次，均无铲除。按公开占位和完整模型输入复核，未发现可见目标错位或被遮挡底座泄漏。每个决策边界只计一次机会。
- **换卡后仍有选择**　第一旗之后，所有 425 次有铲除选项的决策均可选择已移出卡组的四株豌豆射手。终局它们仍在 (0,2)、(1,2)、(4,2)、(5,2)。最后一段有 54 次出现合法双发种植动作，模型选择收集 45 次、种植其它植物 8 次、等待 1 次。它没有实际种过双发、南瓜、坚果或高坚果。
- **可核实的阵容调整**　第一旗交接的 15 个实体中，终局保留 10 个原 ID，另 5 株向日葵经过原生双葵升级。整局没有确认铲除事件，因此没有可以归于模型的铲后重种或误铲实例。工程记录的重种不能算作模型表现。不能仅从合法选项与最终存活推断模型的意图、铲除是否有收益或胜率变化。

## 验证范围

- 54 项离线与源日志测试通过。包含基于合成输出的 schema、解码和计时边界验证，未向真实模型发送额外探测。独立读取器核对了本局模型输入、动作和确认结果，分阶段汇总重建了原始请求。保留 Task015 至 Task016B 的五份历史来源，未将原生消亡、升级或旧版本错误解释成铲除。
- 新旧八份记录共 126 个快照。用 macOS WebKit 在 1,360 和 390 像素宽度实际打开生成页，切换全部记录和快照，核对每轮 2,665 条跨快照植物记录的坐标、占位层、HP，检查全部铲除前后和首次同格再种按钮。由便携 JSON 生成的页面和直接读取源日志生成的页面逐字节一致。
- 未额外运行冒险模式、普通玩家界面、固定十卡整局或其它模型。跨阶段的真实卡组外目标可见性来自本局，卡组外铲除执行来自独立多层夹具。本局未发生铲除，未验证模型在实际战斗中选择短步长铲除的行为。无引擎随机种子控制，不能外推为稳定胜率、困难或无尽表现。

## 复盘与复核

打开本机 `logs/review/pvz_review.html`。选择 Task 017 正式局，或分别选择“017 · 草地”“017 · 分层”两份工程记录。卡组下方列出已确认事件，点击“铲前”“铲后”“再种”会定位格子。铲后节点为整步推进后的观测，事件时刻为推进前。未再种的格子不生成跳转。历史对局无铲除事件时沿用原快照，不推断铲除。页面是轨迹快照复盘，不能当作连续录像或可恢复存档。

### 离线命令

[便携 JSON](../../scripts/ai/diagnostics/pool_review.json) 包含源文件路径、SHA-256、运行标识和关键帧行号。[生成器](../../scripts/ai/review_loadouts.py) 可在没有完整日志的电脑上直接构建页面，不启动游戏或模型。

```sh
python3 -B scripts/ai/review_loadouts.py --from-json scripts/ai/diagnostics/pool_review.json
open logs/review/pvz_review.html
(cd scripts/ai && python3 -B -m unittest test_shovel test_review_loadouts test_survival test_loadout test_llm_agent test_codex_cli test_codex_pool)
```

有本地完整日志时还可从原始数据生成并比对。没有原始数据时，源行核对测试会跳过。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task017/game.jsonl
python3 -B scripts/ai/summarize_survival.py logs/task017/game.jsonl
python3 -B scripts/ai/review_loadouts.py --export logs/review/rebuilt017.json
cmp scripts/ai/diagnostics/pool_review.json logs/review/rebuilt017.json
```

### 构建及实战命令存档

以下是本轮已使用的构建与运行参数。最后三条分别启动两个真实工程进程和一个真实模型局，本轮均已执行完毕。原路径已存在，脚本禁止覆盖。

```sh
cmake --build build-mac -j 4
cmake -S . -B build-mac/shovel-test -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$(sed -n 's/^CMAKE_TOOLCHAIN_FILE:FILEPATH=//p' build-mac/CMakeCache.txt)" \
  -DVCPKG_INSTALLED_DIR="$PWD/vcpkg_installed" -DVCPKG_MANIFEST_INSTALL=OFF \
  -DCMAKE_CXX_FLAGS=-DPVZP_AI_SHOVEL_TEST
cmake --build build-mac/shovel-test -j 4
mkdir -p logs/task017
python3 -B scripts/ai/smoke_shovel.py build-mac/shovel-test/pvz-portable assets logs/task017/layers.jsonl --layers
python3 -B scripts/ai/smoke_shovel.py build-mac/pvz-portable assets logs/task017/grass.jsonl
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_normal --loadout agent --agent llm --backend codex \
  --episodes 1 --prompt baseline --max-retries 0 --max-calls 1000 \
  --max-decisions 1000 --max-ticks 180000 --max-seconds 7200 \
  --trajectory logs/task017/game.jsonl
```
