# Task 046B · 调用与归档

[设计与全部材料指纹](TASK_046B_EXPERIMENT_DESIGN.md) · [方法](../ai/retrospective/METHODOLOGY_V2.md) · [首次回答](TASK_046B_MODEL_REVIEW.md) · [独立核查](TASK_046B_FACT_CHECK.md)

两次存档均为 Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol、low，超时 300 秒。两份 result.json 的 session_hash 不同。A 只读历史记录，B 一次逻辑请求、一次 CLI 提交，首次成功，正常退出 0，无失败事件或应用层重试。未计量服务内部传输。未提供金额账单。

|方法|输入 tokens|其中缓存|输出 tokens|耗时秒|
|---|---:|---:|---:|---:|
|A 已冻结|126342|0|3424|71.30|
|B retrospective-v2|127024|8832|7306|148.66|

B 比 A 多 682 输入 tokens。缓存计入输入，不能据此推断复用了会话。B 的 reasoning_output_tokens 记录为 0。

|SHA-256|摘要|
|---|---|
|B 请求正文|825f54978f6446f26cb470766395de6fd04caf8500a29b43162d2a6f11543269|
|原始 JSON 回答|9e4451f0433417f35a6c03df8bf251d5729363f688f21c08e0df1df6a94d2c44|
|解码后 review 原文及报告|c01443ab2da4a0603da5db3d343572e83a3aab7bdfd08dac1d9ce096b3d20463|

## 冻结后按原文章节计数

模型自行划出六期，覆盖 #1–310、311–666、667–1459、1460–2197、2198–3081、3082–3446。三项基础维度均出现，末期按事件合写。第七节有四组经验，其中前两组明确写出推翻或修订条件。第八节主实验一项，检验保留一门就绪炮，列出前沿更早突破、费用上升或关键损失未降等反证。没有执行对照。跨期反馈和备选路线可重叠，不拆成独立样本。

## 本地复核

A 位于 logs/task046a-r2/review/。B 位于 logs/task046b/，包含 manifest.json、方法副本、prompt.txt、input.txt、request.json、schema.json、attempt.json、first_response.json、first_review.txt、result.json（含诊断）、check.py、checks.json 和 stats.json。仅提交方法、离线入口、测试和报告。

在原工作区根目录运行以下命令，不调用模型。验证依赖本地冻结档案。15 项测试通过，含原复盘、R2 归档和新输入检查。

```sh
python3 -B scripts/ai/temporal_review.py verify
cmp logs/task046b/first_review.txt docs/reports/TASK_046B_MODEL_REVIEW.md
(cd scripts/ai && python3 -B -m unittest test_temporal_review test_retrospective test_journal_soft)
```
