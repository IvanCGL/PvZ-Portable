# Task 047D · 纯目标继承实验

在 ai-dev 的 bbc1e10455631c78aa8d6904be7577ac8a32b445 上完成一局独立空场实验。#624 已完成四旗并交接，六车保留，三项目标五个条件均满足，仍为 v1。[游戏记录](TASK_047D_GAMEPLAY.md)包含两张棋盘、各次复查和全部支付恢复时间。[历史对照](TASK_047D_GOAL_TRANSFER_COMPARISON.md)列出三套条件对两局的核对结果。

## 唯一继承路径

- scripts/ai/goal_transfer.py 验证 047B 的 selection/first_review.txt 及其冻结请求，按原始标题读取战略备忘录。确认 047C 的 candidate.txt 正是 first_review.txt 的末节原文。两份回答和候选数组均校验固定 SHA-256。
- 对三个 ADD 只取 op、id、topic、description、conditions。丢弃 forecast 及其依据、reason、news、relation、tradeoff、rethink 等全部其他字段。旧预测、候选策略和复盘正文没有交给游戏模型。没有生成初始战略，也未修改目标、知识库、经验或奖励。
- 初始登记仍使用原校验器。#0 的三个 metadata absent 诊断来自主动排除以上五个叙述字段，没有补写理由。目标完整登记，预测为空。后续正式声明无辅助异常。模型可按原协议修改、替换或放弃，允许未知预测。模型选择 KEEP 或空数组。
- milestone_pilot.live 通过显式 transfer 参数切换归档及来源，老入口默认不变。新目录独占创建，首次实际发送前验证空场、50 阳光、观察器新局标志、原备忘录、三项条件集合、预测为空、五个读数、无前局计划、无省略及 measurement-v1.1 说明。所有复查面板与公开前缀重建相同。没有额外复查、目标达成提醒或自动动作。
- 实跑后逐项比较首个请求。与 B 相比，解析后的 prompt 只在 milestones 有差异。instructions 仅增加 measurement-v1.1 的筛选说明。mechanics 回执只改变前后字节数。两局 episode 配置只有 milestone 不同。第一次选卡时车辆列表尚空，读数为 0，#1 后正常出现六辆，模型在 #365 才提交确定的车辆预测。

## 条件和成本

|项目|实际配置或结果|
|---|---|
|环境|Pool Survival Endless，隔离 AI 存档，Full49，模型选十张卡，未恢复 checkpoint|
|后端|隔离 Codex CLI 0.180.0-alpha.5.1，gpt-6.2-sol，low，单次超时 90 秒|
|连续规划|continuous-v1、milestone-v1、measurement-v1.1、阶段计划、阵型复查、Journal 宽容模式、ResourceLedger|
|知识与观测|decision 1600 B、空间知识与空间历史、冰西瓜范围、Native Observer、自动 checkpoint|
|预算|单局，1200 决策、1200 物理调用、140000 ticks、5400 秒，四旗交接截止|
|重试|应用重试 0，保留原传输退避 3 / 10 秒，实际重试 0|
|实际调用|624 次逻辑、624 次物理、624 个独立会话指纹，无额外战略、预测或复盘调用|
|Token|输入 10,401,978，内含缓存 2,532,224，输出 26,351|
|时间|推进 73,121 ticks，有效战斗 700.02 秒，决策累计 2133.02 秒，墙钟 2146.65 秒|
|终止|interrupted / flag_limit，退出码 2，交接 seed_selection，未第三次选卡|
|运行 ID|56c462df494d481faef21015f0561fd5|
|二进制|logs/task043/build-release/pvz-portable，0.3.1-60-g89948427b67d，SHA-256 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2|

引擎接口 engine_seed 为 null，未设置种子。预告相同不保证实际随机过程相同。没有重开。Observer begin 的 restored 为 false，end tick 73547，序列共 4920 条，lost=0。无调用错误、Journal 降级、存档警告或需要介入的运行故障。

## 本机证据和复核

全部路径相对于 logs/task047d/。原始输入、响应及证据留在本机。

|文件|内容或 SHA-256|
|---|---|
|source.txt|原候选独立副本 eecdfcbad2ad918375635bca8261722274de16585add3c7ac72648796d715422|
|inherited.json|白名单结果 a04c78552b7cbf2dccc74d055794897b4801a2fdc3768d8d5b3de6fc73346a95|
|memo.txt|原备忘录 5efb37df6b5fe702698f9c81b5e73cc56826848969befbf5eff97a5bd9e99e2c|
|first_input.json|发送前请求 9a17c922c3afed4b8bd6ecb15a73cee760aec59bebeff63fdf38e252dbc3bcbf|
|game.jsonl|8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c|
|milestones.json|5aacd473004881d01a5d85a895c80b8b3e1764361aff37c8846846e9138ecc19|
|native.jsonl|1b7621161e46a661a2fcbc71dd72d95261e8cd5f6e5c6306cb464e64586e9aed|
|transfer.json、preflight.json、summary.jsonl|提取清单、构建、停止摘要|
|responses/、transport.jsonl|逐次回答与通信记录|
|ledger.json、departures.json、stages.json、reviews.json、waits.json、removed.json|账本、离场、阶段、复查、等待和移除记录|
|evidence.json、transfer_audit.json|实体与空间时间线、升级链、合法机会、两局重测、阈值变化、复查前后预测、购买恢复|
|review.html|本机离线回放，共 625 帧|

两旗 #364 战略 v4，checkpoint ID 为 b81b76bb19385eb05120990b28415726c7e9ca26521ec31578495c5fdfa773cc。四旗 #624 战略 v7，ID 为 b24187d028d775bc72f970854747a050bb9d75c935cd1bfcc75775f0f5120e06。原生包位于 checkpoints/，侧车位于 checkpoints/agent-memory/。continuous_archive.verify、read_trajectory.verify_bundles 及 objective_evidence.verify 均通过。校验覆盖原生包哈希、侧车重建、Observer 及收支和前置投入勾稽，不涉及实际读档。

实战入口为 caffeinate -i python3 -B scripts/ai/goal_transfer.py live，已有归档时拒绝创建。仅离线复核可在 scripts/ai 下执行以下命令。实战前 40 项测试通过，实战后扩展至 51 项均通过。历史和实跑测试依赖本机归档。goal_transfer_audit.audit() 只读重建结果，独立脚本独占写文件。

```sh
python3 -B -m unittest test_goal_transfer test_milestone_measurement test_milestones test_transport_retry test_journal_soft test_agent_memory test_continuous test_resource_ledger
```
