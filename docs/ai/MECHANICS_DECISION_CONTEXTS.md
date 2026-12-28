# 面向决策的机制检索

[源库](GAME_MECHANICS_KNOWLEDGE.md) 保持 pool-mechanics-v1.1，原七种机制类别用于查证。[decision.py](../../scripts/ai/knowledge/decision.py) 的 RULES 为独立多标签索引。freeze 将分类、依赖、可用短句及摘要版本和原库 manifest 一起固定。源证据从同 ID 的 rules.json 及 facets.json 合并，按 sources.json 在固定提交定位。经验、模型计划和机制事实分开保存。

## 开关与复现

- 不传 `--mechanics` 不注入。单用 `--mechanics 1600` 沿用 Task040，参数 `--mechanics 1600 --mechanics-version decision` 启用新版。游戏端仍要求 full49 Codex、阶段计划和轨迹。复盘同参数适用于 retrospective.py 单轨 steps 或 overview。没有额外调用、输出字段或动作。
- 版本依次为 decision-context-v1、public-opportunities-v1、pool-assembly-v2。旧 pool-assembly-v1 仍使用原函数。未来改变选择语义时保留历史分发函数，新增版本及回放测试。重现历史优先使用对应 Git 提交。
- 请求前只从公开观察、合法动作、StageMemory 同段已见预告和上一步确认信息建立白名单。候选和省略原因在 input.mechanics，模型只收到原 prompt 中新增的 mechanics.note 和 facts。读取器独立重算并逐字比较。复盘仅汇总已记录窗口，未送入经验提炼或跨段请求。Observer 内部事件严格隔离。

## 决策场景和时间尺度

S Strategic 表示多阶段经济、空间和潜在威胁。P Planning 表示选卡、当前阶段的多步建设、冷却和恢复。T Tactical 表示当下攻击、交互、支付和计时。A Analytical 用于复盘，可增加明确标注的待核验问题。多标签表达适用性，实际触发需与当前 signal 的用途相交。每次同 ID 只采用优先级最高的一个版本。

initial 是第零阶段选卡，selection 含重选，stage 为非选卡且尚未出波，combat 为其余战斗。construction 包括重要植物新增、重新可种、炮的前置机会或已确认计划调整等。reconstruction 用植物种类的净减少判断，排除同时出现对应升级的常见消耗。emergency 在敌对身体中心进入左侧两列范围或可见巨人、蹦极、开盒类时成立。这些是检索启发式，不代表实际致命性或损失原因。review 可与上述场景重叠。恢复分支首步缺少前一步时不推断损失。只用计划是否已确认提交，不解析模型自由文本。

## 规则清单

表中四列为基础排序，数字越小越靠前，空缺用 —。触发名对应 demand 函数中的公开信号，原始类别为 ID 前缀。auto 允许按条件自动检索。calculation 只供显式计算和研究，blocked 禁止作为事实。partial 只读 confirmed，hidden 只允许通用静态事实，未知值及本局抽样绝不进入提示。

