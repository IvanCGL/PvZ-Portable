# Task 046A-R2 · 辅助声明与核心动作分开校验

工程提交 `767502b8680678090938b523073516e779bbe1ef`。新行为通过本轮 JournalAgent 显式启用。未改提示、发送的 JSON Schema、模型参数、战斗规则、记忆优先级或复查调度。

## 原故障与下游

旧 #3082 有 item.completed、turn.completed、用量和正常进程退出记录。Codex CLI 的 decode 在写入逻辑回答前发现 invalid_journal，实际输出槽为 null。原进程使用独立临时目录，旧运行目录的轨迹、传输审计、派发记录与回放没有可用正文，不能确认原字段或其余内容是否合法。

原路径在 decode 中检查必填集合和 journal_contract.valid，LLMAgent.parse_output 再检查，read_trajectory.check_compact_call 离线再验。后两层仍保持严格。StageMemory 只在确认转移后提交计划。decision_journal 用 relation、reason、tradeoff、resume_when 描述变化，sites 参与位置审计，review 关联已声明条件。watch 同时用于战略计时和审计，因此不允许坏声明创建可触发的规则。checkpoint 侧车会从同一份已确认轨迹重建。

## 本地处理边界

1. 在隔离 CLI 返回完整消息时，仅将助手消息正文与 SHA-256 写入私有实验目录，排除进程流及认证信息，疑似凭证正文不落盘。原文和规范化输出分开保存。
2. 通过原有事件顺序和严格 JSON 解析后，只在显式启用且 Schema 含 journal 时调用 journal_contract.normalize。合法 null、FOLLOW 和对象原样通过。缺字段、类型、枚举、空白、不可打印、长度、坐标及监测语法异常均记录路径。采用整条 null，避免从损坏的复合声明中挑出部分当作模型有效解释。原始正常声明仍保存在本地供对照。
3. 核心字段集合、合法卡组和动作索引、推进区间、阶段计划和战略仍逐层验证，未知额外核心字段也拒绝。仅当其余校验全部通过才计为成功降级。游戏派发仍由 Runner 单独完成。确认前不更新账本、计划或战略。空声明按原 null 处理，不创建 watch 或伪造 FOLLOW。独立有效的新计划照常取代旧计划，旧条件随原生命周期失效。
4. transport_v1 未改。辅助异常不进入重试。离线核对逐次消息哈希、规范化内容、逻辑调用、物理尝试与唯一确认转移。决策索引和复盘仅使用规范化回答。

## 真实命中

|全局步|旗 / tick|异常|确认结果|
|---|---|---|---|
|3082 新分支|22 / 352527|journal.watch，syntax|原选卡及阶段计划生效，v36|
|3416|23 / 387691|journal.watch，syntax|收取阳光，原计划替换生效，v39|

两条都是长度恰为 50 的 gone 规则，末尾含非数字，不能指向实际植物 ID。它们通过旧版通用文本校验，但不符合可识别的监测语法。新检查在这一点更严格。两条声明的其余辅助内容也没有作为有效证据写入记忆，代价是损失了两条日志中的部分可读说明。不能据此逆推旧 #3082 的失败原因。恢复后的长实体 ID 加上 gone 前缀可能超过 50 字，值得后续单独研究，本轮未改协议。

R2 共 365 个回答，363 个没有降级，2 个降级。365 次物理请求、365 次确认，无额外重试。两次降级都同时有独立的有效计划，重放核验中未发现核心动作被替换。R2 未再到达两旗存档边界，降级后存档恢复由历史副本离线测试覆盖。

## 测试和复核

正式前 87 项，86 通过、1 跳过。赛后 89 项，88 通过、1 跳过。覆盖合法声明等价、各种损坏与字段缺失、动作和选卡、无效核心字段、无效 JSON、间接调用计数、确认状态、侧车重建、父链兼容、通信故障测试和复盘输入逐字节复现。

```sh
cd scripts/ai
python3 -B -m unittest test_journal_soft test_transport_retry test_resume_continuous test_continuous test_agent_memory test_stage_planning test_strategy_pilot test_codex_cli test_checkpoints test_spatial_history test_decision_journal test_resource_ledger
```

本机 logs/task046a-r2/ 下的 responses/ 保存受限原始消息，journal.jsonl 逐步关联请求、正文、规范化指纹、路径、降级、计划确认与版本。dispatch.json 和 transport.jsonl 可交叉核对。上述文件均不入库。
