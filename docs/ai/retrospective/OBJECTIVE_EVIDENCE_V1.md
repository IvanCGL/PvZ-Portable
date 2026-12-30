# objective-evidence-v1

离线可复核的事件、端点和汇总格式。只对从空场开始、已指定各段有效前缀的轨迹使用。新数据源需先核实实体编号、层级和支付协议。核心入口 objective_evidence.collect(parts)，parts 依次给出目录和有效局部步数。选卡和战斗都占一步。所有区间引用全局步，查历史原件时按 run、local 回连。时间为游戏 tick，每秒 100 tick。

## 完整档案

- asset_lifecycle 以购买步为键。event 是带原点、价格和原始 ID 的支付事件。ids 保留跨段前缀及变身别名。后缀必须唯一，交接校验类型、占格、血量及层级。变身按同原点、目标种类、模仿标志与唯一前身关联。parents 为同次消耗的前置购买步，chain 为本次支付加前置链，不含仍独立存在的底座。repeat 表示此前有同种同原点付款，不要求同一实体，也不代表维修。
- states 逐次变化记录 [步,tick,类型,层,血量,工作标志,状态,抓取状态]，last 为最后在位端点。exit 为 [首个不在位步,区间起止tick,类别]。shovel 为明确铲除，upgrade 为前置消耗，replacement 为同位替换，departure 依公开离场索引，transient 为一次性类型离场，unknown 不明，present 末端在位。首次观测前已消失时可只有购买事件。未保留攻击者归因，不把消耗类消失等同于技能命中。occupied、working 按左端状态累计观测暴露 ticks，hp_drop 只累加相邻在位端点净下降，不含消失项。
- observer 按 [run,seq,tick,规则,事件,投射物号] 连接有明确实体字段的创建、触发和受击记录，核对原点。仅对已有规则可见，空数组表示无匹配记录。
- spatial_utilization 每格从初始空场记录 timeline [步,tick,占格列表]，每项为 [购买步,层,种类]。used 计算占用并集，empty 为补集。layers、types 为分层、分类型实体时间，允许重叠。多格每格记录占用，paid 和 purchases 仅原点入账。即时消失可能没有占格区间。
- decisions 含操作前余额、在途、可拾取对象、卡包、地形特征、合法集合和实际动作。options 按动作名分组，plant 后接零基槽号，条目为 [对象ID,行,列]，不适用项为空。选卡单列为协议端点，实际卡组在 action，未枚举所有组合。model_ns 是原调用记录，重放留空。
- opportunity_windows.actions 按阶段与动作分组。cards 按实际卡槽记录 uses [步,tick,支付]、legal 连续观测窗口 [首末步,首末决策前tick]、cooldown 冷却数、short 余额低于报价数、neither 两者均否而无位置的端点数。两个限制可同时出现。窗口仅指相邻决策有该动作，不保证相同位置或中间每帧可用。具体位置回查 decisions。
- resource_statistics.ledger 复用 ResourceLedger 的行动后余额、在途、可收取、来源、阶段和全局累计、30/60 秒窗口。另记 global_index、alive、stock 与阶段拾取来源。拾取计在动作起点。现金核对使用余额加在途，购买能力只看余额和合法表。stock 为仍占格的实体链投入，离场不再扣现金。分类沿用 resource_ledger.category，模仿按目标种类计费。stages 按选卡划分，waves 按同阶段连续相同的行动前波号划分。flow 的 active 按起点 playing 计时，rates 按有效秒折算，无有效秒为空。
- plan_evidence 保留明确更新或非简写声明的原始 reply、prior、resolution、确认时间、版本与当步动作。按全局步关联前后 ledger、空间状态和 decisions。版本变化只说明声明更迭，非自然语言目标完成判定。

## 投影

projection 不按价值挑选。所有购买按发生顺序压缩，所有格子行优先，所有选卡按原顺序，所有战略确认从当步到下次确认之前统计。最长连续窗口按端点数，平局取最早。详细列序以与请求同时冻结的 LEGEND 为准。原游戏 JSON 保持原字节。完整索引不随请求发送。零计数表示记录中未见，缺少生产对象映射、逐帧合法性或完整结果证据时，不推算回报、触发率或替代行为收益。
