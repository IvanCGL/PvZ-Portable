# 决策日志与规划空间事实 v1

[Task042C 验证报告](../reports/TASK_042C_DECISION_JOURNAL.md) · [响应协议](../../scripts/ai/journal_contract.py) · [离线索引](../../scripts/ai/decision_journal.py) · [规划短版](../../scripts/ai/knowledge/spatial.py)

## 使用边界

两个开关均默认关闭。沿用 evaluate.py 的单局分阶段配置（`--agent llm --backend codex --mode pool_survival_endless --loadout agent --catalog full49 --stage-plan --trajectory <新文件>`）。这里只列参数，不启动实验。

* `--decision-journal` 增加 decision-journal-v1 响应契约，可单独使用。仍为同一次生成，无新增重试。只有当前请求包含摘要要求。既有 StageMemory、经验、checkpoint 和行动确认路径不变。
* `--mechanics 1600 --mechanics-version decision --spatial-knowledge` 在原知识预算内启用 planning-space-v1，可与日志组合。不开空间开关仍走旧装配器规则。两个开关都没有自动重新规划、打分或纠错能力。

离线查看已有轨迹（单个有 episode_end 的分阶段 episode，包括正常收尾的异常退出）：

```sh
python3 -B scripts/ai/review_loadouts.py --journal "$TRAJECTORY" --html logs/review/decisions.html
python3 -B scripts/ai/decision_journal.py "$TRAJECTORY" logs/review/index.json.gz
```

索引输出要求新路径。使用已发布快照时可加 `--journal-index`，核对原 JSONL SHA-256、run 和 episode。回放不需网络。原始 JSONL 是本地长期记录，保存输出、提示、公开观测、知识回执和执行链。压缩索引和 HTML 可再生成，仅供研究者使用。短期上下文仍只有原规划与既有观测、反馈等内容。切换 episode 后重新编号，跨 checkpoint 导入只认实际带入的 prior_plan，不续接未结偏离或自动恢复结构化预留。

## 当次声明

模型响应顶层增加必填 journal，值可以是 null（未声明）、字符串 FOLLOW 或严格对象。字段均存在，缺少文本填 null，无位置填 []。FOLLOW 表示正常执行、维护、收集或等条件，ADAPT 表示改变顺序或短期安排而保留目标，DEVIATE 表示暂离并希望恢复，REPLAN 表示主动修改长期目标。INIT 用于初建，UNKNOWN 用于无法分类。系统不从替换计划、结局或阵型反推这些关系。

对象字段为 relation、reason（目的或调整原因）、tradeoff（代价）、resume_when（恢复条件）、sites、watch 和 review。只需可核查摘要。每段文本受 journal_contract.LIMIT 限制，默认 50 个可打印字符。修改契约应同步版本及历史校验。缺少解释保留空值，形状非法按既有错误路径退出。举例（合成，不是实战记录）：

```json
{"relation":"DEVIATE","reason":"临时占用预留空间","tradeoff":null,"resume_when":"原建设条件满足后","sites":[],"watch":null,"review":null}
```

sites 由模型在提交计划时选填至多八个要保留或预留的 {type,row,col}，使用英文植物 ID 与零基原点。非空列表代表本版重点检查范围，不要求覆盖全场。未提供时，阵型文本不变沿用前版目标，否则仅从 target_lineup 完整肯定分句解析陆路、水路、各行、明确列和已知种名。双格炮需要相邻两列，结构化输入只填左格。否定、模糊布局、未识别别名及复杂指代不做语义补全。未知种名或越界炮不参与核对。坐标是声明，不证明可种。

## 从模型调用到确认

先用 read_trajectory.read_episodes 校验合法表、提示关联、环境状态、计划提交和知识回放。再次流读建立索引并校验两次文件摘要。中途截断且缺失完整尾记录的文件不强行修复。

|索引|含义|
|---|---|
|run / episode / sha256 / contract / end|来源、协议与结束原因|
|entries|按调用记录 call、轨迹行、阶段、旗数、tick、revision、before/after、declared、proposed、knowledge ID 和 status。原输入的 mechanics 内可查 fragment、预算、候选和遗漏原因|
|versions|局部数组下标即版本号。起点 v0 为首个 plan_before，可空或来自检查点。每个 committed replace/clear 新增版本，记录提交步、阶段、四字段计划、sites 及 condition 引用。有效记忆若因警告重置，以之后的 plan_before 重新起点|
|deviations / conditions|分别关联原目标及复查条件，均可按起始步定位调用、版本和公开行动|

只有匹配 decision 与 transition 的回执才有步骤号。取消瞄准保留 CANCELLED 和事件，无 actual。后端失败使用错误码，已提议但没有回执为 UNCONFIRMED。pending_plan 仅是未提交内容。CONFIRMED 记录 actual、公开事件、终点、操作和 changed 字段，keep 不产生新版本。funds 为前后 balance + pending，paid 只取种植事件 cost_sun，净变动不等于支出。departures 沿用 combat_changes 排除主动铲除、升级消耗和常见一次性植物，仅说明两端间离场或压扁，无法据此确定攻击者。

