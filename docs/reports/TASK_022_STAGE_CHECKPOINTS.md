# Task 022 · 泳池无尽阶段检查点

**已验证关闭源进程后，从 2 旗检查点继续自主游戏，新增 2 旗，累计守住 4 旗。第二次保存失败。** 恢复段已到阶段 2 的真实选卡界面，未再询问模型。控制器拒绝了过场期间确认的有效计划，结束分类为技术错误。修复后已用隔离工程进程复测，真实 4 旗局面没有可加载文件。未重开、未启动第三段，也没有从轨迹反推存档。

## Task 022B · 可选记忆与存档完整性

**原两旗存档仍可用，历史四旗局面没有存档。** 本轮从 `17bab3e1` 开始，保留同阶段计划修复和原始两段日志。只调整 Python 控制器、读取和复盘路径。没有新模型调用，也没有续跑自然对局。

- **必须满足** 稳定且未提交的换卡边界、操作已确认、无 pending。四个必需文件须为常规文件且通过摘要与格式检查。程序、平台、工程标记等必须匹配。原生加载后只替换 episode 前缀，完整观察逐字段核对，阳光、冷却和植物均无容差。`controller.json` 必须可解析并含完整观察。目录中额外的普通文件不参与读取或复制。
- **允许降级** 保存和恢复均保留来源为过去或当前阶段的有效确认计划。计划缺失或已清空、格式错误、来源阶段无效、保存时属于其他局，分别记录 `plan_missing`、`plan_invalid`、`plan_stage_invalid`、`plan_episode_mismatch`，有效计划置为 `null`。预告以真实选卡观察为准，缓存缺失或不符记 `preview_rebuilt`。预告未知与空列表仍有区别。控制器观察到预告后，只有对应的模型请求才能证明已经传入。
- **复核结果** 保存成功时警告写入 `manifest.warnings`。恢复保留源回执 `resumed_from`，另记 `checkpoint_import` 的实际记忆与警告。读取器核对源观察、导入值、首次请求与末尾警告汇总，复盘区分成功带警告和失败。校验、写入、加载失败分别记 `checkpoint_validation_error`、`checkpoint_save_error`、`checkpoint_load_error`。历史 `communication_error` 源于当时的本地阶段校验，原始分类不变。

### 本轮验证

1. 14 项检查点单测通过。覆盖同阶段确认、异常计划和预告、首个合成请求、无关文件、必需文件损坏或链接、摘要匹配但 JSON 无法解析、阳光差 1、工程标记不匹配、错误分类和读取器对警告的核对。Python 全套 110 项中 109 项通过，1 项按配置跳过。
2. 隔离工程程序使用合成响应。源进程 76 步、7,447 ticks，在两旗边界保存同阶段计划后关闭。新进程首个选卡请求收到该计划，继续 11 步、1,000 ticks 后按预算停止。源包、回执与两份工程轨迹核对通过。
3. 使用下表中匹配的正式程序，对原两旗包仅做一次加载、观察、关闭。阶段 1、`seed_selection`、tick 41,605、Rev 213、18 株植物、750 阳光、在途 0，计划来源阶段 0，无警告。程序与四个文件的 SHA-256 在检查前后相同。旧两段轨迹及回执校验通过。

以下命令依次为离线单测、隔离工程复测、已有自然包只读检查与历史轨迹复核。工程复测需指定尚不存在的输出目录。后两项读取原两旗证据，均不发送模型请求。

```sh
(cd scripts/ai && python3 -B -m unittest test_checkpoints)
python3 -B scripts/ai/smoke_checkpoints.py logs/task022b/check-new --handoff-only
python3 -B scripts/ai/smoke_checkpoints.py \
  logs/task022/checkpoints/42d27a7c0b8d087548710214f30c19658a1700101ecb180e5bb929996abddfa2 \
  --inspect logs/task022/build/pvz-portable
python3 -B scripts/ai/read_trajectory.py logs/task022/resumed.jsonl \
  --source logs/task022/source.jsonl --checkpoint-dir logs/task022/checkpoints
```

本轮工程证据保存在忽略目录 `logs/task022b/engineering/`。下文保留 Task 022 当时的实验条件与结果。

## 自然验证

两段使用 macOS ARM64、同一正式构建 `0.3.1-29-g863ceab85059`。ChatGPT 登录，Codex CLI `0.179.0-alpha.5.1`，最低版本仍为 `0.177.0`。模型 `gpt-6.2-sol`，推理档位 low，每次独立会话，单次最多 90 秒且受本段剩余时间约束。无预热、应用重试、后备策略或人工接管。场景为原生泳池生存无尽，隔离档案解锁全部 49 项，模型自主十卡，阶段规划开启。

