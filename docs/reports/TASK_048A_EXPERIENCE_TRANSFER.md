# Task 048A · 跨局经验入口

仅显式调用 `experience_transfer.transfer_config()` 返回配对的 milestone 配置及 FormationReview 配置，供现有 continuous-v1 初始化。未替换旧入口，未启动游戏或模型。本轮使用 experience-transfer-v1、milestone-v1、measurement-v1.1。

## 来源和边界

固定 d686fa14a91df1aa4cb1b22bbca2186b7665b0cc。logs/task047g_r/first_review.txt 与 [提交原文](TASK_047G_R_MODEL_REVIEW.md)、来源提交的同名文件和 [执行记录](TASK_047G_R_EXECUTION.md) 一致，SHA-256 为 `4feb4fd17d8fa5430d481c60ed335c70472282c7b95504f66d54881c622602a0`。本地文件缺失时只接受相同指纹的仓库副本。两份存在但不同、摘要错误、结构异常均报错。

- 第 64–74 行为两标题之间的完整正文，保留空行和原顺序，写入 initial_strategy_memo。新建基础阵型配置，不拼接旧备忘录。对原文中的外部指代不展开。
- 第 76 行数组保留原始字节。白名单 op、id、topic、description、conditions、reason、news、relation、tradeoff、rethink 通过原协议登记 4 次 ADD、6 条条件。forecast 整个子树按 ID 另存，包含 values、basis、uncertainty、change。在线初始 forecasts 为空。
- 只有选卡收到历史正文和中性说明。首次选卡额外按 ID 发送 initial_goal_basis 五个依据字段，便于与 milestones.active 对照，后续不重复旧依据。选卡前校验来源、配置及实际请求，拒绝混入 action_experience、旧配置或首屏目标遗漏。未加载任何其他复盘、诊断或经验库。
- 战斗沿用当前计划和已确认战略。定期复查读取当前有效目标及本局预测。目标操作、战略持久化、临时偏离与原协议一致。换卡时仍可看到原文中的历史设想，不能据此恢复目标或覆盖当前记忆。无法保证模型主观上不受历史措辞影响。新周期只展示原协议的上期实绩，等待模型自行声明。
- 空场独立创建账本、Journal、空间历史、计划和复查状态。恢复时须重用相同配置并加载本局侧车。历史正文不作新局观测，不转成执行器、策略知识或新周期目标。

## 归档

`python3 -B scripts/ai/experience_transfer.py` 只创建新目录 logs/task048a/source，已有目录拒绝覆盖。manifest.json 保存版本、区间、字段及摘要，chapter.txt、declaration.txt 为原始切片，forecasts.json 仅供离线查阅，initial.json 为在线登记，config.json 为成对配置。后续可用输入指纹关联请求、模型声明、Journal 和确认行动，不能仅由一致性判定因果。参见[输入预览](TASK_048A_EXPERIENCE_PREVIEW.md)与[验证](TASK_048A_CONTEXT_VALIDATION.md)。
