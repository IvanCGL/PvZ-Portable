# Task 047C · 执行和归档

## 首次请求

隔离 Codex CLI 0.180.0-alpha.5.1，gpt-6.2-sol，low。一次逻辑请求、一次物理调用、零重试。独立会话指纹与该局初始选择和全部 653 次游戏决策不同。54,781 输入 Token，缓存 0，输出 4,475，后端报告推理 Token 0。耗时 92.139362 秒。无技术错误。无游戏启动、恢复、额外模型调用或经验注入。

|材料|UTF-8 字节|
|---|---:|
|任务、方法、指标、输出要求与图例|8445|
|投影合计（包含 JSON 结构）|99574|
|完整请求正文（含分隔换行）|108020|
|初始原文作为 JSON 字符串|8721|
|分波记录、棋盘、动作和 Journal|35961|
|战略复查及前后测量|21134|
|逐步端点|21866|
|客观证据补表|4197|
|总量 / 分阶段流量|150 / 300|
|资产状态 / 前置 / Observer 计数|2905 / 105 / 52|
|目标 / 重测预测 / 重测结果|573 / 1394 / 284|
|原始结算 / 原始预测|299 / 1420|

## 本机 logs/task047c/

|文件|SHA-256|
|---|---|
|posthoc.json|ea0fb1f3162c5020a9ebbca0b19bd62a18d9de770087b3cba0837dd8f1fa3520|
|method.md|7e1b973dbd3befa386249ff749422c82fa6446bfb5a159294000fd39e4a2abd6|
|projection.json|fe24e29bace7258f4186672f1b181f9db83f993c6dac20adcb940aba4fc60794|
|input.txt|28223c5fce1db8d1765046daadeb09be68dc6ac18024fce535f3e75f84b9649d|
|schema.json|14337715f764bf106ac9aa52156ed081dee25a1dc370b613ed7044265579a446|
|manifest.json|645d20f7f4b0216679a5f484012fcaafbdfb20b284af3389f5db57e36c0e2ab0|
|first_response.json|822e74454186ee323a433e8bf9c1bd22637548351878585a1451434724ce70f3|
|first_review.txt|28a21fce5bdf1315d74adddef34f11464635ebaafbeb9829970f094e3465887e|
|candidate.txt|eecdfcbad2ad918375635bca8261722274de16585add3c7ac72648796d715422|

manifest.json 记录各文件、原归档 679 项及字段大小。request.json、attempt.json、result.json 为配置与首次尝试证据。evidence.json 保留未压缩的派生证据，checks.json 为勾稽结果。输入覆盖 653 步、75 次购买、54 格、两次选卡、8 次复查、10 次计划确认、10 条预测。完整原始轨迹仍在 logs/task047b/。

[首次复盘](TASK_047C_MODEL_REVIEW.md)与首次回答文本逐字节一致。restart-section.md 是重新开始方案与验证假设的原文切片，candidate.txt 保留末节数组，candidate.json 含解析结果、依据、取舍和空场兼容性探针。声明无诊断，均为候选。模型没有另写可直接注入的备忘录。未启动后续实验。

## 离线复核

在根目录使用以下命令。verify 会重新核对原轨迹、原生包、侧车、旧导出、重测及完整请求，禁止覆盖。它依赖同一份本机归档。原始输入或方法变化应报错。

```sh
python3 -B scripts/ai/milestone_review.py verify
shasum -a 256 -c logs/task047c/before.sha256
cmp logs/task047c/first_review.txt docs/reports/TASK_047C_MODEL_REVIEW.md
cd scripts/ai
python3 -B -m unittest test_milestone_measurement test_milestones test_journal_soft test_continuous test_resume_continuous test_resource_ledger test_transport_retry test_agent_memory test_stage_planning test_llm_agent test_codex_cli test_objective_evidence
```

91 项中 90 通过，1 项按原约定跳过（需显式启用原生 worker）。历史逐步复核通过，旧导出字节相同。手工比对的限制和原始 Observer 可补充的事实见[核查报告](TASK_047C_FACT_CHECK.md)。同一局、一次独立复盘，不支持评估不同目标的相对实战效果或预测区间的频率校准。
