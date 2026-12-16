# Task 016　泳池生存自主选卡与阶段换卡

**工程门槛通过。唯一一次正式尝试在首次选卡的 CLI 版本预检停止，结果为
`error / cli_version`。** 系统当前返回 `codex-cli 0.178.0-alpha.5`，配置要求
`0.177.4`。未进入模型生成，未取得模型卡组或战斗数据。没有切换版本、模型、计费方式或重开。
两次非模型工程局分别验证了三次实际换卡和冰西瓜升级。下文所有实际换卡均来自工程控制器。

[四条轨迹的精简摘要](../../scripts/ai/diagnostics/pool_loadout.json) 包含运行标识、原始文件 SHA-256、
分阶段使用次数、选卡前阵容、槽序增删、换槽、承接、冷却和停止原因。完整 JSONL 留在本机
`logs/task016/`。表中阶段、行、列及槽位均从 0 开始。每个进程的 `ep1` 只在各自连接内有效。

## 实战前冻结

起点为 ai-dev `22d601e8f468902e170ce6e8e55fa16f975e3387`，初始工作区干净。
原生泳池生存普通五旗，临时档案已解锁 49 种、十槽，50 阳光，无泳池清洁车等额外购买。
候选按稳定标识排序，每次从以下 16 种选 10 种，按提交次序装入零基槽位。

```text
cattail cherry_bomb gatling_pea jalapeno lily_pad melon_pult peashooter pumpkin
repeater snow_pea sunflower tall_nut torchwood twin_sunflower wall_nut winter_melon
```

固定十卡基线沿用 Task015。工程 Rule 控制器在零基偶数阶段选 A，奇数阶段选 B。
两组用于验证槽序、升级、移出与重选，不给游戏中的模型。若工程验证有第二次，仍用同一组。

```text
A  sunflower peashooter lily_pad repeater wall_nut cherry_bomb torchwood snow_pea pumpkin melon_pult
B  twin_sunflower pumpkin melon_pult winter_melon repeater snow_pea lily_pad peashooter torchwood wall_nut
```

先做离线验证，再短跑固定组一次（100 决策、5,000 ticks、60 秒），自主工程局至多两次
（每次 3,000 决策、200,000 ticks、300 秒）。必须在同一局经过首选、第一旗、实际换卡和复战，
核对槽位、阵容和冷却，才能启动一次 Codex 实战。总上限 1,000 决策和 1,000 调用，含选卡，
180,000 执行 ticks、Runner 7,200 秒，每次调用不超过 90 秒和剩余时间。无探测、重试、接管或重开。

## 运行结果

macOS ARM64 现有 CMake、Ninja 和 vcpkg 配置编译通过。真实进程自报
`0.3.1-20-g22d601e8f468`，构建含本轮工作区改动。按实际执行顺序列出全部尝试。

| 轨迹名 | 结果与原因 | 旗数 | 已确认步数 / 决策 | 执行 ticks | Runner 秒 | 模型尝试 |
|---|---|---:|---:|---:|---:|---:|
| fixed | interrupted / tick_limit | 0 | 83 / 83 | 5,000 | 1.284 | 0 |
| engineering-1 | lost / terminal | 3 | 1,247 / 1,247 | 79,522 | 5.781 | 0 |
| game | error / cli_version | 0 | 0 / 0 | 0 | 0.392 | 1 |
| engineering-2 | interrupted / winter_verified | 1 | 581 / 581 | 37,529 | 2.525 | 0 |

[Runner](../../scripts/ai/pvz_ai/runner.py) 从完成进程启动及握手后、调用 reset 前计墙钟时间。
执行 ticks 只累加已确认 step 的 `executed_ticks`。初次到达原生选卡器的 426 个 reset 更新
另记在 `observation.tick`。此后的每张卡动画、入场、阶段交接和战斗都消费 step 预算。
每个成功 step 的 revision 只增一。已生成波数和完成旗数分别读取原生字段。

### 正式 Codex 尝试

- 新隔离进程在阶段 0、tick 426、revision 0 到达初选。0/5 旗，已生成 0/10 波，空阵容，
  上一组为空，账面 50、在途 0。已构造含 16 种候选的选卡输入，剩余调用显示 1,000。