| 段 | 起点旗数 | 新增 | 累计 | 调用 / 决策 / 确认步 | 执行 ticks | Runner 秒 | 结果 |
|---|---:|---:|---:|---:|---:|---:|---|
| A 空场源局 | 0 | 2 | 2 | 213 / 213 / 213 | 41,179 | 738.207 | `interrupted / flag_limit`，退出码 2 |
| B 新进程恢复 | 2 | 2 | 4 | 211 / 211 / 211 | 34,555 | 718.685 | `error / communication_error`，退出码 3 |
| 合计 | 0 | 4 | 4 | 424 / 424 / 424 | 75,734 | 1,456.892 | 两个非终局选卡边界 |

- A 从 tick 426、Rev 0、空场 50 阳光开始。Run `2932b890263d42ae9cf5de548b7cfe68`，episode `ep1`。完成两旗后在 tick 41,605、Rev 213 保存并关闭。A 只发起一次选卡请求。上限为 600 次调用、600 次决策、100,000 执行 ticks、2,400 秒。扣除 A 实耗，B 明确传入 387 次调用、387 次决策、58,821 ticks、1,661.792 秒（向下取到毫秒）。
- B 的 Run 为 `9b91afdb5ce549e28ef00d34b7d52949`，episode 为 `cp9b91afdb5ce549e28ef00d34b7d52949`。首帧保留 tick 41,605、Rev 213、750 阳光、无在途、六辆可用推车、18 株植物及樱桃炸弹 2,510 ticks 继承冷却。恢复后首次决策自行选卡，执行 608 ticks 到 tick 42,213。结束于 tick 76,160、Rev 424、阶段 2、0/20 波、875 阳光、六辆推车可用。两次停止均为 `terminal.done=false`。没有原生胜负，旗数只描述该来源及一个新进程分支。
- A / B 分别记录 3,129,660 / 3,410,821 输入 tokens，9,473 / 9,590 输出 tokens。合计输入 6,540,481，输出 19,063。后端的 `total_tokens` 为空，保留未知。平均每次调用 3.433 / 3.373 秒，共 424 个不同会话摘要，模型调用错误与应用重试均为 0。最后一次错误发生在控制器保存环节。

### 实际记忆与行为

| 段 | 选卡时公开的类型 | 确认顺序 |
|---|---|---|
| A | buckethead、conehead、ducky_tube、normal | sunflower、imitater:sunflower、potato_mine、cabbage_pult、lily_pad、cattail、squash、cherry_bomb、melon_pult、winter_melon |
| B | balloon、conehead、ducky_tube、normal | twin_sunflower、winter_melon、melon_pult、lily_pad、pumpkin、blover、jalapeno、kernel_pult、cob_cannon、cattail |

A 第 212 步确认的阶段 0 计划希望扩大冰西瓜覆盖，保留香蒲并逐步建设经济和玉米炮。A 停止时控制器已观察到下一阶段的气球等预告，该预告首次传入模型是在 B 的调用 1。B 请求中的旧计划四个字段与源包一致，预告绑定到新 episode，剩余调用数为 387。

B 的新计划提出优先升级水路的西瓜投手和后排向日葵。第 2 步在零基 (3, 2) 升级冰西瓜，扣费 300。第 4 步在 (0, 0) 升级双子向日葵，扣费 150。第 96、196、197 步确认玉米炮发射。最后有 6 株冰西瓜、5 株双子向日葵、3 株向日葵、2 株香蒲、2 片睡莲及 2 门玉米炮。A 和 B 分别确认 21 和 25 次计划替换，最长计划分别为 969 和 862 字符。日志支持计划已传入及部分行动与其一致，无法估计对胜率的因果影响。

### 四旗存档失败及修复

B 第 209 步进入阶段 2 时仍为 `stage_transition`。第 210 步模型等待并更新计划，Rev 423 确认，来源阶段已是 2。第 211 步保持该计划并进入阶段 2 的 `seed_selection`。保存前的 Python 检查原来要求计划来源阶段严格早于当前阶段，报 `Invalid committed plan stage`。Runner 把这一校验异常记作 `communication_error`。这条错误没有指向网络、模型或引擎通信故障。校验发生在请求原生写入之前，进程已关闭。保留原日志和停止原因。

