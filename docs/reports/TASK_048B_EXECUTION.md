# Task 048B · 首次跨局经验继承实战

**一局完成八旗。** #1031、tick 119007 到达 seed_selection。进程按 interrupted / flag_limit 返回 2，原生未判负，没有下一次选卡。#1029 首次达到八旗后仍有正常过渡和收款，按交接状态结算。

## 配置和隔离

- 基线 8fd49714dd4d032f514b2748bc21095bf6f3859c，运行 ID `3019da0e59794b9cb07d1480928e524a`。沿用 logs/task043/build-release/pvz-portable，0.3.1-60-g89948427b67d，SHA-256 `cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2`。Pool Survival Endless、Full49、自选十卡、独立 AI 环境，无存档导入、无种子筛选。初始 tick 426，50 阳光，无植物，车辆在确认选卡后出现。
- 新增 scripts/ai/experience_pilot.py，直接使用 transfer_config() 配对结果。首选卡发送前检查来源、实际输入、目标、空预测、无历史棋盘及记忆，核对 Observer begin 的 restored=false。配置对照 048A 冻结文件 SHA-256 `c7be71b72170998e40410a0bff51c33f9c320f9d8d42eabdf8c3f120048d577d`。唯一历史战略来源为 047G-R 首次回答 `4feb4fd17d8fa5430d481c60ed335c70472282c7b95504f66d54881c622602a0`。
- 新局配置指纹 `ae3885c9508c58acfb0549e333fa0b602121d162fc55e508d3b3f32869179e7d`，首请求指纹 `9589850a345a9a77080e32fca0d5a879dff92dc7604c1e7bb15d2798ba420d62`。首请求与轨迹相同，正文、四个目标六个条件及五类依据可见。没有附加旧备忘录、历史预测、研究提示或独立规划请求。
- Codex CLI 0.180.0-alpha.5.1，原最低兼容策略，gpt-6.2-sol / low，原隔离后端独立调用。baseline、continuous-v1、milestone-v1、measurement-v1.1、experience-transfer-v1、decision 1600 B、空间知识和历史、冰瓜范围、阵型与阶段计划、Journal 宽容模式、账本及 Observer 保留。既有未提交的可选经济提示未开启。
- 限制为 3000 决策、3300 物理调用、400000 ticks、18000 秒，单次 90 秒，应用重采样 0，transport_v1 保留 3/10 秒退避。实际 1031 次决策、1031 次物理请求、1031 个不同会话哈希、1031 次确认，零传输重试、零模型错误、零 Journal 降级。推进 118581 ticks，Runner 3422.76 秒（约 57 分 3 秒），决策累计 3395.83 秒。输入 18119910 tokens，其中缓存 5029120，输出 45773，报告推理计数 0，无用量缺失。无额外模型复盘。

## 数据完整性和继续条件

Observer 序号 1–15363，结束记录 lost=0 指丢弃事件数，非游戏胜负。原生完整性校验、轨迹重读、原生包文件校验、侧车前缀重建及战略运行状态恢复检查均通过，checkpoint 无警告。没有实际加载存档启动第二个游戏进程。

|交接|全局步|战略|已结算周期|checkpoint ID|
|---|---:|---|---:|---|
|2|382|v4|0|aba47493dc40d7912fc8dc86fb609cf42b8c3928fc5f54d7c454a36f58a7aa5e|
|4|660|v7|1|d3b1b8dd20982d70eab9995eaa8fb613275cf83622da8e9735ccdd6c18531480|
|6|850|v9|1|ae4f89bd01b2b3ce4f46994b822efd022c049e29188d9c3028328e55493bf19b|
|8|1031|v11|2|d6ae88920dbf14efb5ad622b194db8ec2f04e69ec0f7ed2736c1d05fdb4eab50|

后续具备同局接续材料。需要匹配构建、原配对配置、八旗原生包和 required 侧车，保留已确认调整，按 #1032 接续。当前入口仅支持首次空场，拒绝复用已有目录，不应拿它重开来代替恢复。

## 本地原件

均在 logs/task048b/。source/ 保存历史章节、声明、独立预测与摘要。preflight.json、verified.json、first_input.json、game.jsonl、responses/、transport.jsonl、summary.jsonl 和 native.jsonl 保存运行记录。checkpoints/agent-memory/ 配套同名存档。scripts/ai/experience_archive.py 仅赛后读取轨迹，输出 checked.json、usage.json、ledger.json、waits.json、removed.json、departures.json、reviews.json、milestones.json、stages.json、baseline.json、review.html 与 timeline.html。原始模型回复及游戏文件未提交。

运行前模拟首请求及 10 项测试通过。赛后 48 项测试通过，含真实选卡边界核查、模拟恢复状态拒绝、目标缺失拒绝、转移机制、测量、侧车、Journal、账本及连续战略。测试日志见 tests.txt。无新局或后续任务。
