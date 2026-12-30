# Task 046A-R · 中断恢复与通信重试

**精确接续 VERIFIED_REPLAY_CONTINUATION。** 原 #1698 恢复成功。随后完成第 22 旗。第十二次选卡请求 #3082 收到完整回答，但原有 journal 校验拒绝了它。没有派发动作，没有重采，没有发生自然战败。最后有效位置正是 #3081 的选卡存档。

[全链数据](TASK_046A_R_GAMEPLAY_DATA.md) · [战略执行](TASK_046A_R_STRATEGY_EXECUTION.md) · [复盘状态](TASK_046A_R_MODEL_REVIEW.md) · [独立核查](TASK_046A_R_DEFEAT_ANALYSIS.md)

## 身份与边界

|项目|值|
|---|---|
|基线|1c223e5ddac4a0afbe4f58d24fe6912f31b3b6b4|
|046 → 046A → R|69209e251d594e768accfa5b9f7adec2 → 19c69d343213435bb43ec6356da8db85 → cb41b94828844857b6b99a93583cbfbd|
|046A 轨迹 SHA-256|3b4fdc5828999e2fb1bd852b287622c518d814873546525340dd6a5cfbc5fc4d|
|十二旗档|fc68bcea2f359d833137183b3c60fe300a5eb41cc69058658e503e4f7915105b|
|logs/task043/build-release/pvz-portable|cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2|
|R 轨迹 SHA-256|d5702b3508713e9ccce9345599a8b2791f26c462609030c651001cdace94e12b|

原 #1698 在 1.761 秒出现 reconnecting，90 秒流超时，进程完成清理，未见 response 或 turn.completed。[前段诊断](TASK_046A_DEFEAT_ANALYSIS.md)。从十二旗独立副本恢复原生存档和完整记忆，未采用 GAME_ONLY。先用临时副本禁用生成验证，正式段在另一个副本再次逐步比较。校验涵盖调用前观测、可用行动及顺序、旧输出解析、请求 ticks、原生事件、每次完整确认观测、计划和下次上下文。实例 ID 按 episode 前缀对应，比较 JSON 值时忽略对象键顺序和数组在 Python 中的元组表示。

|全局步|原操作|请求 / 实走 tick|末 tick|
|---|---|---|---|
|1691|十二旗档 v19|—|198885|
|1692|原选卡 v20|1000 / 608|199493|
|1693|等待|300 / 300|199793|
|1694|收取|100 / 100|199893|
|1695|收取|100 / 100|199993|
|1696|收取|100 / 100|200093|
|1697|收取|200 / 200|200293|

#1697 为 playing、1/20 波、250 可付、0 在途、50 可收，3 普通加 4 双子，6 门满血炮、4 冰、6 车。战略 v20，复查计时 800，watch 为 seen:redeye_gargantuar。近 30 秒收 175 付 0，近 60 秒收 600 付 425。两份轨迹的六个账本端点逐项比对。身份映射后的新输入与旧请求一致，实际用原 wire_input，保留 calls_left_including_this=2969。旧请求和新尝试的输入指纹均为 `78a92c309c4e85a5731af7f72afedec977acf25361e2e1c35727f96adb7fbe25`。

## 重试设计

- 在一次逻辑 decide 内、解析和游戏派发之前调用 Attempts。冻结输入和 Schema，使用相同模型配置，每次新进程、临时目录和隔离上下文。保持原 max_retries=0。每物理尝试 90 秒，退避 3、10 秒，有可解析 Retry-After 时取较长值，受整局期限和物理次数限制。
- 仅在确认进程退出、未见完整消息或完成事件、有明确超时或临时传输/服务证据时重试。HTTP 408、429、500、502、503、504 由结构化状态或明确状态语法识别。拒绝认证、配置、上下文、额度、无依据的数字及已返回回答等。CLI 内部 reconnecting 不启动第二进程。完整回合后异常退出仅允许走原严格解码，不能换答案。
- transport_v1 保留旧 model_call 与 transition 一一审计，再查物理尝试顺序、预算、输入/Schema 哈希、响应标记、失败资格和退避。transport.jsonl 是派发前记录，action_dispatched=false 指记录当刻。最终执行以 game.jsonl 的 decision 和 transition 为准。重试不触及游戏、watch 或记账。
- 物理层为 Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol、low。继承 continuous-v1 全部公开输入与复查节奏、Full49、原生 Observer、自动存档。无旗数上限，未引入新的战略提示。