- 请求配置为 `gpt-6.2-sol`、low、ChatGPT 登录、独立临时会话、禁工具、plan 关闭。
  [CodexCLI._generate](../../scripts/ai/pvz_ai/codex_cli.py) 在每次启动推理前严格核对
  CLI 版本。本次在这个检查处停止。日志的 `config.version` 是要求值，事后在同一环境
  单独执行 `codex --version` 得到 `0.178.0-alpha.5`。没有进入登录检查或启动推理，
  无法据此判断登录、额度、模型服务或在线 schema 兼容性。
- 调用尝试 1/1,000，版本检查结束约 10.303 ms，含清理的调用约 10.457 ms。
  推理会话 0，模型决策 0/1,000，执行 0/180,000 ticks，重试 0，usage 未知。
  仅抵达 1 个选卡节点，模型提交 0 组。十卡顺序、相对上组的增删调序、实际用卡和
  阵容发展均无样本。技术错误没有产生游戏胜负。
- 本次正式额度已用完。后续若单独授权新一轮，应在计入正式 episode 前先做本地版本核对，
  确保调用路径能提供指定的 0.177.4。若要使用其他版本，需另行确定实验配置。
  本轮没有自动补跑，不能评价模型组卡质量、换卡倾向或胜率。

### 固定基线与跨阶段证据

默认 `pool_survival_fixed_10` 仍直接返回 Playing，槽序和档案与 Task015 一致。
短回归种植 7 次（2 向日葵、3 荷叶、2 豌豆射手），收集 13 次，等待 63 次，
生成 2 波，达到 tick 预算后退出码 2。该短跑没有覆盖固定组的五旗流程。

第一局工程控制器从 `ep1` 的初选开始，以 1 tick 提交十卡验证 `starting`，再显式等待
到 `stage_started`。下表每一行都在同一 episode、同一 Board。卡组顺序见冻结清单。

| 阶段 | 选卡 tick / revision | 卡组 | 入场 tick / revision | 选卡时植物 | 该段实际种植 |
|---|---|---|---|---|---|
| 0 | 426 / 0 | A | 1,089 / 2 | 空 | 向日葵 5、荷叶 10、豌豆 13、坚果 4 |
| 1 | 28,028 / 439 | B | 28,636 / 441 | 豌豆 13、荷叶 10、向日葵 5、坚果 3 | 南瓜 5、双子 1、寒冰射手 1、火炬 1、西瓜 1、荷叶 5、坚果 2、豌豆 1 |
| 2 | 49,641 / 777 | A | 50,249 / 779 | 豌豆 14、荷叶 9、南瓜 5、向日葵 4、坚果 3，双子、寒冰、火炬、西瓜各 1 | 荷叶 2、豌豆 9、坚果 4、南瓜 2、火炬 1、向日葵 1 |
| 3 | 71,270 / 1,118 | B | 71,878 / 1,120 | 豌豆 13、荷叶 8、南瓜 7、向日葵 2、坚果 2，双子、寒冰、火炬各 1 | 荷叶 1、豌豆 4、南瓜 1 |

- 第 1 旗在 tick 27,104 进入 `stage_transition`。之后 924 ticks 到达换卡，608 ticks
  完成入场。A → B 去掉向日葵、樱桃炸弹，新增双子向日葵、冰西瓜。保留卡换槽为
  南瓜 8→1、西瓜 9→2、双发 3→4、寒冰 7→5、荷叶 2→6、豌豆 1→7、火炬 6→8、坚果 4→9。
  第二次反向切换，第三次重复 A → B。三次交接分别保留了 31、39、35 个旧植物 ID。
  第二次交接时 (2,2) 坚果 HP 从 2,848 到 2,840，原生入场更新仍可改变实体状态。
- 首次换卡坚果剩余 831 ticks，换到槽 9 入场后 830。新选双子和冰西瓜没有旧计数，
  入场时可用。第二次换卡荷叶 174→173、坚果 2,425→2,424，重选向日葵与樱桃均为 0。
  第三次坚果 1,206→1,205。初选慢卡遵循开局冷却，例如樱桃在安装时为 3,501，
  首个 Playing 边界为 3,500。交接动画不会按相同长度消耗卡片冷却。
