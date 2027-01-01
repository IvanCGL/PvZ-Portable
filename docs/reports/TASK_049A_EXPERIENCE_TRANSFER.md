# Task 049A · 单代自主经验继承

基线 `f8ffae4cf00c3724dc613a8ac799be2039d0d9d0`。本次只准备配置，未启动新局或调用模型。[信息保留](TASK_049A_EXPERIENCE_FIDELITY.md) · [验证与成本](TASK_049A_VALIDATION.md)

## 从来源到请求

1. 在 [sources](../ai/strategy/sources/) 下新增以来源 ID 命名的 JSON。可参考 [048c-r](../ai/strategy/sources/048c-r.json) 和 [047g-r](../ai/strategy/sources/047g-r.json)。声明实验、复盘、来源提交、仓库报告、完整回答 SHA-256、协议版本以及 chapter 和 declaration 各自的范围与 SHA-256。
2. 每段只选一种定位。bytes 是 UTF-8 字节、零起点、左闭右开。lines 从 1 开始，两端均包含，保留原有行尾。正文和声明按原序且不重叠。依据冻结档案确定范围，清单本身也需审阅。哈希保证复现这段文字，不能判断人工填写的范围在语义上是否完整。
3. scripts/ai/experience_source.py 从指定 Git 提交读取报告并与工作副本核对。解析器不查找标题，不要求固定项数，不连接游戏。首周期接受独立新局 ADD 数组，可为空。沿用 milestone-v1 解析器检查重复 ID、目标与预测，按 measurement-v1.1 校验指标、比较符及筛选。非独立旧版本操作、不支持的字段、不可解析或初始面板无法完整显示的声明会显式失败。不会去除围栏或自动改写目标。
4. `experience_source.transfer_config(source_id)` 返回配对的 milestone 和 formation_review 配置。继承 op、id、topic、description、conditions，保留 reason、news、relation、tradeoff、rethink。离线另存含预测的完整声明和 forecasts.json，传入新局的初始预测为空。原始数组保留顺序，显示仍由现有面板按 ID 排序。
5. 共用 v1 的中性经验说明和输入构造。每次选卡重新校验来源与配置，正文只通过 initial_strategy_memo，依据只在 revision=0 通过 initial_goal_basis 给出。后续复查依本局工作记忆和有效目标。没有 action-level 经验、历史战略叠加、额外提醒或新目标优先级。来源元数据只留在运行配置。
6. 未指定新参数时保留 v1 入口和 048B 原目录保护。显式使用 v2 时要求独立目录，创建前拒绝已有输出，启动前核对归档配对配置，首次发送前检查空场、历史状态、实际面板、来源与 Observer 新局标志。本轮未修改模型、游戏、机制知识或测试之外的决策协议。

## 使用方式

仓库根目录下离线导出示例，需要本地 Git 包含指定提交。输出名须尚未使用。此次准备档案已在 logs/task049a/source/。

```sh
python3 -B scripts/ai/experience_source.py --source 048c-r --output task049a_check
```

以下是未来明确启动 049B 时的实战命令，本轮未执行。沿用 048B 的八旗交接上限、单局、3000 决策、3300 物理请求、400000 ticks、18000 秒。若后续任务指定不同范围，需另行核对预算。

```sh
caffeinate -i python3 -B scripts/ai/experience_pilot.py live --source 048c-r --output task049b
```

将来新增同协议来源只需新增清单和独立输出名。若将来目标过长、出现其他操作格式或协议变化，应先做兼容性检查。v2 不自动改选其他来源，也不替代绑定 048B 的历史续跑工具。