## 成本与结果

|段|新增物理请求|新增确认步|新增 tick|进程运行秒|
|---|---:|---:|---:|---:|
|046|666|666|81551|2442.65|
|046A|1032|1031|118316|3724.79|
|R|1385|1384|152234|4758.58|
|全局|3083|3081|352101|10926.02|

R 开始时剩余物理 2968、确认步 2969、tick 481684、墙钟 10675.21 秒。Runner 以十二旗为局部起点，summary 的 1391 个逻辑调用槽、1390 个转移和 153642 tick 各含 6 个无推理重放槽及其 1408 tick。墙钟保守包含正式进程的重放时间。全局按 3082 个不同逻辑决策计，含最后拒绝的选卡。第一尝试出现两次未接受，分别为一次可重试超时和一次不可重试输出。跨段通信重试 1 次，退避 3 秒后成功。R 新请求共 1385 个独立会话指纹，内部重连通知 0，前段 1。已知输入 61378267 token，其中缓存 19171200，输出 139921；原超时用量未知，包含最终拒收回答，不含战略选择或复盘。

Observer restored=true，运行和 episode 匹配，tick 198885 到 352527，序号 1–38298 连续，end.lost=0。开头 #1 为 begin，#2 为重放期间的 ready，新增事件从 #3 算。以下存档均无警告，五份记忆从确认前缀重建并比对一致。

|旗|全局步|战略|checkpoint|
|---|---:|---|---|
|14|1948|v22|15e862348a261877677860a6a0e235b4edeea7522dcf101f2539750f7f242f59|
|16|2197|v25|35a0fd8e7a22a95fb55ce2c4693fb5dfa2f254130cc226055abb12ec37166b32|
|18|2495|v28|bb17b620a16f387978d111c79acc0b1ba4e52ba81e81e5e719c990c4ff8dc4ef|
|20|2731|v31|a196ec53d12603a07fc5cfbdbf920108e7122f859bb30b229966323b5acbb662|
|22|3081|v35 + #3081 计划|2847c81eca3d3106d0bddbcb7bcae3fd4093aea266a91564c340d8d7d357cc23|

## 本地复核与限制

仓库下 `logs/task046a-r/` 包含 game.jsonl、native.jsonl、transport.jsonl、dispatch.json（逐次关联最终确认或错误）、summary.jsonl、verified.json、chain.json、ledger.json、reviews.json、waits.json、departures.json、removed.json、stages.json、checkpoints/ 和 checkpoints/agent-memory/。时间线按全局步，实际回放分段。前段在 logs/task046/ 和 logs/task046a/。R 回放头六步仅重放，#1698 起用全局步减 1691。第一次战略原文和四旗复盘分别保留在 logs/task046/selection/ 与 review/。无战败复盘文件。

```sh
python3 -B scripts/ai/recovery_archive.py export
open logs/task046a-r/timeline.html
cd scripts/ai
python3 -B -m unittest test_transport_retry test_resume_continuous test_continuous test_agent_memory test_stage_planning test_strategy_pilot test_codex_cli test_checkpoints test_spatial_history test_decision_journal test_resource_ledger
```

正式前 81 项，80 通过、1 跳过。赛后 82 项，81 通过、1 跳过。覆盖临时故障、上限、非法回答、异常退出、重连、鉴权、单次确认、历史轨迹、重复边界与非战败复盘拒绝。实际只验证了一次跨段超时恢复，其余故障场景依靠离线注入。实跑时外层脚本退出码为 0，内部结果明确为 error；提交版已让外层返回对应错误码，并补强 429 消息中的额度冲突检查。未因此重跑。
