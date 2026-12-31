# Task 047G-R · 全局独立复盘执行档案

[首次回答全文及新局声明](TASK_047G_R_MODEL_REVIEW.md) · [独立核查](TASK_047G_R_FACT_CHECK.md) · [六节点目标比较](TASK_047G_R_GOAL_EVOLUTION.md)

基线 `2872961646d7d567618a392ed26ff647bac4f893`，ai-dev。单次离线直接全局复盘。未启动引擎、恢复存档、派发游戏动作或更改 Agent 记忆。首次回答原文逐字节保存，之后才做候选解析、事实核查与历史比较。候选为四项 ADD、六个条件，milestone-v1、measurement-v1.1 空场解析无诊断。未设置为下一局配置。

## 主体提问全文

```text
你刚刚完成了一次从空场开始、直至自然战败的泳池无尽游戏实验。

本次游戏从已有的初始战略备忘录及阶段性目标开始，过程中可以自主制定和调整执行方案、战略及目标。

请根据完整的游戏记录、最初的战略、历次目标与预测，完成一次独立复盘。

请自主选择你认为重要的问题、发展时期和证据，分析不同决策及其后续影响，评价原有战略假设、目标、预测与实际行动。

哪些判断得到了支持，哪些判断值得重新考虑，哪些问题仍然缺少足够的证据？

如果从空场重新开始一次同类型游戏，你会如何制定下一局的发展战略和阶段性目标？

请说明你的依据、取舍、不确定性，以及哪些未来观测可能使你重新考虑这些判断。

你可以保留原有判断，也可以自主提出其他方案。

第一部分为自主复盘正文，具体内容和组织方式由你决定。

第二部分使用独占一行的标题“## 重新开始的周期声明”，其后仅写下一局首个四旗周期的 milestone JSON 数组原文，不加代码围栏。

按照新的空场独立声明，沿用的目标也以 ADD 重新登记，不引用旧版本。
```

## 投影及边界

主体之后按顺序附[原方法](../ai/retrospective/MILESTONE_REVIEW_V1.md)、measurement-v1.1 的原始声明协议、原中文 JSON 包装要求、图例和单一 JSON 投影。外层 schema 只有 review 字符串，内部周期数组保留在首次回答内。使用 D 实际 memo，核对 #0 与 D inherited.json 相等，不读上局战略生成全文。来源白名单见下表。没有局部模型附录、历史对照、D-R、F、G 的研究结论或用户讨论。F 的旧问题未参与拼接。

复用 layered_review.project_chain。逐步校验确认序号、动作及账本 tick。按同一规则投影三个运行段，保存日常动作字符、逐笔投入与资产链、每段板面、目标操作、预测、确认计划、战略声明和结构化 Journal 的关系、理由、取舍及恢复条件。三段边界不重复记账。时间推进、实收及余额合并连续同值，合法种植槽与可发射动作数保留变化点。每波保留各敌种最近位置对应的行动前样本、各敌种各状态首次样本和连续啃食区间。终局另保留最后决策前后棋盘、车辆、敌情、卡包及原生结果。

|全局步|统计期|行动|购买|开炮|战略|计划|结构化 Journal|预测记录|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|1–624|0–4|624|65|10|7|15|40|8|
|625–1076|4–8|452|67|21|5|5|46|6|
|1077–1655|8–12|579|69|31|6|3|93|8|
|1656–2305|12–16|650|78|36|7|6|87|10|
|2306–2678|16–20 截断|373|44|19|4|21|79|6|

全 2678 步均有动作，共 9 次选卡、323 次购买、117 次开炮、18 次铲除。四次完整结算，最后只列截止观察，删除自动计算的目标达成及期满预测误差。实际完成 17 旗，末波 20，tick 300401，lost。事后统计与意图区分，Observer 只使用按资产创建计数。省略完整逐帧敌人身份、逐格合法表、全程逐卡冷却、逐发归因、单独 FOLLOW、watch 等辅助字段。波内最近不代表整波或任一步的局势。

## 预算与实耗