- 首次复战后先等待至 tick 28,716，后续在新卡组实际种植。第三次入场的下一步
  tick 71,879 用槽 6 在 (3,4) 种荷叶。最终阶段 3 已生成 4/10 波时原生判负，完成 3 旗。
- 第一局没有实际种到冰西瓜。正式尝试结束后，第二次非模型工程额度专门核对这一缺口，
  仍用同一 A/B，阶段 1 只收集、等待并依次种西瓜和冰西瓜。观察到冰西瓜后控制器停止，
  记录为 `interrupted`。未再开任何游戏。两局的原生 RNG 均未控制。

### 新卡与占位

- 在第一局 tick 29,920，(2,0) 荷叶 `65667073`、主植物 `66912276` 保持原 ID，
  新增南瓜 `67698719` 到 armor。这里和下文省略公共前缀 `ep1-plant-`。
- 第一局 B 不携带向日葵。tick 31,607→31,608，(0,0) 的旧向日葵 `65601536`
  替换为双子 `67764256`，账面 125→−25，在途 50 未变。双子移出下一组后仍留在棋盘。
  寒冰、火炬和西瓜分别首次记录于 tick 34,982、38,275、44,540。
- 第二局 tick 37,954→37,955，槽 3 在 (0,4) 将主层西瓜 `67829765` 替换为冰西瓜
  `67895325`，账面 175→−25，在途 25 未变。两项升级各消耗原生费用 150、200，
  旧实体消失，新卡扣费后的 1 tick 观测均剩 5,000 冷却。
- [Plant::IsUpgradableTo、UpdateTorchwood](../../src/Lawn/Plant.cpp)、
  [Board::CanPlantAt、MouseDownWithPlant](../../src/Lawn/Board.cpp) 和
  [Projectile](../../src/Lawn/Projectile.cpp) 维持原生逻辑。火炬将同排穿过的普通豌豆
  变为火球，寒冰豌豆先变普通豌豆，另一列火炬才可继续点燃。火球直接命中可解除寒冷。
  火炬不转换西瓜、冰瓜或香蒲尖刺。冰瓜为带减速的溅射投掷，南瓜允许与底座及主层共存。
  这些弹道与伤害描述来自源码，公开观测不导出逐发投射物，未单独测量每次命中或减速。

## 接入及校验

1. [LawnApp::ResetAIEpisode](../../src/LawnApp.cpp) 保留 Task015 的隔离档案和原生
   `PreNewGame`。新 fixture 在 `mSeedChoosing` 返回。初选及阶段间都检查选卡器可操作、
   无在途卡片、无已选卡、无阻塞对话框。棋盘、阳光、地形、旗数和阵容随观测给出。
   `seed_selection.previous` 按上一组顺序保存稳定 ID。候选包含原生价格、可用性、
   使用后冷却、继承冷却和安装时冷却。候选目录附带功能、种植条件及前置关系供模型读取。
   敌人预览未接入，`enemy_preview:null`。另外 33 种档案解锁植物未开放操作。
2. [AIProcess::Session](../../src/Lawn/AIProcess.cpp) 与
   [AIAdventure](../../src/Lawn/AIAdventure.cpp) 在任何拿卡前检查完整形状、局号、版本、
   数量、重复、支持范围、解锁与原生禁用条件。原生 `ClickedSeedInChooser`、飞行动画、
   `OnStartButton`、`CloseSeedChooser` 保持顺序。阶段间同一 Board，空槽期由选卡器按
   身份保存冷却。无强制经济卡、底座或当组前置。人类模式继续使用原生提示框。
   仅在 AI 提交时，[DisplayRepickWarningDialog](../../src/Lawn/Widget/SeedChooserScreen.cpp)
   记录提示键并确认可继续的风险，step 通过 `warning_accepted` 事件返回。执行异常为 fatal，
   不替换卡组。原生种植路径检查南瓜 armor、荷叶 base 或通常的 main 层。