Task 022 当时已将 [控制器](../../scripts/ai/pvz_ai/checkpoints.py) 和 [独立读取器](../../scripts/ai/read_trajectory.py) 的来源范围修正为 `0 <= plan_stage <= survival_stage`。当时仍要求计划已确认、无 pending、预告与当前选卡观察一致，并拒绝未来阶段。新增单测和 `logs/task022/engineering/late-plan/` 工程复测。合成响应在阶段计数先增加、选卡器尚未打开时提交新计划，随后保持到边界。源工程进程 76 步保存并退出，新进程第 1 次选卡请求带入同阶段计划并更新，续段 11 步、1,000 ticks。文件与两份轨迹关联校验通过。未用修复后代码再跑自然模型局，不能把工程复测计作真实四旗存档。

### 真实文件与复盘

唯一发布的自然检查点位于 `logs/task022/checkpoints/42d27a7c0b8d087548710214f30c19658a1700101ecb180e5bb929996abddfa2/`。目录名即清单 ID。恢复段结束后再次核对原件，文件 SHA-256 如下。

| 文件 | SHA-256 |
|---|---|
| `manifest.json` | `42d27a7c0b8d087548710214f30c19658a1700101ecb180e5bb929996abddfa2` |
| `boundary.v4` | `262dc7394bc7009eb19346f2f1d50efe1df5ef3a3f9222a71b6b8b236e921e53` |
| `handoff.cbor` | `203dfd6d281b121724a532a74fcdfa97a917c096971c7ad07bf160961bfa4a08` |
| `controller.json` | `74252df309c843ca6d185e385a1209764ff43756aa401486c913017e1dba01bd` |
| 正式程序 | `e6773303cfdd8470d1db54086566e4cb75e383cd767cf0f3aa6ef5e834685ed9` |

`logs/task022/source.jsonl` 与 `logs/task022/resumed.jsonl` 分开保存。两份日志、实际输入重建、回执链接及原检查点哈希均通过读取器核对。复盘页 `logs/review/pvz_review.html` 默认显示恢复段，可切回源局，点击“初始”查看恢复后的棋盘和继承意图。四旗末帧明确标为保存失败。便携摘要增加 75 个快照，原 18 条历史记录内容相同。WebKit 实际检查 20 条记录、735 个快照的切换、植物位置、卡片、预告、计划与来源。完整日志、原生包和 HTML 仅留本地。

## 保存范围与恢复方式

基于 `ai-dev` 的 `863ceab850594b79c4664e1fb00643f4190748cc`。首版只接入泳池无尽、模型自主十卡、`full49-v1`、Codex `--stage-plan`。沿用 v1 通信，新增两个控制程序命令。模型的动作、提示、调用权限和原生玩法不变。

1. [Runner](../../scripts/ai/pvz_ai/runner.py) 在确认 step、提交或丢弃待定计划并记录 transition 后，检查是否刚到新选卡点。必须已守正偶数旗、阶段为旗数的一半、已生成 0 波、尚未提交新卡。引擎同时检查原生场景、选卡器可操作状态、在途卡片和瞄准状态。初选、战斗、过渡、已提交或待确认时都不能保存。先保存再判断累计旗数上限，无隐藏 step。
2. [原生交接](../../src/Lawn/AICheckpoint.cpp) 用 [LawnSaveGame](../../src/Lawn/System/SaveGame.cpp) 写 `boundary.v4`。包含 Board、挑战、各原生对象数组及代次、植物与层、僵尸、弹丸、阳光、推车、地形、卡槽、波次、计时、特效及 Board 随机字段。控制器只用观察作校验。
3. `handoff.cbor` 补存前一组牌、模仿目标、选卡器逐项的原生刷新标记与原始计数、选卡与过场时钟、街景放置标记、AI 身份和计数、部分应用及档案计数、音效变体索引和 [Sexy::Rand](../../src/SexyAppFramework/Common.cpp) 的全局 MTRand 624 个字及游标。保存时检查序列化前后全局随机状态相同。无随机字段进入模型请求。
4. [SeedChooserScreen](../../src/Lawn/Widget/SeedChooserScreen.cpp) 构造时将刷新信息移到 `mChosenSeeds` 并清空有效槽数。[InitSurvivalStage](../../src/Lawn/Board.cpp) 随后更新宽度，实际保存点有十槽但无有效卡。恢复创建隔离档案和新 Board，载入 V4 后从默认 Playing 回到原生入场流程，重建选卡控件时暂时屏蔽空槽，回填原始计数。先恢复街景已放置标记，再预加载和 `StartSeedChooser`，不重新生成预览。最后还原全局随机流。没有重跑 reset、开场或选卡步骤。
5. [Python 控制器](../../scripts/ai/pvz_ai/checkpoints.py) 用 `controller.json` 保存整份公开观察、当前预告与来源、最近确认的意图和来源阶段。已清空计划可为 null。先初始化新 Agent，再载入并按新身份绑定计划与当前公开预告，pending 始终为空。源段看见的预告只有在出现实际模型请求时才标为已传入。计划与棋盘事实在复盘中分开显示。

