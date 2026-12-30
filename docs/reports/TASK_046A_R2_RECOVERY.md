# Task 046A-R2 · 二十二旗接续与首次自然战败

**完成 23 旗，在下一旗的第 18/20 波原生判负。** 全局 #3446，tick 390722。最后进入房屋的是零基行 0 梯子僵尸。未重开、未回档、未执行后续实验。

[校验修复](TASK_046A_R2_JOURNAL_FIX.md) · [实测数据](TASK_046A_R2_GAMEPLAY_DATA.md) · [战略执行](TASK_046A_R2_STRATEGY_EXECUTION.md) · [复盘原文](TASK_046A_R2_MODEL_REVIEW.md) · [事实核查](TASK_046A_R2_DEFEAT_ANALYSIS.md)

## 恢复类型 AUTHORIZED_NEW_3082

基线 fb6687db5b5fcce26645cd9d62828aede009f505。校验 R 轨迹与父链，复制二十二旗 checkpoint 及 agent-memory，强制完整恢复。临时副本在禁用生成与派发时验证一次，正式副本再次验证。未重放已完成游戏动作。原 #3082 在 CLI 解码期间被拒，没有转移，也没有可恢复回答。依据特例执行了一次新选卡，旧回答内容未知，两者不能视作同一答案。

|对象|ID 或 SHA-256|
|---|---|
|R 运行|cb41b94828844857b6b99a93583cbfbd|
|R 轨迹|d5702b3508713e9ccce9345599a8b2791f26c462609030c651001cdace94e12b|
|二十二旗档|2847c81eca3d3106d0bddbcb7bcae3fd4093aea266a91564c340d8d7d357cc23|
|旧 #3082 输入|c6b0512c4b81056ae7f3d4a5f26ab4c855b6486da342eb15592c71691c84806f|
|新 #3082 输入|79ce2c787798cd94c5363e507d2454ef07fb6b5a512b2cbe6d1582df099ec297|
|相同 Schema|b35bc542385a90382851fa0ba07db258062ae7868efc1bbb3b9c0b8d027f29d8|
|R2 运行|08f9b18cbd9b459c88d7c43f0fbe7ab8|
|R2 轨迹|3875e10f17047fa5ec623641723b196c3ceb23a15cebdf7de2df8c7bcf09f81e|

起点为 #3081、tick 352527、seed_selection、22 旗、25 阳光、六车、三炮、四冰、五普通花一双子。恢复 v35，newer_plan_step=3081，优先使用最新阶段计划。恢复原备忘录、复查计时、watch、账本 3081 笔及历史前缀，空间历史同为 3081 步。新旧请求的 instructions 完全相同。episode 与实体前缀及 JSON 对象序列化次序有差异；映射 ID 后逐项比较请求值和合法动作一致，包括 calls_left_including_this=1585。

新卡组按顺序为向日葵、模仿南瓜、南瓜头、荷叶、高坚果、缠绕水草、樱桃炸弹、火爆辣椒、玉米投手、加农炮。请求 1000 tick，原生阶段切换实际推进 608，确认新计划与 v36。原请求不会成为新决策的依据。

## 运行、成本、隔离

沿用 logs/task043/build-release/pvz-portable，SHA-256 为 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2。Codex CLI 0.180.0-alpha.5.1，gpt-6.2-sol，low，continuous-v1，Full49，自主选卡。保留原始知识、复查机制、隔离、无旗数上限、caffeinate 和每两旗自动存档。通用重试为零，通信最多另两次，90 秒单次，3/10 秒退避。可用物理请求 1583、逻辑决策 1585、329450 tick、5916.63 秒。

|段|物理请求|新增确认步|新增 tick|运行秒|
|---|---:|---:|---:|---:|
|046|666|666|81551|2442.65|
|046A|1032|1031|118316|3724.79|
|046A-R|1385|1384|152234|4758.58|
|046A-R2|365|365|38195|1357.49|
|总计|3448|3446|390296|12283.51|

已扣除 R 六步重放，运行秒为进程 elapsed_s 合计，不含各段间隔、初始战略选择和复盘。两次未转移是 #1698 原超时和 #3082 原拒收。通信层全局重试一次，R2 零次；授权新选卡另计。全局已知游戏输入 68866294 token，其中缓存 21572608，输出 159238，原超时用量未知。R2 输入 7488027，缓存 2401408，输出 19317。R2 Observer 初始 restored=true、运行标识和 episode 匹配，序号 1–11556 连续，end.tick=390722、lost=0。没有新的两旗边界，二十二旗是最后一个历史存档。终局已判负，不应回档。

## 独立复盘与归档

原生 lost / terminal 确认后才生成材料。四段各保留首尾状态、选卡、按波收支与压力、建设和离场、铲除、开炮目标、计划更新、战略复查和车辆状态。按全局步去重后共 12 个选卡阶段、39 次战略复查。保留末段最后 13 个动作前的状态摘要与终局窗口。统一省略单次开炮附加事件、不伴随阶段计划更新的单步日志和逐帧细节。末窗未附 entering_house 字段，不能要求复盘模型直接确认触发者。没有附前次复盘、执行者分析、Observer 或人工建议。

使用原模板、独立会话、同模型与推理强度。输入 267261 字节，SHA-256 为 793a4c56f285fdc8004bfdfd5614e4a19d4f0d12b974f5f3bb4279bc58a3efa4。一次成功，71.30 秒，输入 126342 token，缓存 0，输出 3424。原文 SHA-256 为 3844824905aa7a69878095fa7936af17edf8868768a72d61faa9de5c834b1335，单独逐字节保存，无事实修订。核查在冻结原文之后进行。

本地根目录为 logs/task046a-r2/。game.jsonl、native.jsonl、summary.jsonl、transport.jsonl、dispatch.json、journal.jsonl、responses/、verified.json、chain.json、ledger.json、reviews.json、stages.json、waits.json、removed.json、departures.json、source/ 和 review/ 分别保存实际链条及复盘依据。历史原件仍在 logs/task046/、logs/task046a/、logs/task046a-r/。统一时间线链接分段棋盘，全局步减 0、666、1691、3081 得相应局部步。以下命令只离线复核归档。

```sh
python3 -B scripts/ai/journal_archive.py export
open logs/task046a-r2/timeline.html
```
