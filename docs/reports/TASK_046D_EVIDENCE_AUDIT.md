# Task 046D · 提取前可用性审计

基线 e527df7b1f64ccdfce35001af21fe38debcfa2f7。四段均有 game.jsonl、native.jsonl、ledger.json、reviews.json、stages.json、departures.json、removed.json 和 summary.jsonl。前三段有 checkpoints 与 agent-memory，末段从二十二旗副本恢复，没有下一个选卡边界。仅查档，不加载游戏。

|事实|可用性与分辨率|来源与限制|
|---|---|---|
|阶段、动作、时间|逐步可靠|pilot_record.steps 配对 model_call、decision、transition，实际执行后 revision 为全局步。前四段依次取 666、1025、1390、365 步。A 的尾六步由 R 的同一组重放替代，排除未转移请求。|
|实体与空间|支付事件精确，存续为端点|planted、shoveled、plants、board、departures。三次交接分别有 41、50、39 个占格实体，去掉 episode 前缀后 ID 可接续。模仿变身可能换 ID，短命实体可能从未出现于端点。|
|贡献|部分事件有 tick|Observer 的 created 有来源，trigger 有实体，规则覆盖不均。可记录端点血量下降。没有统一的阻挡量、全攻击命中、击杀或保护收益。|
|合法性|仅决策前|legal_actions、seed_packets、选卡协议。保留逐槽费用、冷却与位置。无法保证两次观测间始终合法或替代动作之后仍合法。|
|资金|逐步可靠，部分来源缺失|ledger 和公开阳光对象可核对余额、在途、实际拾取、来源及支付。没有逐株产出 ID 或全量生成和过期流水。未再见不等于过期。无单株回收期。|
|计划|确认时点可查，语义部分可见|reviews、plan_resolution、journal 和战略版本可与同一步状态、后续行动相连。自由文本意图和完成度不能普遍确定。|
|墙钟|局部记录|调用 elapsed_ns 与游戏 tick 不同，重放不产生新决策请求。不能把战斗时长当模型耗时。|

C-E 请求哈希与任务书一致。题给正文串不是有效的 64 位 SHA-256。本地 first_review.txt 与已提交报告均为 1b8a11caeea43602e2b922fbdcbba36af31ea14d2b8c961d72315a587d669222。只核对字节摘要，不以正文作为输入。原件保持不变。
