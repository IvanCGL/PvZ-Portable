# Task 047E · 同局连续执行

基线 `53b2a9aa7941bb13c15298aad65bcd03a9810d62`，ai-dev。从 Task 047D 四旗交接继续一次，完成十二旗并存活。全局 #1654 tick 190155 为 stage_transition，#1655 tick 191079 为 seed_selection，均为 50 阳光、在途 0。正式结算采用后者。interrupted / flag_limit、退出 2 属预期。未作第十三旗选卡、额外模型总结、经验写回或第二次尝试。

## 来源与恢复

- 父运行 `56c462df494d481faef21015f0561fd5`，logs/task047d/game.jsonl SHA-256 `8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c`。子运行 `5bc0a436bffa412ca33401955d8012d0`。全局步 = 624 + 本段确认步，新增请求编号从 625 开始。
- scripts/ai/continue_milestones.py 只加载指定原生包和 agent-memory 副本。required 模式，实际 FULL。读父轨迹已冻结的 formation_review 与 milestone 配置，与原配置逐项比较，排除新预算、CLI 版本与传输偏移。未调用旧目标提取或选战略程序，没有读取 D-R、跨局对照、其他经验或创建新的模型指令。检查首个实际请求的备忘录、上一计划、预告、反馈、空间历史、复查上下文、资源与面板后才允许发送。
- 只读验证使用独立副本。沙箱内原生初始化失败，外部探针首次把进入后端时的本地请求序号误判为 0，调整为 1 并独立要求物理调用为 0。probe-sandbox、probe-counter、probe 均无游戏行动或正式请求。最终探针以 verified 停止，首个正式请求前再次核验。未修改源文件、降低恢复等级或回滚行动。
- #624 tick 73547，4 旗选卡，2750+0，六车，9 普通花、3 双子，等效 15，6 卷心菜、6 冰西瓜、2 炮、2 高坚果、1 南瓜、10 睡莲。v7、Journal、空间和账本 624 步连续。原生恢复按协议重映射 ID。完整前周期结算与源导出一致。4–8 面板无目标、预测和新收入，previous 含全部五项读数。#1077 同理可见七项读数，8–12 从空面板开始。#809、1359 未重置周期。
- 本轮沿用已有运行环境，保留工作区既有修改。引擎 logs/task043/build-release/pvz-portable，0.3.1-60-g89948427b67d，SHA-256 `cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2`。泳池无尽、AI 隔离、Full49、自主选卡、continuous-v1、milestone-v1、measurement-v1.1、decision 1600 B、空间知识与历史、冰西瓜范围、阵型复查、阶段计划、ResourceLedger 和宽容 Journal 不变。

## 运行与计费记录

使用 caffeinate -i 运行单次 live。隔离 Codex CLI 0.180.0-alpha.5.1，沿用最低兼容版本，gpt-6.2-sol / low，单次 90 秒。预算仅扣续段。累计旗数上限 12。

|项目|新增实耗|新增上限|
|---|---:|---:|
|确认决策|1031|2400|
|物理请求|1031|2400|
|推进 ticks|117532|280000|
|墙钟秒|3689.148|10800|

1031 个独立会话指纹。输入 21,715,075 Token（缓存 4,924,288），输出 44,564。应用重试 0，原传输退避 3/10 秒，无实际重试。#1016 唯一 Journal 降级，watch 语法错误，保留原始响应和有效行动、阶段计划，未重问。无存档警告。Observer 首行 restored=true、运行 ID 与初始 tick 匹配，末行 seq 40043、lost=0、tick 191079。续段 52 次炮弹创建。连同父段 1655 步共 201 次购买，核对现金、在位链、前置、逐卡合法窗口与 Observer 来源。

## 存档链

|旗|全局步|tick|战略版本|Checkpoint ID|
|---|---|---|---|---|
|4|624|73547|7|`b24187d028d775bc72f970854747a050bb9d75c935cd1bfcc75775f0f5120e06`|
|6|808|95491|9|`b3c5e8c813f854d9ee4ee5fb2d06d4d9ef8ffcadb1c45777572edbe558f7f507`|
|8|1076|124659|12|`3a6d8aefc7129f7d758e382b5f3c4a2a0e4a0d7c3faca0de25582752901e0374`|
|10|1358|155769|15|`f46fbb1d56059fb6530f37988dd8726a494e61c64e92d313b767569e5275251c`|
|12|1655|191079|18|`a3c9f0433caff7620ae84cef8d76536489f9636ea0a8de7f1f504bede62ab62a`|

本机 logs/task047e/ 下 source/ 为四旗副本，checkpoints/<ID>/ 与 checkpoints/agent-memory/<ID>.json 成对。四份新增原生包验证文件哈希，侧车与父子轨迹重建一致，逐份离线恢复战略、账本与里程碑。第十二旗侧车已有三个结算和空的 12–16 周期。后续研究须使用同构建、该包、侧车和原配置，保留两段轨迹；本轮未做十二旗原生读档试跑。本入口只面向四旗来源，不可用它直接开启下轮。

## 本机材料与核验

- game.jsonl SHA-256 `7876327267b7db21f35ba1b24c5dda589a7ada8ca5334c905d571b2bb0f254d1`，native.jsonl `4a9a0759dddbe5a240a5589f41cdabaa2763789b882d0fab2d5c234cdc75df0a`。原始模型输入及确认状态在 game.jsonl，响应在 responses/，请求审计在 transport.jsonl，另有 preflight、verified、first_input 和 summary。
- review.html 可在 Mac 直接打开，切换 047E 和 047D，分别 1032 和 625 帧，交接边界各显示一次，不重复入账。含 Journal、计划和 Observer 行号；timeline.html 为续段战略视图，步号为局部步。回放已校验帧数与轨迹来源，未进行浏览器逐帧人工检查。
- milestones.json 含三次完整结算及续段逐步实测。reviews、panels、ledger、stages、waits、departures、removed、boards 为 JSON 分表。evidence.json 用 asset_lifecycle、spatial_utilization 和 plan_evidence 关联两段。见[战略分析](TASK_047E_STRATEGY_EVOLUTION.md)、[目标记录](TASK_047E_MILESTONES.md)、[游戏数据](TASK_047E_GAMEPLAY.md)。
- 实战前 25 项通过，实战后 56 项通过。以下离线命令验证链、重建派生证据和回放并运行测试。不会启动游戏或发出决策。

```sh
python3 -B scripts/ai/continuation_evidence.py
cd scripts/ai
python3 -B -m unittest test_continue_milestones test_milestones test_milestone_measurement test_transport_retry test_journal_soft test_agent_memory test_continuous test_resource_ledger test_resume_continuous test_objective_evidence
```