### 文件、身份与计数边界

在本机忽略的 `logs/` 下写同级临时目录，校验回读后用目录重命名一次发布。目录名是规范化 `manifest.json` 的 SHA-256。清单绑定上述三个文件各自的 SHA-256、平台和架构、程序文件摘要、构建号、工程标记、协议、目录及规划配置、来源和历史支出。仅使用可信的同机检查点与相同资源，摘要不能证明外部文件可信。任何缺件、损坏、版本不符、状态不一致均停止，不自动重开。加载只复制到新进程自己的临时会话，源包不参与原生写入或退出清理。工程版与正式版不能互载。

恢复使用新 run，episode 为 `cp` 加新 run 的 32 位十六进制 ID。原生对象代次保持，实体和占格引用只替换 episode 前缀。tick 与 revision 原值保留，旧请求返回 `STALE_STATE`。实际 load 回复必须与重映射后的源观察逐字段相等，另核对 observe、合法选卡和记忆。首次决策用新实例信息，模型自行提交新卡组和计划。旧轨迹及便携快照缺原生状态，不能直接恢复。

每段独立计数。清单的 `spent` 截至打包时，`history` 记录各父段至保存点的支出。`checkpoint_saved` 带发布后的耗时。扣减本轮共享预算用 `episode_end` 的整段实耗，包含 reset 或 load、行动、保存，按原 Runner 口径排除启动握手及关闭。不同恢复分支不能拼接计分。

## 工程证据与确定性边界

使用独立 `PVZP_AI_FULL_TEST` 构建、预置局面和加速波次。工程命令不请求真实模型。证据留在 `logs/task022/engineering/check1/`。

- [固定动作对照](../../scripts/ai/smoke_checkpoints.py) 经过 80 个确认步骤，在阶段 1、2 旗、tick 7,873、Rev 80 得到 13 株植物。多次保存的原生文件逐字节一致，完整观察和合法操作未变。初选与战斗保存均被拒绝。缺失、损坏和不兼容包均被拒绝。
- 源进程执行固定序列后关闭，再从同一原件先后创建两个独立恢复实例。恢复起点逐字段相同，源包复核不变。原坚果和模仿坚果的继承冷却各为 1,943 和 2,023 ticks。换槽并改模仿高坚果后，三条路径均在 tick 8,481 进入 Playing，模仿槽和原卡分别剩 2,022 和 1,942 ticks。验证南瓜与主植物共格、双格玉米炮同一 ID，并用各实例当前目标 ID 铲除整门炮。
- 选卡 100、等待 100、等待至入场边界（请求 500）、铲除 1、等待 100，实际推进 709 ticks。三条路径两两对照，前五步的完整返回和事件一致。随后增加 12 次各 500 ticks 的等待。源与两个恢复分支首次观察差异均在第 10 步 tick 11,082，两个恢复实例之间首次差异在第 14 步 tick 13,082。均涉及可收集阳光与僵尸，当步事件仍相同。起点恢复和短段继续得到验证，不能据此声称严格确定性。
- 排查时发现预加载可能二次放置街景，已通过恢复顺序解决。另一次恢复后重新保存，仅 V4 的绘制次数和校验值不同。临时逐 tick 追踪还发现一次全局随机游标分叉与 [PlayFoleyPitch](../../src/PvzpLib/PvzpFoley.cpp) 的音效变体抽取次数差异同步。`ep.txt` 与 `cp.txt` 在 tick 10,292 分别记录 3 次和 2 次抽取。可用的音效实例受实际播放进度影响，未迁移音频设备和在播句柄。这是可观察的分歧途径，未证明它解释所有后续差异。没有修改音效、游戏或随机规则，临时追踪已移除。
- 同一脚本另用合成响应驱动真实工程 Runner。源段 76 步、7,447 ticks，先保存再按两旗上限停机。恢复段 11 步、1,000 ticks，按本段 tick 预算停止。读取器核对源回执、分支起点、第一次选卡带入的旧计划、当前预告与后续新计划。两段均标记工程来源，合成调用计数不计入自然验证。

