# Task 047A · 实现、兼容性和下一轮准备

## 接入边界

- scripts/ai/milestones.py 实现声明事件、版本、预测、测量、结算、恢复和有限摘要。[设计说明](TASK_047A_MILESTONE_DESIGN.md)与[历史数据验证](TASK_047A_METRICS_VALIDATION.md)分别记录协议关系和数据核对。
- milestone_pilot.py 是独立入口。沿用初始战略材料、continuous-v1、原有选卡和复查频率。journal_continuation.py 允许新局从零记录诊断，原续段保留原偏移。
- strategy_memory.py 与 agent_memory.py 负责确认后更新及侧车保存。read_trajectory.py 按先前公开前缀验证请求。pvz_ai/codex_cli.py 和 llm_agent.py 只在启用的战略复查添加和拆分辅助字段，动作、选卡、计划、战略核心协议照旧。没有新增策略、游戏代码或默认开关。
- 原始响应由现有隔离后端记录。解析失败保留原文和诊断，旧有效目标不因坏引用被覆盖。辅助字段不触发重新采样。核心无效或存档不一致仍按原流程处理。

## 离线回归

从仓库根目录执行，保持 PVZ_STAGE_TEST_LOG 未设置。

```sh
cd scripts/ai
python3 -B -m unittest test_milestones test_journal_soft test_continuous test_resume_continuous test_resource_ledger test_transport_retry test_agent_memory test_stage_planning test_llm_agent test_codex_cli test_objective_evidence
```

本机 86 项，85 通过，1 跳过，38.676 秒。跳过的是需要主动启用本地原生 worker 的测试。历史测试需本机归档。没有启动真实游戏或真实推理。

| 任务书场景 | 测试及结果 |
|---|---|
| 1–6 | test_selection、test_multiple_topics、test_versions、test_boundary 验证初始战略和目标分离、多主题复合条件、点值及区间与状态、独立预测和战略换版 |
| 7–10 | test_versions 连续调高、调低、替换、放弃，保留原始与后续偏差，旧预测不移植 |
| 11–17 | test_boundary、test_offline_pipeline、test_chain 覆盖两旗进展、四旗交接、到限停止、进入下周期、多周期及中间和边界恢复 |
| 18–22 | test_partial_export、test_auxiliary、test_boundary 及历史重放覆盖战败、中断、未知、元数据缺失、错误版本、动作与版本时间关联 |
| 23–25 | test_chain 核对多格、叠层与工作产能。旧日志导出关闭。原协议和旧连续运行测试通过 |
| 26 | test_stable 追加 500 次空更新后，同一状态的在线摘要不变 |

所有合成目标仅在 test_milestones.py 中以 engineering-test 标记。模拟后端在临时目录重放 666 步，给战略响应附加空数组，动作逐步相同。按两个真实 receipt 重建记忆，恢复后的目标模块与当时快照相同，四旗正常 flag_limit。另用工程声明核对非空历史及预测跨档保存。恢复仍需 FULL、匹配的配置和原始档案。未进行新原生读档，专用启动器仅允许新局。

## 新增上下文

按 UTF-8 字节差实测。游戏输入为 instructions 与 prompt 合计，Schema 按 Python json.dumps 单列。无真实 Token 或耗时增量测量，字节数不能直接换算账单。

| 请求 | 新增正文 B | 新增 Schema B |
|---|---:|---:|
| 初始战略 | 2242 | 0 |
| 历史空声明首次、第二次选卡 | 2256、2399 | 各 46 |
| 历史空声明复查 #97、202、310、519、624 | 2377、2385、2400、2400、2401 | 各 46 |
| 单个工程目标的选卡或计时复查 | 2400 | 46 |
| 历史 659 次普通请求 | 0 | 0 |

有效条目列表最多 3000 B，上周期列表最多 1800 B，仅换周选卡带上期。外层字段、计数和数值另计。大项可能被略去，省略数可见。摘要不随历史版本数线性增长。磁盘侧车、逐步比较和导出计算量会随轨迹和声明增加。模型可能选择暂不声明、遗漏依据或写出无法测量的条件。真实生成合规率、预测质量和对行为的影响尚未知。

## Task 047B 操作说明（本轮未执行）

下一轮获准后，在仓库根目录依次执行。需保留本地规则与候选材料、已认证的兼容 Codex CLI、游戏资源和匹配的 Observer 构建。当前已离线核对候选与规则指纹，logs/task043/build-release/pvz-portable 的 SHA-256 为 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2。输出目录 logs/task047b/ 尚未创建。

```sh
python3 -B scripts/ai/milestone_pilot.py selection
python3 -B scripts/ai/milestone_pilot.py selection --send
caffeinate -i python3 -B scripts/ai/milestone_pilot.py live
```

第一条只冻结。第二条只提交一次独立战略选择。第三条验证该答案和备忘录、Observer 构建与空场，运行单局 Full49、模型自主选卡、gpt-6.2-sol low。启用 continuous-v1、决策知识 1600 B、空间知识与历史、范围、阵型复查、Journal、Observer、checkpoint 和 milestone-v1。游戏上限 1200 次决策、1200 次物理调用、140000 ticks、5400 秒。应用重试为零，通信故障沿用原判定与退避。不得为改进目标重抽。

检查 summary.jsonl 的 interrupted 与 flag_limit、已完成四旗、最后选卡状态及两次存档后方可将退出码 2 认作预期停止。检查 native.jsonl 的同一运行 begin/end。其他停止保留实际原因。不会自动启动下一次选卡或复盘。

| logs/task047b/ 下的路径 | 复核用途 |
|---|---|
| selection/first_review.txt | 首份长期战略、原始周期声明和独立备忘录 |
| game.jsonl、responses/、transport.jsonl | 原始请求、两旗进度、模型实际给出的预测与变更、计划、行动、后继状态和诊断 |
| checkpoints/ | 原生状态和关联记忆，含累计账本及周期历史 |
| milestones.json | 自动导出的 closed、partial、timeline。核对四旗 Actual、初始与有效目标及每次预测的误差 |

若已保存完整轨迹但尚无导出文件，可离线执行 `python3 -B scripts/ai/milestone_pilot.py export`。只处理完整确认行，独占创建，不覆盖已有输出。两旗若没有新预测则保留已有记录或未知。未来复盘可按设计报告的关联键读取，不将结果写入 Agent Memory。
