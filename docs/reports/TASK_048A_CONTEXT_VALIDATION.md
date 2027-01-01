# Task 048A · 请求与连续性离线验证

## 样本与比较

以 047D 前 624 步的公开状态、合法动作和实际转换为统一夹具，在第 4 旗交接使用 E 的选卡合法列表。仅用中性占位声明模拟新局战略、阶段计划和更新，不使用历史回答作为新局建议。使用实际 CodexAgent.prepare_input、协议和知识注入路径，跳过 CLI 预检，无生成、无游戏进程。后续样本是离线状态测试，不代表新策略实际采取了这些行动。

统计实际发送文本格式 instructions、两个换行及 prompt 的 UTF-8 字节数，不含相同的输出 Schema 和 CLI 封装。对照使用 047D 原配置，在相同模拟声明下计算，首请求与原归档完全相同。

|请求位置|047D 纯目标|048A|增量|
|---|---:|---:|---:|
|首次选卡 #1|32690|36146|3456|
|普通动作 #2|11317|11317|0|
|周期复查 #97|19697|19972|275|
|两旗换卡 #365|38818|41157|2339|
|跨周期 #625|39047|41202|2155|

历史正文 986 字符、2840 B。原始声明 2602 B，紧凑核心目标 948 B，含依据登记 1956 B，按 ID 发送的依据对象 1094 B。成本包含替换旧备忘录和变更目标面板的净差额，各字段并非全部同时发送。实测首屏面板 1233 B。样本未见截断，不能外推到任意后续棋盘或模型实际使用情况。

## 核查

- 新配置首选卡完整显示四个版本 1 目标、六条件、全部原始依据和原文，历史预测未登记。排除切换字段后两组 prompt 一致，普通动作完整请求相同，五种输出 Schema 一致。默认关闭时无需读取复盘文件。
- 首次确认的阶段计划进入普通动作，完整复查按原定时发生。另一路在 #97 用模拟声明调整首项目标至 v2，放弃第二项并持久化新的战略与计划。两旗交接恢复后保留修改，旧依据未重复加入。四旗结算后 4–8 旗没有活动目标，上一期结果未把被放弃项重新登记。独立测试还验证 KEEP 登记新预测不改目标，以及下一周期可独立 ADD。
- 两旗交接模拟 checkpoint 回执，保存校验过的 Agent Memory 侧车，经 required 安装和阶段计划恢复，检查 FULL 与请求语义相同。JSON 对象键顺序允许变化。没有加载原生存档或测试实际游戏进程。来源单字节变更与混合经验配置均拒绝。
- 选卡时空场样本 mowers 为空，#1 确认后才出现六辆可用车。面板计数保留实际观测，不预填历史值。历史章节中的旧局数字、步号及未展开指代也仍可见。
- 62 项离线测试通过，运行下列命令。未发生模型调用，无实际 Token 账单。配置和审计已具备后续实验接入条件，仍须由后续任务显式选择该配置、独立日志目录和运行预算。未开启下一局。

```sh
cd scripts/ai
python3 -B -m unittest test_experience_transfer test_goal_transfer test_milestones test_milestone_measurement test_continuous test_agent_memory test_resource_ledger test_continue_milestones test_survival_milestones test_journal_soft test_formation_review
```

本地 logs/task048a/requests 下 experience、goals_only、modified 分别保存新配置、旧对照、修改分支的 first、ordinary、review、repick、restored、cycle 请求 JSON 和测试侧车。costs.json 包含正文指纹。可在 scripts/ai 运行 `python3 -B -c 'import test_experience_transfer as t; t.compare(t.x.OUT/"recheck")'` 生成新副本，目录须不存在。测试日志见 logs/task048a/regression-final.txt。