构建和自动化检查通过。标准库测试共 102 项，101 项通过，跳过 1 项需单独指定日志路径的旧原生测试。另行执行了上述两组真实引擎工程验证。未测试跨平台、跨构建、任意 tick 或设备故障下的断电恢复。

## 使用与复核

### 离线读取，不启动游戏或模型

从项目根目录执行。第一条命令核对源局与文件，第二条还把续局首行绑定到源局唯一对应回执。汇总器重新构造模型输入，核对完整提示和顺序。没有本机大文件时仍可用入库的便携摘要重建页面。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task022/source.jsonl \
  --checkpoint-dir logs/task022/checkpoints
python3 -B scripts/ai/read_trajectory.py logs/task022/resumed.jsonl \
  --source logs/task022/source.jsonl --checkpoint-dir logs/task022/checkpoints
python3 -B scripts/ai/summarize_survival.py logs/task022/resumed.jsonl --details
python3 -B scripts/ai/review_loadouts.py --from-json scripts/ai/diagnostics/pool_review.json
open logs/review/pvz_review.html
(cd scripts/ai && python3 -B -m unittest discover)
```

### 隔离工程测试，会启动游戏，不调用模型

工程构建沿用 [Task 020 配置](TASK_020_FULL_PLANT_SUPPORT.md) 的 `-DPVZP_AI_FULL_TEST`。新测试目录必须不存在。测试产物只供工程核对，不能用于正式成绩。

```sh
cmake --build build-mac/full-test -j 6
python3 -B scripts/ai/smoke_checkpoints.py logs/task022/engineering/new-check
python3 -B scripts/ai/read_trajectory.py logs/task022/engineering/new-check/branch.jsonl \
  --source logs/task022/engineering/new-check/source.jsonl \
  --checkpoint-dir logs/task022/engineering/new-check/bundles
```

若只复核已存在的过场修复证据，以下命令不启动游戏。需要重新执行工程场景时，可给上面的工程脚本另传新目录并加 `--handoff-only`。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task022/engineering/late-plan/branch.jsonl \
  --source logs/task022/engineering/late-plan/source.jsonl \
  --checkpoint-dir logs/task022/engineering/late-plan/bundles
```

### 自然运行，会启动游戏并调用 Codex

本次使用 `cmake --build build-mac -j 6` 构建的正式程序。下列两条为本轮实际命令，已有轨迹拒绝覆盖。**重新构建可能改变程序摘要**。本机另留正式程序副本 `logs/task022/build/pvz-portable`，逐字节核过，与检查点目录分开。不含资源，也不入库。若原构建被覆盖，可将命令的程序路径换为此副本，并继续使用原资源。以后实验须另取日志路径，按新回执和实际剩余额度填写第二条命令。

```sh
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_endless --loadout agent --catalog full49 \
  --agent llm --backend codex --episodes 1 --prompt baseline --stage-plan --max-retries 0 --checkpoint-dir logs/task022/checkpoints \
  --max-calls 600 --max-decisions 600 --max-ticks 100000 --max-seconds 2400 --evaluation-flag-cap 2 \
  --trajectory logs/task022/source.jsonl

/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_endless --loadout agent --catalog full49 \
  --agent llm --backend codex --episodes 1 --prompt baseline --stage-plan --max-retries 0 --checkpoint-dir logs/task022/checkpoints \
  --resume-checkpoint logs/task022/checkpoints/42d27a7c0b8d087548710214f30c19658a1700101ecb180e5bb929996abddfa2 \
  --max-calls 387 --max-decisions 387 --max-ticks 58821 --max-seconds 1661.792 --evaluation-flag-cap 4 \
  --trajectory logs/task022/resumed.jsonl
```

普通无恢复、无自动保存的示例命令如下。本轮没有执行这条命令。

```sh
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_endless --loadout agent --catalog full49 \
  --agent llm --backend codex --episodes 1 --prompt baseline --stage-plan --max-retries 0 \
  --max-calls 600 --max-decisions 600 --max-ticks 100000 --max-seconds 2400 --evaluation-flag-cap 2 \
  --trajectory logs/task022/ordinary.jsonl
```