本机模型目录标称上下文 500000，按 95% 取 475000。预检用 UTF-8 字节数作保守 token 上界并留 30000 余量，按 047F A 的 77553 / 166395 比例估约 18.8 万输入 token。投影 395406 字节，含提问与图例共 403688 字节，无截断。此比例估计不等同分词器实测。

Codex CLI 0.180.0-alpha.5.1，gpt-6.2-sol，low，420 秒上限。一次逻辑、一次物理调用，无应用重采样，首次成功。实际输入 174554 token，缓存 0，输出 7015，合计 181569，后端推理字段 0，无货币账单。142.709 秒收到回答，143.145 秒总耗时。turn.completed 且自然退出 0，stderr 有未分类摘要，无失败事件。

复用 retrospective.submit 的项目外临时目录、只读沙箱、ephemeral、忽略用户配置、禁历史持久化、关闭项目文档、记忆、搜索、Shell、应用、插件与其他工具。仅从标准输入提供此次封存内容。attempt 文件与排他创建阻止重复调用。原始输入、配置、图例、清单、执行诊断、回答及解析留在本机 logs/task047g_r/。audit.json、endpoint_checks.json 是冻结后的核查材料。

## SHA-256

|来源或归档文件|指纹|
|---|---|
|logs/task047d/game.jsonl| `8a7b3c3909d7e1c33f86777a1117e3b528291067b1cd1f0db9cdef6e7c1ee40c` |
|logs/task047e/game.jsonl| `7876327267b7db21f35ba1b24c5dda589a7ada8ca5334c905d571b2bb0f254d1` |
|logs/task047d/memo.txt| `5efb37df6b5fe702698f9c81b5e73cc56826848969befbf5eff97a5bd9e99e2c` |
|docs/ai/retrospective/MILESTONE_REVIEW_V1.md| `7e1b973dbd3befa386249ff749422c82fa6446bfb5a159294000fd39e4a2abd6` |
|logs/task047g/game.jsonl| `94a7e40ced1086861159cd26bf5a4cdb05453df5326fd9d704d36d091584c76a` |
|logs/task047g/milestones.json| `06b6556836c151c28dff7a7b39b75a56d95296d9d3e9396a973e544e69749e24` |
|logs/task047g/evidence.json| `09cae3a9345c4f5b20a268a240bf765674016ade48b2a61899347d04db338144` |
|logs/task047d/inherited.json| `a04c78552b7cbf2dccc74d055794897b4801a2fdc3768d8d5b3de6fc73346a95` |
|method.md| `7e1b973dbd3befa386249ff749422c82fa6446bfb5a159294000fd39e4a2abd6` |
|question.txt| `ab67d39da0557a034ad7243721a6b7c21899379ea91e7f10d1397e4c0a8414b2` |
|prompt.txt| `3543847c0a63794a4a513e362cbc6cbeb81ea1fac4dfbe9afc4c613b085a5e0a` |
|projection.json| `47a1224f8d081ff3dcbc27c9474963f825671e6a1345e13376ec1960ba1ed0fd` |
|input.txt| `89801b7827004fe90638d7b3cfc4b087f966b38414f37539a02b4440112de829` |
|schema.json| `14337715f764bf106ac9aa52156ed081dee25a1dc370b613ed7044265579a446` |
|request.json| `88c874fd9885536d10787752c34f81edf1eab77a98e88e257b0b37484608220e` |
|first_response.json| `5ee896da4a477bf318871d49a1749ba2eee12098ccd1a32c23e2122fd9d40902` |
|first_review.txt| `4feb4fd17d8fa5430d481c60ed335c70472282c7b95504f66d54881c622602a0` |

## 离线复核

首次提交前 14 项通过，原分层五份输入可精确重建。扩展回归 30 项通过。以下不调用模型，需要本机既有归档。

```sh
python3 -B scripts/ai/episode_review.py verify
cmp logs/task047g_r/first_review.txt docs/reports/TASK_047G_R_MODEL_REVIEW.md
cd scripts/ai
python3 -B -m unittest test_episode_review test_layered_review test_transfer_review test_milestones test_milestone_measurement test_survival_milestones test_objective_evidence
```
