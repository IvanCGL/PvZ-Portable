# Task 047G · 十二旗续跑与前瞻核验

**同一局完成 17 旗，在第十八旗第 20 波原生战败。** 全局 #2678、tick 300401。没有回滚、第二局、额外模型复盘或策略写回。

[事前登记](TASK_047G_PREDICTION_REGISTRY.md) · [逐项核验](TASK_047G_PREDICTION_VALIDATION.md) · [战败事件](TASK_047G_DEFEAT_ANALYSIS.md) · [棋盘及经济](TASK_047G_GAMEPLAY.md) · [周期](TASK_047G_MILESTONES.md) · [战略](TASK_047G_STRATEGY_EVOLUTION.md)

## 同局来源与隔离

基线 `26909bc54e376dd52299c2cc4ea56b7f0d86287d`。游戏前独立提交 `58891c6`，登记文件 SHA-256 `463d6a5ca625e22e7e3ce7290b72244e00ab160fd6ee288ed20b3cc7901f998c`。核对 047F 五份原文与基线 Git 对象、已归档回答指纹。研究者清单未进入运行入口。只使用原始任务配置、同局记忆与公开状态，无 D-R、F 复盘、外部经验、新初始化生成或新提示。观察数据只在离线汇总时读取，运行中仅核对 Observer 开头。

|段|run ID|确认步|墙钟秒|游戏模型调用|
|---|---|---|---:|---:|
|D|`56c462df494d481faef21015f0561fd5`|1–624|2146.655|624|
|E|`5bc0a436bffa412ca33401955d8012d0`|625–1655|3689.148|1031|
|G|`9fb7ba66546a49c481327686150f2a7f`|1656–2678|3709.294|1023|

完整游戏三段 Runner 用时约 9545.10 秒，排除实验间隔、离线研究和探针。合计 2678 次游戏调用、9 次选卡、323 次购买，实收 37625、实付 37600，初始 50，终局 75。本段收入 12425，支付 12400。恢复边界资产、余额不重新记账。

## 恢复

continue_milestones.py 抽出共享恢复函数，保留旧入口。survival_milestones.py 校验 D、E 冻结哈希、存档链、原配置与新起点。原生包与配套侧车复制到独立 source，required 模式返回 FULL。原二进制 logs/task043/build-release/pvz-portable，0.3.1-60-g89948427b67d，SHA-256 `cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2`。使用原隔离环境，无原生机制改动。

首次探针错误要求选卡战斗动作非空。环境协议此时 actions 为空，selection 单列。修复验证后核对 49 候选、选 10 与父端点一致。probe-selection 与 probe 均零派发、零物理模型请求。正式首步再次检查 restored、episode、tick、战略、计划、反馈、空间历史、账本、已有三个结算和空 12–16 周期。恢复为 #1655、191079、选卡、50+0、六车、双炮、七冰六行、等效八、v18。首个确认 #1656。未重置 watch、复查或 Journal，轨迹拼接核对原生 ID 后缀、层、位置与血量。

|交接|步|战略版本|checkpoint ID|
|---|---|---|---|
|12 来源|1655|18|`a3c9f0433caff7620ae84cef8d76536489f9636ea0a8de7f1f504bede62ab62a`|
|14|1937|21|`906b6af7273ac46b81a54a31d1a5ef41695d66a181b88b7991fb41deb414dbad`|
|16|2305|25|`1270527d5a777850b260a370698511d43cc47692fecbe6c4539fb2e9e9aeebef`|

两份新增侧车与轨迹重建一致，载入后账本和目标游标匹配，无存档告警。十六旗是最后历史交接，后面已有自然战败，未用它重试。

## 消耗与异常

原 Codex CLI 0.180.0-alpha.5.1，最低 0.177.0，gpt-6.2-sol / low。泳池无尽 Full49 自主选卡，continuous-v1、milestone-v1、measurement-v1.1、decision 1600 B、原阵型、空间、阶段、Ledger、Journal 和知识配置。caffeinate -i。无旗数上限，新增决策和物理调用各 10000，1500000 ticks，54000 秒保护预算。实际 109322 ticks，1023 次逻辑和物理调用，1023 个不同会话指纹。输入 22502542 token，含缓存 7599744，输出 49815。无账单金额。应用重采样 0，transport_v1 单次 90 秒、3/10 秒及 Retry-After，未触发重试。#2237 辅助 watch 不可打印且语法异常，原 Journal 宽容机制降级，动作未重问。退出 0，lost / terminal。

Observer 首条 restored=true，seq 1，末条 seq 37266、tick 300401、lost=0 表示无日志丢失，与游戏判负字段不同。续段 game.jsonl SHA-256 `94a7e40ced1086861159cd26bf5a4cdb05453df5326fd9d704d36d091584c76a`，native.jsonl `216ac0ba7e8db4d5892f030a82689e478d18941a0dfe2a342a1dff596ee0498e`。

## 本地复核

logs/task047g/ 内 review.html 可切换 G、E、D，帧数 1024、1032、625，段内步加标题偏移即全局步。timeline.html 使用统一全局步。帧数与 Journal 哈希已校验，未人工逐帧浏览。原始 game.jsonl、native.jsonl、transport.jsonl、responses/、summary.jsonl、first_input.json、verified.json、preflight.json、checkpoints/ 及其 agent-memory/ 仅留本机。源轨迹在 logs/task047d/ 和 logs/task047e/。

survival_archive.py 只读取已结束的游戏并生成本地派生文件。ledger、stages、departures、removed、reviews、waits、action_windows、boards、milestones、evidence 均为 JSON。action_windows 是决策前样本，cards 每项为实际种类、冷却、价格、合法位置数。全程的实体链、空间归属、卡槽合法窗口和计划证据在 evidence.json。# 为全局步，G 的本地步加 1655。以下命令只做离线复核，首条会重建派生数据和页面。

```sh
python3 -B scripts/ai/survival_archive.py
cd scripts/ai
python3 -B -m unittest test_survival_milestones test_continue_milestones test_milestones test_milestone_measurement test_transport_retry test_journal_soft test_agent_memory test_continuous test_resource_ledger test_resume_continuous test_objective_evidence
```

实战前 58 项测试通过，结束后含全链核查 59 项通过。探针与正式首个完整输入只替换 episode 前缀后逐值相同。两次归档重建均核对 2678 步、9 次选卡、323 次购买和终局现金。既有五处未提交工作区修改留在原处，未随本任务提交。
