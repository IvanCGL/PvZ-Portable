# milestone-v1 自主周期目标

## 权限和时间

模型选择目标、预测和行动。程序只接受声明、维护版本和测量事实。没有默认目标、推荐值、行动门槛、评分或自动改写。每四面确认完成的旗定义一个统计周期。发展时期、战略版本、选卡阶段与此独立。

仅在 continuous-v1 显式配置 milestone 时启用。初始战略回答的「周期声明」节给出首周期操作数组，独立于备忘录。首次选卡可核对和更新。在原有选卡、计时或 watch 复查上附加同一协议，不增加决策。普通动作只沿用战略记忆与计划。模型可选择经济与资源管理、阵型与长期建设、自定主题，也可说明不设目标的理由。

## 声明与关联

以 scripts/ai/milestones.py 的 NOTE、UNITS 为在线协议。复查回答中的 milestone 是包含 JSON 数组的字符串，空数组不变。每项有 op、topic、reason、news、relation。目标带 description、tradeoff、rethink 和 conditions。模型自定 id。周期 end、id、version 联合定位一个声明。

| 操作 | 效果 |
|---|---|
| ADD | 周期内未用过的 id，从版本 1 开始 |
| KEEP | 引用当前 id/version，可单独更新预测 |
| REVISE | 完整重述条件，同 id 增版 |
| REPLACE | 停用所引用的版本，以未用的 new_id 建立新目标 |
| ABANDON | 停用，保留原文及历史比较 |
| SKIP | 记录暂不设定的原因 |

变更需引用有效版本。按数组顺序处理，拒绝过时引用和 ID 复用。预测 forecast.values 与条件等长，每项可为点值、闭区间、布尔状态或 null。basis、uncertainty、change 保存依据、不确定性与变化原因。没有预测就不补值，不跨版本继承。原始事件保留全部字段，条件缺失但有描述时可保存为未测量声明。辅助格式问题记录在 issues，错误项不替换其他有效项。

## 测量注册表

条件为 [指标, 筛选对象, 比较符, 值]。无筛选传空对象。eq、ge、le 为数值比较，差值为实际减声明值。range 为闭区间，区间内差为零，外部为与最近端点的有符号差。布尔状态仅 eq，无数值差。零合法。预测用点或区间误差独立核算。全部条件可测时按逻辑与判定，部分或全不可测分别标 partial 或 unknown，整体 met 为 null。

| 名称 | 单位与定义 |
|---|---|
| balance、pending | 同一观测中的可用阳光、在途阳光，分列 |
| income、spent、net | 确认实收、实付、前者减后者，单位阳光。income 可按 source 的 sky / plant 分组，spent 可按 category 的 economy / offense / defense / infrastructure / consumables 分组 |
| income_rate、spent_rate | 相应流量除以有效战斗秒数，动作前处于 playing 的 tick 差累加后除以 100。无时长为未知 |
| stock | 在位实体历史投入之和，含被升级消耗的前置成本，单位阳光。链不完整时未知 |
| producers、working_producers、equivalent | 经济类在位实体数、其中工作数、账本定义的工作等效单位。等效仅计工作普通向日葵及双子，权重分别为一和二，不等于实收或产量预测 |
| count、working、present | 匹配的独立实体数、工作实体数、是否存在 |
| occupied、empty、rows、cols | 匹配足迹在区域内的并集格数、其补集格数、涉及的不同行数和列数 |
| mowers | 状态为 available 的防线数 |

流量和速率默认从当前周期起算，可用 scope=game 从开局起算。其余为快照。初始资金和继承资产不计收入。分类沿用 ResourceLedger，按实体类型而非意图。主动铲除和被动离场都移出存量，升级前置转入新实体，仍存底座单独计。历史投入不表示重建报价。

count 至 present 这组空间指标支持 type、layer、asset、rows、cols 联合筛选。层为 main/base/armor/overlay，asset 为已观测的公开 ID，跨段按同链实体后缀关联。行列用零基列表，区域为笛卡尔积。多格只要相交就计一次实体，叠层可分别计实体，同格只占一次空间。筛选后的空置仅表示没有匹配足迹，不承诺可种植。组合可用多条件共同描述，不自动解释自然语言关系。

## 结算与恢复

初始声明记在步零。随后 events.step 是决定前观测，decision_step 是确认动作步，strategy 关联确认后的战略版本。确认前不提交该步修改。首次达到旗数记 reached，在对应 seed_selection 或已达边界的终局冻结 actual，先结算再重置周期流量。无需下一步选卡。中途 lost 或 interrupted 只导出 partial，保留未完成状态。未启用的历史导出 enabled=false。

strategy_runtime.milestones 与原侧车一起封存。恢复需匹配配置、初始声明、全局步、周期、账本与战略版本。不得从缺失目标历史的旧档补造声明。在线只见当期简报、有效目标与当前值和最近预测，换周选卡可见上期有效条件及实际值。过长列表按 ID 顺序整项取舍并报告省略数。完整事件、失效版本、历史比较只在本地保存。

扩展指标时一起更新 UNITS、NOTE、Measures 的公开数据来源和 read_metric 的严格筛选分支。先定义单位、时间起点、缺失语义和跨档一致性测试。若改变旧指标含义则升级格式。不得借注册指标引入目标偏好。

## 可选测量器 measurement-v1.1

声明格式仍为 milestone-v1。配置中的 measurement 缺省时按 measurement-v1 恢复历史行为，显式指定 measurement-v1.1 时使用新版筛选和对应协议说明。侧车保留新版标识，恢复时须一致。独立 read_metric、evaluate 默认采用新版，重放历史须用配置选定的版本。事后测量与原在线记录分开保存。

空间与实体指标的 type 可为目录短名、plant. 加目录短名或上述名称的非空数组。只做精确目录匹配。数组取并集，每个实体最多计一次。重复或同义名称不增加数量。空列表、未知项、非字符串或部分无法识别均使整项未知，evaluate 保留诊断，原条件不改写。合法类型当前不存在则为已知零或 false。

working 筛选只接受布尔值，分别匹配公开工作标志真与假。省略时不筛选，rows 和 cols 默认仍为物理足迹。working 指标在筛选后只计工作实体。相关实体缺少可靠布尔标志时，依赖该标志的条件为未知，不影响纯物理统计。工作标志不能证明实际伤害或产出。新旧筛选均遵守区域相交、分层和占格并集口径。