以行动前版本计算 overlaps 和 conflicts。双格按全部占格检查，底座、主植、南瓜和叠加层分开，同种原点、升级前置、可复用底座允许重叠。炮与南瓜不能共存。铲除只比对被移除目标，清除其他层不自动认定冲突。FOLLOW 且发生冲突时另标 mismatch。短暂占位也可能有冲突，不代表造成永久损失。无可比目标为 not_evaluable。检查器没有模拟完整合法性、持续时间或所有地形组合。

## 偏离和复查

* 确认 DEVIATE 后，每个冲突原目标开一条 OPEN，记录原版本、临时操作、原因和恢复条件。后续同格种铲链接到 related。之后观察到原种原点恢复工作记 RESTORED。明确 REPLAN 已提交清空，或目标变化且同位置出现替代性冲突目标，记 REVISED。换阶段、调整顺序或含糊省略不会自动结案。不能定位原目标的记 UNKNOWN。OPEN 表示截至最后可见步仍未观察到解决，不能推断主动放弃。
* rethink_if 原文保留风险及条件。连续相同原文沿用起始版本和步号，更换文字、换显式规则或清空结束旧跟踪。watch 可标出一项 `sun>=N`（可支付额）、`seen:英文敌种`（可见敌对实体）或 `gone:植物ID`（建立时存在，后来消失）。只比较后续公开终点，首个满足证据记 MET、observed 和 evidence。MET 只针对标出的子条件，复合句整体、过程中短暂发生及模糊判断仍未知。没有证据保留 UNKNOWN。
* review 仅由模型对进入本步前的条件声明 RETAIN、REVISE 或 DROP。索引独立保存 reviews 和具体行动。一次操作后才出现的证据不能解释同次调用。计划文字变化、证据出现、声明复查、实际采取行动均单独展示，不能自动互证。声明与行动发生矛盾也不改变原回执。

## 空间知识

knowledge.spatial.configure 使用已有规则值、Strategic 池内升起短版及已核实的效果或 facet，生成冻结短版并计入 digest。行集合和红眼门槛取自 spawn.rows、spawn.giant，结合 movement.throw、movement.imp、movement.digger 及 Board、Zombie 选行分支。枚举和摘要仍需在源码变化时人工复核。timing.cob 和 attack.ball 仅采用已确认部分。见报告的源位置和验证表。

初次和阶段选卡优先装入 spawn.rows、spawn.pool、timing.cob，行摘要已覆盖巨人时抑制重复。其他规则仍按原触发条件参与预算竞争，部分使用短版。普通战斗和复盘分析不触发该分支。显式重大规划用 `knowledge.spatial.planning_input(inputs, profile)` 替换原 decision 回执片段，要求原始有回执的公开输入和启用空间的冻结 profile。此函数只组装数据，不调用后端。不会从模型将来会不会修改计划倒推触发。极小预算仍可能遗漏，检查 receipt.omitted 和 omitted_budget。不同摘要可能省略细节，不能用规则预测本局敌人或代替 Task042 的位置先验和真实战损证据。

## 正式轨迹的两个可选输入扩展

`--melon-range` 启用 pool-melon-v1。仅在 plant_rules 含普通或冰西瓜时提供一条基础能力说明。依据 Projectile.cpp 的 IsSplashDamage、IsZombieHitBySplash 和 DoSplashDamage，以及 attack.winter 的 confirmed 部分。适用普通白天泳池，落点行差绝对值最多 1，横向框重叠值须非负，另需伤害类别适用，寒冷受状态与免疫限制。Boss 特判不在此模式。原知识条目仍为 partial。基础能力说明单独计量，不改变 1600 B 动态知识预算。

`--spatial-history` 启用 public-loss-v1。每局 reset 从空统计起步（恢复段也仅计算本段）。首次选卡与普通行动省略。其他选卡在收到模型回答前，从第 1 步至当前已确认步增量汇总，包含全部格从区间起点估计的占用 tick。按种类及完整占格汇总独立离场，保留总数、最近四次的阶段/确认步与压扁或其他离场，另记可见降血区间数和 HP。区分未占层、抓取和压扁，排除主动铲除、升级消耗及变形/一次性类别的离场。不会从未见损失推断安全。

按离场数降序、最近离场降序、种名与位置字典序处理。整个附加 JSON 成员最多 3072 UTF-8 字节，超出即停，omitted 为剩余分组数。history_receipt 位于轨迹元数据，实际内容见 prompt.spatial_history。read_trajectory 在每步确认后重建，并在每次调用核对。summarize_survival 还会重建完整输入。两项均需阶段规划及轨迹，默认关闭。独立兼容性工具 probe_spatial.py 默认仅生成本地输入，不能将兼容性答复当成实战行动。
