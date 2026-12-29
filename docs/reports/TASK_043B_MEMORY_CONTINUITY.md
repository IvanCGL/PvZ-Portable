# Task043B · 持久记忆与存档连续性

**通过五个历史边界的离线一致性检查，并实际加载十旗副本。** 首次选卡输入已在模型调用之前生成，含 v18 的计划正文、上一阶段反馈和 2084 B 修正历史。没有发送输入。没有新开局、游戏动作、模型请求、重新复盘或经验更新。

起点为 ai-dev 的 `4044101a31a0b55f81b37c0712c97f56195ac029`，初始工作区干净。[原始实验](TASK_043_AUTONOMOUS_SPATIAL_GAMEPLAY.md)及其五份存档、旧 sidecar 和轨迹保持原样。原始 game.jsonl SHA-256 为 `8c42df447fb289df449e422edbeeaff233199bc1b1d0451981cf82683217b6f8`。

## 1 · 两次漏记

旧算法只从仍占层的前一帧植物出发。第一步看到 rising 且未占层，暂不认定损失。下一步该 ID 已不在起始占层集合，即使完全消失也没有跟踪对象。新版 public-loss-v2 按 ID 跨步跟踪，兼容同格换株、恢复占格、多步脱层、跨阶段和压扁延迟消失。主动铲除、升级消耗、变形和一次性类别仍排除。多格占用按实体去重。只记录公开事实，不由离场推断攻击者。

|实体（零基）|最后工作|最后占格|首次脱层|确认消失|v1 → v2|
|---|---|---|---|---|---|
|R1 C6 地刺 71434275|#1029|#1029|#1030，tick 118543|#1031，tick 118643|2 → 3|
|R2 C0 双子 70057990|#1272|#1273，已 grabbed|#1274，tick 145099|#1275，tick 145199|0 → 1|

#1165 **实际收到**的是 v1 的两次地刺损失。v2 重算为 #1031、1057、1099。双子事件后没有下一次正式选卡，0 → 1 仅对比十旗边界的两种重建。其余立即压扁事件仍及时记录。端点间未被公开观测捕获的事件、一次性类别的真实死因仍无法还原。

## 2 · 三层状态与校验

1. 原生 pool-repick-v1 不变。boundary.v4、handoff.cbor 和 controller.json 由 manifest 摘要绑定。引擎负责保存游戏进度、棋盘、经济、冷却、随机状态等，公开端点只用于比对。原控制器保存 observation、prior_plan 和 seen_preview。恢复时先重置新 Agent，按已有兼容检查加载，校对新分支公开状态及合法表，重建当前 chooser 预告，再装入辅助状态。
2. 原 Task043 辅助文件由本地 monitor.py 在每次回执后另行生成，仅有聚合计数、当时计划、未结偏离、活动条件与配置，缺少潜在离场与完整链。此次由受验证的父轨迹确认前缀重建，不沿用旧损失数。新文件直接保存累计占用、降血、完整离场和 pending、最近工作端点、前段反馈、动态检索需要的上一步类型及变更标记。新存档在回执写出后从已刷新的文件前缀生成，并与在线 History 核对。使用同文件系统临时文件及硬链接原子发布，目标已存在时拒绝覆盖。
3. 审计层保留计划版本、sites、偏离、条件、命中证据和复查关联。旧 v18 在 #1313 提交，结构化 sites 为空，不能从自然语言推造新位置。#174 的偏离仍为 UNKNOWN。v18 的 gone 条件指向 71893033 号炮，十旗未命中，已有 14 次 RETAIN。恢复后 watch 与可匹配 ID 改到新 episode，原计划文字和已有证据不做全局替换。父存档链及每段步数定位来源，分支局部调用和预算从零计。已命中的条件不会因恢复而再次触发。切换版本和明确复查分开记录。

agent-memory-v1 验证内容摘要、存档 ID、父运行、episode、阶段、旗数、tick、revision、累计步数、已确认计划及事件边界。原生兼容性和文件完整性要求仍在。机制摘要和来源版本用于审计，未增加 CLI、模型或 Git 精确锁定。摘要不能认证恶意重写的本地文件。缺失、损坏、父链错配、未来事件和无效 ID 均有测试。显式要求完整恢复时发生错误即停止，未提交动作。旧档缺文件允许 GAME_ONLY，明确降级的分支没有完整祖先数据。详细选项见[使用说明](../ai/DECISION_JOURNAL.md)。

## 3 · 离线边界验证

路径 A 从头按公开端点顺序累计。路径 B 单独校验相应存档及父轨迹前缀，读至指定 checkpoint_saved 即止，构造独立文件并反序列化。校对完整历史、工作与占用记录、降血、离场、pending、摘要、前段反馈，并对照旧 sidecar 的计划、位置、有效条件、未结偏离和旧版历史。前四个边界另外从恢复状态顺放到下一边界再对比。测试在模拟回执后追加非法尾行，前缀迁移不读取该行。