|规则|S|P|T|A|触发|状态|资格|依赖|
|---|---:|---:|---:|---:|---|---|---|---|
|attack.ball|7|1|2|2|catapult|partial|auto|—|
|attack.cattail|8|6|—|6|cattail|verified|auto|—|
|attack.chew|7|6|5|3|armor|verified|auto|—|
|attack.drive|—|5|3|3|car|partial|auto|—|
|attack.gloom|8|6|—|6|gloom_shroom|verified|auto|—|
|attack.jack|—|4|1|2|jack_in_the_box|verified|auto|—|
|attack.smash|—|4|4|3|giant|verified|auto|—|
|attack.winter|—|4|2|1|winter|partial|auto|—|
|build.cob|4|1|—|2|cob_build|verified|auto|—|
|build.layers|6|5|—|4|layers|verified|auto|—|
|build.replace|—|6|—|5|replacement|verified|auto|—|
|economy.break_even|1|3|—|5|income|verified|auto|—|
|economy.enabled|—|7|6|4|production_change|verified|auto|—|
|economy.growth|—|6|—|6|sun_shroom|verified|auto|—|
|economy.payment|—|7|8|6|payment|verified|auto|—|
|economy.price|4|2|—|4|upgrade|verified|auto|—|
|economy.production|2|3|—|6|income|verified|auto|—|
|economy.shovel|3|3|4|4|space|verified|auto|—|
|economy.sky|9|—|—|9|opening|verified|auto|—|
|interaction.chill|—|4|3|3|cold|partial|auto|—|
|interaction.concurrent|—|—|—|9|pending|pending|blocked|—|
|interaction.freeze|—|5|4|4|ice|verified|auto|interaction.chill|
|interaction.spike|—|6|5|6|spike|verified|auto|—|
|interaction.track|—|6|5|4|zamboni|verified|auto|—|
|interaction.umbrella|6|0|2|2|umbrella|verified|auto|—|
|interaction.vault|—|6|5|5|vault|verified|auto|—|
|movement.bungee|—|2|1|2|bungee|partial|auto|—|
|movement.coordinates|—|—|7|3|geometry|verified|auto|—|
|movement.digger|7|3|2|2|digger|verified|auto|—|
|movement.imp|—|5|3|2|giant|verified|auto|movement.throw|
|movement.imp_window|—|—|—|9|example|verified|calculation|—|
|movement.throw|8|2|1|1|giant|verified|auto|—|
|spawn.bungee|7|5|—|4|bungee|verified|auto|—|
|spawn.giant|7|6|—|7|giant_stage|verified|auto|—|
|spawn.pool|0|0|2|1|pool|verified|auto|—|
|spawn.roster|4|4|—|6|selection|verified|auto|—|
|spawn.rows|7|7|—|7|water_preview|verified|auto|—|
|timing.cob|—|6|1|2|cob|partial|auto|—|
|timing.copy|—|6|—|6|imitater|verified|auto|—|
|timing.mine|—|6|7|6|potato_mine|verified|auto|—|
|timing.packet|5|2|—|5|install|verified|auto|—|
|timing.sun_fade|—|—|9|8|sun|verified|auto|—|
|timing.wake|—|5|6|5|night|verified|auto|—|

## 触发与预算

1. demand 先根据公开信号决定用途。例如同段预告只触发准备知识，预告投篮车且保护伞当前可种时可重提目标原点。出现合法 fire_cob 且有可见僵尸，或上一步确认发射或取消，才触发即时炮时序。可用卡取合法 plant 对应种类，模仿者按目标统计。fresh 表示当前合法、上一步没有同类激活卡，并不证明刚冷却完。
2. spawn.pool 复用原行列参数。长期只描述候选空间和占用，阶段版增加抽取和跳过条件，末波前一波起强制使用含倒计时和冻结检查的版本，复盘补全触发链与证据边界。其余规则优先共享同一短句。派生数值保留假设，不把工程时间样本、小鬼示例或假设性策略改成通则。
3. 排序使用基础值和可解释的场景调整。紧急时 T 减 12，炮时序再减 4，末波池内机制减 3。小鬼可见时提高飞行细节，重建优先规划，重选相对降低通用经济重复。原点、价格、层与替换已有阵型说明时跳过相应条目。按最终数字和 ID 排序，无固定份额。依赖与子项共同试装。每次按 UTF-8 计算完整 JSON 增量，包括分隔符、注记与转义。默认 1600，范围 1..8192。大条目放不下继续试后续完整条目。
4. contexts 保留选择输入，scenes 为场景，candidates 给触发、用途和最终排序，used 标记实际摘要，fragment 是原文。omitted 的 scene 表示场景未匹配，information 表示缺少适用的目标组合或行动信息，duplicate 表示基础说明已覆盖，blocked 和 calculation 表示资格限制，dependency 表示前置缺失，budget 表示单项或所需组合超限，priority 表示排在前面的内容已占用预算。omitted_budget 合并后两类。候选只是检索机会，不表示模型即将采取某动作。

## 维护

先在原库固定规则 ID、模式、验证范围、来源和条件。再在 RULES 登记触发名及四列排序，在 demand 使用公开字段提供信号。在 DEPENDENCIES 登记必要前置，目前限定单层，禁止环和引用不存在的规则。特殊摘要在 extend 编制，沿用原证据，不能缩掉改变含义的条件。更新本表并检查生产、重建、威胁、复盘及小预算样例。Observer 新发现先离线查证原始序号、构建和反例，再经人工源码核对、修订源库与版本、重跑测试。未经验证只保留问题。

从仓库根目录执行以下命令，比较工具要求未注入且无重试的阶段轨迹。只在新目录创建结果，保留历史文件。

```sh
python3 -B scripts/ai/compare_mechanics.py logs/task038/game.jsonl --out logs/task040c/replay-new
python3 -B scripts/ai/retrospective.py logs/task038/game.jsonl --steps 1212 1214 --mechanics 1600 --mechanics-version decision
cd scripts/ai
python3 -B -m knowledge.generate --check
python3 -B -m unittest test_decision_contexts test_mechanics
```
