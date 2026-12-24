# Task 027 · 从自主复盘提炼行动经验

本轮只做了一次独立提炼和离线接入。模型从 [Task026 原因分析](TASK_026_LOSS_CAUSAL_REVIEW.md) 中提炼出五条经验，已保存为 [task026-v1](../../scripts/ai/experiences/task026-v1.json)。默认关闭。没有启动游戏、续局或验证这些建议的实战效果。

## 模型经验原文

以下为首份响应的 `review` 字段，保留全部措辞和换行。

- 橄榄球僵尸带盔穿过普通地刺、逼近炮位时，优先检查该行能否及时拦截。若别路还能撑住，可把爆炸覆盖留给即将近身的一群。
- 多门炮接连发射前，先看下一波近身威胁和应急卡是否就绪。局势允许时可尝试错开发炮，按实际就绪状态安排接力，别把状态计数当作精确倒计时。
- 小丑逼近水路前排或炮位时，连同邻行和炮的两格占位一起评估风险。尽量在它开始爆炸动作前处理，满血南瓜和睡莲也可能一并损失。
- 紧急补防时，把模仿者的变身时间和敌人抵达时间一起算。若来不及生效，优先考虑能立即起作用的手段，临时补甲能否挡住小丑爆炸仍待验证。
- 水路掉炮后，先核对底座、投手和升级的总花费及冷却。若两格难以守住，先补前排，再投入重建。

## 来源和独立消耗

[复盘指南](../ai/RETROSPECTIVE_GUIDE.md) 更新至 `review-method-v2`，由请求明确选择事件复盘或经验提炼。控制器用原始响应和摘要核对 Task026 模型原文，附上原生状态计数、掉血时点、伤害归因和反事实的证据边界。没有附加开发侧战术建议。原局止于第 683 次模型调用超时，游戏尚未判负。

- Codex CLI `0.180.0-alpha.5.1`，`gpt-6.2-sol`，`low`，独立只读会话。上限 120 秒，实际 9.887 秒，1 次请求成功，0 次应用重试，无重连通知。
- 接口记录输入 13,299、输出 293 tokens，缓存输入 0。该用量只属于提炼请求，不能直接用来估算每步增加的 tokens。
- 本地 `logs/task027/distill/` 保留 `input.txt`、`request.json`、`first_response.json`、`first_review.txt`、`experience.json` 和 `result.json`。经验文件记录复盘来源、方法版本、生成配置以及原文、输入、经验正文的 SHA-256。入库副本与本地文件逐字节一致。

## 如何启用

在以后获准的 `scripts/ai/evaluate.py` 命令中，保留原运行参数，按需加上以下选项。

```text
--experience scripts/ai/experiences/task026-v1.json
```

仅支持显式选择一份 Codex 经验。省略即可沿用原输入。`--stage-plan` 独立开关，续玩仍按原约定开启。运行开始时读取并校验一次。每次选卡、战斗和过渡决策都收到相同的 `action_experience` 短文，可按局势调整或忽略。真实观察与合法动作优先，`prior_plan` 仍只代表本局意图。控制器不执行经验中的建议。

有轨迹时，`episode_start.config.action_experience` 保存版本、来源和正文。独立读取器逐次比对，生存汇总按记录重建请求，无需原文件。提炼与[决策输入版本](../ai/PROTOCOL_SPEC.md#action-experience)分开管理，未改变四字段计划或存档格式。

## 离线核对

以 Task025 真实观察和当时的剩余预算重建 Codex 输入。关闭经验的结果逐字段匹配历史记录。开启后，新增正文和一句使用说明，未加入复盘全文、事实核对、版本或来源。公开预告、确认计划、合法动作顺序及输出 schema 均保持一致。

| 确认步 | 状态 | 原输入字节 | 启用后字节 | 增幅 |
|---|---|---:|---:|---:|
| 1 | 20 旗恢复选卡 | 29,251 | 30,280 | 3.52% |
| 2 | 入场后战斗 | 23,617 | 24,646 | 4.36% |
| 607 | 后期战斗 | 35,301 | 36,330 | 2.91% |

正文 305 个 Unicode 码点、887 个 UTF-8 字节。按实际发送的 `instructions`、两个换行和序列化 `prompt` 统计，每份多 447 个码点、1,029 字节，含字段名、换行转义和使用说明。未计 CLI 内部开销和独立的输出 schema。没有为测量增量另发请求。

45 项离线检查通过，跳过 1 项需启动原生程序的验证。模拟运行中途替换经验文件，后续请求与离线重建仍使用原内容。篡改正文或逐步记录会被拒绝。原 Task025 轨迹、父轨迹及保存回执通过核对。原 20 旗包通过匹配程序摘要、兼容字段和文件完整性检查，未执行原生加载。

在仓库根目录可离线复查。历史数据检查需要本机保留的日志。

```sh
(cd scripts/ai && env -u PVZ_STAGE_TEST_LOG python3 -B -m unittest test_retrospective test_action_experience test_stage_planning test_checkpoints test_codex_cli)
python3 -B scripts/ai/read_trajectory.py logs/task025/game.jsonl --source logs/task024/game.jsonl --checkpoint-dir logs/task025/checkpoints
```
