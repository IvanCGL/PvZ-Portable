# Task 046C · 执行与成本

[设计和输入指纹](TASK_046C_EXPERIMENT_DESIGN.md) · [经济](TASK_046C_ECONOMY_REVIEW.md) · [阵型](TASK_046C_FORMATION_REVIEW.md) · [操作](TASK_046C_OPERATIONS_REVIEW.md) · [事实核查](TASK_046C_FACT_CHECK.md) · [对照索引](TASK_046C_CROSS_DOMAIN_INDEX.md)

retrospective-v2 + domain-review-v1。各组使用 Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol、low，300 秒上限。顺序 E、F、O。三组 session_hash 互异且均与 A、B 不同。三次均首次成功，自然退出码 0，无应用层重试，无第四次综合调用。物理次数按 CLI 请求进程计，不推测服务内部传输。

|会话|逻辑 / 物理|输入|其中缓存|输出|推理|秒|
|---|---|---|---|---|---|---|
|economy|1 / 1|127034|8832|6296|0|128.521|
|formation|1 / 1|127034|0|9307|0|188.704|
|operations|1 / 1|127036|0|8237|0|167.549|
|C 合计|3 / 3|381104|8832|23840|0|484.774|
|B 历史|1 / 1|127024|8832|7306|0|148.662|

相对 B 的额外输入、输出与串行耗时分别为 254080 tokens、 16534 tokens 和 336.113 秒。缓存包含在输入内，推理列为 CLI 报告值。没有金额账单。三次完整上下文和独立采样改变了计算量，不能把差异全归因于分工，也不能按长度或分期数评优。

## economy · SHA-256

- input_sha256 `16c343bc834fb21d413452a72ea5d5aa34ef752392e887a5915d818d93f87ba0`
- response_sha256 `10f5b340f8877f6266b2f06e1347444b55ca471ba9a7d628eefbe9a7db0803e1`
- text_sha256 `1b8a11caeea43602e2b922fbdcbba36af31ea14d2b8c961d72315a587d669222`

## formation · SHA-256

- input_sha256 `8df52ca7d6524eb3837c74b2ed2b27af059db5bdc60d73b04df53eeb67686c9f`
- response_sha256 `a3a169acc460b7f6670de7785bd64a208869fb64adf3304b5740be0ff8f55c24`
- text_sha256 `f3e02d915d2e484b643c211966d8ca17ebbda6c5e1107c2cb106830fa16e4057`

## operations · SHA-256

- input_sha256 `cb4c4075f034b58dd50af4815478ac0af65afd5eb887dc1d8e4c61847562ffe8`
- response_sha256 `ea6bc955236812ee2aca3350cc75e10961d7c9ebfc8bffe08eba005a2a96376c`
- text_sha256 `ea86b6ceff42f7c211b25f56251736bbdfe172215f63a63cde93db3503537d75`

response 为原始 JSON，text 为 review 解码后的原文，与对应 Markdown 逐字节一致。三个目录 logs/task046c/{economy,formation,operations}/ 分别包含模板、method.md、prompt.txt、input.txt、schema.json、config.json、manifest.json、request.json、attempt.json、first_response.json、first_review.txt、result.json（诊断及用量）。根目录 batch.json、started.json、stats.json 和 audit.py、audit.json 仅本地保留。

以下命令只验证归档与测试，依赖本机冻结材料。17 项离线测试通过，含全批冻结、差异范围、失败隔离、重复提交拦截和历史归档复现。

```sh
python3 -B scripts/ai/domain_review.py verify
(cd scripts/ai && python3 -B -m unittest test_domain_review test_temporal_review test_retrospective test_journal_soft)
```

未运行游戏、修改实时模型输入或写入 Agent Memory。