|旗|确认步|tick|版本|v2 摘要 B|结果|
|---|---|---|---|---|---|
|2|381|44161|v3|948|通过|
|4|688|80350|v5|1061|通过|
|6|926|106882|v10|1360|通过|
|8|1164|132730|v13|1747|通过|
|10|1404|160050|v18|2084|通过|

五个真实边界 pending 都为空。跨存档尚未消失的 ID 通过合成用例验证，未在这五份实档遇到。完整辅助文件约 10–38 KB，不受 3072 B 摘要上限影响。普通战斗不增加累计历史，不发送完整审计索引、观察器数据、复盘或轨迹。

## 4 · 十旗只读实测与限制

沙盒内首次启动报 STARTUP_FAILED，随后在获准环境中用原 Release 和隔离的独立副本完成加载，REBUILT。引擎 `0.3.1-60-g89948427b67d`，未重编或修改 manifest。校验下一阶段 seed_selection、10 旗、1225 阳光、5 车、4 门陆炮、6 冰瓜、2 香蒲、4 普通花和 4 双子。实际恢复 v18，上一阶段收取 4025、支出 3600，预告来自当前选卡状态。

共用正式 prepare_input 和输出 Schema 构造路径，替换了 CLI 环境检查，禁止 generate 和游戏 step。输入包含前十旗确认历史，零组截断，动态机制 1548 B，剩余调用预算 2000。进程正常退出，新增调用、决策、tick 均为 0。检查日志退出原因 inspection_only。没有验证后续实际模型输出、游戏推进、隐藏 RNG 的逐步等价或下一次真实存档写入。新档自动发布、自动发现与首次决策重放使用模拟后端验证。

- 通过 192 项，跳过 1 项需要另起原生加速局的可选 handoff，共 193 项。覆盖 Task041 旧数据、历史算法、存档错误路径、实体映射和日志关联。知识库一致性通过，74 对象、43 规则、463 锚点。
- 原轨迹和五份原生文件校验通过，旧请求完整重建通过。原决策索引 1404 条，含空初态共 19 个版本和 15 段条件。
- 本地证据位于 `logs/task043b/`。boundaries.json、departures.json、migrated/、copy/、inspection.jsonl、native.json、next-input.json 和 next-schema.json 均不提交。游戏实档仍在 `logs/task043/checkpoints/`。
- 续跑条件已具备，仍依赖本机原程序、资源、可信存档及辅助文件。自动保存读取当前分支已确认的文件前缀，长局边界有额外本地 I/O。原生文件和辅助文件分别发布，若两次发布间中断，可从完整回执前缀重建。

## 5 · 复现与后续命令

在仓库根目录进行离线检查。最后一行仅在需要验证原生加载时使用，没有模型请求。

```sh
python3 -B scripts/ai/verify_memory.py
python3 -B scripts/ai/read_trajectory.py logs/task043/game.jsonl --checkpoint-dir logs/task043/checkpoints
(cd scripts/ai && env -u PVZ_STAGE_TEST_LOG python3 -B -m unittest discover && python3 -B -m knowledge.generate --check)
python3 -B scripts/ai/verify_memory.py --native
```

**以下命令仅供下一任务获准后使用，本轮没有执行。** 使用独立输出目录，20 旗为累计上限，其余预算仅适用于子分支，沿用 Task043 配额。已检查文件路径、参数解析和预算构造，拦截在后端初始化之前。未验证届时的模型服务可用性。

```sh
caffeinate -i python3 -B scripts/ai/evaluate.py logs/task043/build-release/pvz-portable assets \
  --mode pool_survival_endless --loadout agent --catalog full49 --agent llm --backend codex \
  --prompt baseline --stage-plan --formation-review --experience scripts/ai/experiences/task037-v1.json \
  --mechanics 1600 --mechanics-version decision --spatial-knowledge --melon-range --decision-journal --spatial-history \
  --resume-checkpoint logs/task043/checkpoints/7ba83b68455085451bff0bb9d6a78c12daffccd2589823f860cba16f7f3f115f \
  --resume-agent-memory logs/task043b/migrated/7ba83b68455085451bff0bb9d6a78c12daffccd2589823f860cba16f7f3f115f.json \
  --resume-memory-mode required --observer logs/task043_continuation/native.jsonl \
  --checkpoint-dir logs/task043_continuation/checkpoints --trajectory logs/task043_continuation/game.jsonl \
  --episodes 1 --evaluation-flag-cap 20 --max-calls 2000 --max-decisions 2000 --max-ticks 300000 \
  --max-seconds 9000 --max-retries 0
```
