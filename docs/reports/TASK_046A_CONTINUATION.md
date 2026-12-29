# Task 046A · 同一局四旗接续至十二旗后技术中断

**已完成 12 旗，未自然战败。** 第七次选卡后又确认五步，下一次请求在 90 秒超时。按零重试约束结束，进程退出码 3。没有回档或重新请求，没有独立战败复盘，没有更新跨局经验。

[阶段实景和现金流](TASK_046A_GAMEPLAY_DATA.md) · [战略与行动](TASK_046A_STRATEGY_EXECUTION.md) · [复盘状态](TASK_046A_MODEL_REVIEW.md) · [中断与压力窗口](TASK_046A_DEFEAT_ANALYSIS.md)

## 恢复与可比性

基线 `aa73ea9496ce1e69754738846a1219cb171152a5`。正式链只有一次续跑。单独在临时副本禁用模型与动作验证加载，正式恢复再次核对原生兼容清单、原始状态、标识重映射、Observer 头及第三次选卡输入。未另设种子，原生存档承接随机状态，未用另一分支比较未来随机序列。

|对象|标识或 SHA-256|
|---|---|
|父运行|69209e251d594e768accfa5b9f7adec2|
|父轨迹|5e6ea408ab99ab820a917179356cbf2dbab558d58db9facfa624883d03c15e02|
|四旗档|637df8bcd74b48de69889c3d1ecb07be16b03e8d5a6146e5508f0f84128b22cf|
|子运行|19c69d343213435bb43ec6356da8db85|
|子轨迹|3b4fdc5828999e2fb1bd852b287622c518d814873546525340dd6a5cfbc5fc4d|
|二进制|cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2|
|首次实际输入，canonical JSON|32a37e22fcd9ecaf6d36c40d39b7a8387eaa3e891f088eb069937475c2c9c113|

沿用仓库内 `logs/task043/build-release/pvz-portable`，构建 0.3.1-60-g89948427b67d。结束后复核父轨迹与程序哈希未变。父存档只读。新入口 resume_continuous.py 仅接受指定来源和新目录。重放父档之前全部确认事件，将原侧车缺少的账本明细、资产购买和铲除历史单独封装。剔除新增运行字段、统一重建标记后与原侧车封印相同。恢复时检查事件连续性、账本快照、版本、watch 与空间记录，缺失拒载。原有默认入口不启用新实验。

四旗交接 tick 81977、#666、seed_selection、100 阳光、10 花、6 炮、1 冰、6 车。原策略备忘录、v7、优先于它的 #662 计划、上段反馈、空间历史和敌人预告均核对。近 30 秒收 225 付 900，近 60 秒收 600 付 900。预检输入与首个实际请求一致，未读四旗复盘。#667 选卡确认 v8，新阶段收支均为零，累计仍为收 9525、付 9475。

## 运行与成本

Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol、low，保留最低兼容版本检查及原有只读隔离。Full49、泳池无尽、模型选卡、continuous-v1、原机制知识、阵型评估、空间历史、决策日志与战略复查不变。每阶段选卡外最多三次，战斗计时满 120 秒周期复查，watch 最短间隔 60 秒。使用 caffeinate。续段调用和决策各限 4000、600000 tick、14400 秒，无旗数上限。

|段|游戏请求|确认动作|新增 tick|运行秒|已知输入 token|其中缓存|已知输出 token|
|---|---:|---:|---:|---:|---:|---:|---:|
|父|666|666|81551|2442.65|11327647|2298624|27550|
|子|1032|1031|118316|3724.79|20820563|6357760|48854|
|合计|1698|1697|199867|6167.43|32148210|8656384|76404|

运行秒为两段 elapsed_s 加总，不含中间停留、原战略选择与四旗复盘。超时请求用量未知，逐次加总仅含有回执的动作。应用重试 0。子段 Observer 从 restored=true、tick 81977 和匹配的 run/episode/build 开始，序号 1–15361 连续，结束 tick 200293，lost=0。没有 checkpoint warning。四份子档侧车从确认前缀重建后均匹配，未再次启动原生游戏尝试读子档。

|完成旗数|全局步|版本|checkpoint|
|---|---:|---|---|
|6|883|v10|5f6650cb11e1c66a5393a79fe0b1a0be00fe0139a40a4bdb06dec841f26483ea|
|8|1158|v13|d1879f648bdedf03c2e3d0ee51bf2fd0995121df1fcac9ccbbd63dd8edc7509c|
|10|1459|v16|155ac14f48d16ff57ccf4554a8fb6466e5ea7b74b0df26b8395d0e6dec44ab5a|
|12|1691|v19|fc68bcea2f359d833137183b3c60fe300a5eb41cc69058658e503e4f7915105b|

## 观察结论

模型连续保留了六炮，但先后调整了产能占格和前沿维护。七至八旗腾两格设伞并升级双子，等效产能反而增加。九至十二旗净额连续为负。十一至十二旗出现 21 次公开离场，随后模型引用净耗 650 及前线损失，把恢复陆墙和地刺王降为 DEFERRED。选卡和记忆都反映了这一决定。中断前尚不足以评估新方案成效。

末帧 250 阳光，另有 50 可拾取，累计拾取 24325（天降 4650、植物 19675），支付 24125，初始 50。3 普通、4 双子共占 7 格，等效 11。6 炮、4 冰西瓜、2 菜、1 玉米投手、3 高坚果、17 南瓜、2 伞、8 荷叶，6 车。结果不能证明单一战略因果优势。

## 本地复核

目录为仓库根下的 `logs/task046/` 和 `logs/task046a/`。两段各有 game.jsonl、native.jsonl、summary.jsonl、ledger.json、stages.json、departures.json、removed.json、waits.json、reviews.json、review.html、checkpoints/ 及其 agent-memory/。子段 chain.json 记录父子关系，import.json 为重建侧车，first-input.json 为首请求，reload-windows.json 为原六炮同时恢复区间。ledger 和 reviews 含全局步，其他续段动作局部步加 666，空间历史沿用全局确认点。timeline.html 跨段展示确认动作与最近战略复查，阶段计划的独立更新以决策日志为准。初始选择及四旗复盘原件分别在父目录 selection/ 与 review/。无子段战败复盘材料。

离线复核命令如下，要求本机已保存两段档案。

```sh
python3 -B scripts/ai/continuation_archive.py export
open logs/task046a/timeline.html
cd scripts/ai
python3 -B -m unittest test_resume_continuous test_continuous test_agent_memory test_stage_planning test_strategy_pilot test_codex_cli test_checkpoints test_spatial_history test_decision_journal test_resource_ledger
```

运行前 75 项含 1 跳过，运行后增加真实续段对账和禁止非战败复盘检查，共 76 项，75 通过、1 跳过。复盘入口先验证原生终局，本次未发送。未启动下一阶段。