3. [Python 入口](../../scripts/ai/evaluate.py) 通过 `--loadout agent` 选择
   `pool_survival_agent_10`。沿用 [Environment](../../scripts/ai/pvz_ai/environment.py)、
   Runner 和 [LLMAgent](../../scripts/ai/pvz_ai/llm_agent.py)。
   [模型输入](../../scripts/ai/pvz_ai/llm_prompt.py) 采用 `adventure-spatial-v4`、
   `lawn-layers-v2` 和分支标识 `pool-loadout-v1`。选卡返回 `{seeds,n_ticks}`，有序十个
   不同字符串由适配器转换为 [v1 动作](../ai/PROTOCOL_SPEC.md#agent-directed-selection)。
   战斗仅提供当前槽位、在场植物所需规则和全部合法动作，继续返回 `{choice,n_ticks}`。
   两种模型输出均限整数 100–1,000 ticks，取实际剩余预算及阶段边界。无策略推荐或历史拼接。
4. [工程检查](../../scripts/ai/smoke_loadout.py) 在两个真实进程的六个选卡节点核对冻结、
   旧版本、非法等待、少卡、多卡、重复、模仿者、玉米炮、整数槽号、动画期间重选或种植。
   初选另测拒绝未确认的阳光、水路警告。每次拒绝均重新查询并比对完整状态及动作。已冻结的
   两组均未实际触发需确认的警告，真实自动确认事件仍待验证。未进行本版普通模式界面回归。
5. 最终 52 项离线测试通过，含 [选卡专项](../../scripts/ai/test_loadout.py) 的合成响应、
   缺失和重复、禁用项、原组保留、警告事件、短步及直接入场、分层与战斗输入。合成输出
   只验证接口。[独立读取器](../../scripts/ai/read_trajectory.py) 复核四条新轨迹和
   Task015 历史固定组，逐张核对六次选卡共 60 个入场计数与活动状态。对内存副本把第一次
   换槽的冷却加 1，读取器能检出错误。Task012 输入锁只更新三个共享 Python 源文件的哈希。
   离线复查 Task013B、014 的历史请求通过，未增加模型调用。

## 复核与运行

**只读复核，不调用游戏或模型。** 本机日志由 [汇总器](../../scripts/ai/summarize_survival.py)
校验后生成摘要。跨机器可直接查看已入库的小型 JSON，原始日志不随仓库分发。

```sh
python3 -m json.tool scripts/ai/diagnostics/pool_loadout.json
python3 -B -m unittest discover -s scripts/ai -p 'test_*.py'
for f in fixed engineering-1 game engineering-2; do
  python3 -B scripts/ai/read_trajectory.py "logs/task016/$f.jsonl"
  python3 -B scripts/ai/summarize_survival.py "logs/task016/$f.jsonl" --details
done
python3 -B scripts/ai/summarize_survival.py logs/task015/game.jsonl
python3 -B scripts/ai/compare_backends.py followup logs/task013b
python3 -B scripts/ai/compare_backends.py pool logs/task014b/snapshots
```

**构建及新游戏命令。** 以下为本次命令记录，轨迹以独占方式创建。再次运行需新路径和独立预算。
固定组及两条工程命令不调用模型。最后一条会启动真实游戏并尝试 Codex 调用，运行前先核对版本。

```sh
mkdir -p logs/task016
cmake --build build-mac -j 6
python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets --mode pool_survival_normal \
  --agent rule --episodes 1 --max-decisions 100 --max-ticks 5000 --max-seconds 60 \
  --trajectory logs/task016/fixed.jsonl
python3 -B scripts/ai/smoke_loadout.py build-mac/pvz-portable assets logs/task016/engineering-1.jsonl
python3 -B scripts/ai/smoke_loadout.py build-mac/pvz-portable assets logs/task016/engineering-2.jsonl --verify-winter
codex --version
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_normal --loadout agent --agent llm --backend codex --episodes 1 \
  --prompt baseline --max-retries 0 --max-calls 1000 --max-decisions 1000 \
  --max-ticks 180000 --max-seconds 7200 --trajectory logs/task016/game.jsonl
```
