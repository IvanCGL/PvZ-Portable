# Task 048C · 同局恢复和运行审计

原生结果为 `lost / terminal`，完成 20 旗，在下一旗第 9 波结束。全局 #2723，tick 306301。没有旗数截止、重开、回档或战败复盘。

## 来源与恢复

代码基线 `d06b771e20101c7c24618bcebca5f8ac061c5aec`。父运行 `3019da0e59794b9cb07d1480928e524a`，八旗存档 `d6ae88920dbf14efb5ad622b194db8ec2f04e69ec0f7ed2736c1d05fdb4eab50`。父 game.jsonl SHA-256 为 `26b3dc9891059f47805199335a485a49c9c5e5602e81a97094e6155ce0a8e44e`。子运行 `cabcfb7cfcc547d7bf59f83183be374c`。

使用独立副本和 required 模式，原生存档与侧车核验通过，实际恢复 FULL。探针在发送前停止，0 次物理调用、0 步行动。正式首次发送前再次核对 seed_selection、49 选 10、#1031、tick 119007、2500+0 阳光、折算 15、50 格、六车、v11、有效阶段计划、上一阶段反馈、敌情、空间历史和账本。目标游标与账本均至 1031，已关闭 4、8 两个周期，上一周期三项目标均可见，当前 8–12 周期为空。正式 #1032 请求摘要为 `e350f815f9abb006cbc044327686fbea68d0d8e4eddfb9687adb771c2c97285a`。归档时复核父轨迹及存档和侧车副本。

## 配置与消耗

沿用 task043/build-release/pvz-portable，版本 0.3.1-60-g89948427b67d，SHA-256 为 `cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2`。泳池无尽、Full49、隔离 Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol low。continuous-v1、experience-transfer-v1、milestone-v1、measurement-v1.1、decision 1600 B、空间历史、阵型复查、阶段计划、Journal 宽容及 Native Observer 均沿用父配置。新增入口只支持此父局，分开限制逻辑决策和物理调用，复用原有恢复和归档工具。运行用 caffeinate 防休眠。

|段|确认决策|物理请求|运行秒|输入|其中缓存|输出|
|---|---:|---:|---:|---:|---:|---:|
|B|1031|1031|3422.76|18119910|5029120|45773|
|C|1692|1693|5882.54|39567974|12825088|85897|
|合计|2723|2724|9305.30|57687884|17854208|131670|

本段推进 187294 ticks。安全上限分别为 10000 步、11000 物理请求、1500000 ticks、54000 秒。#2168 辅助 journal.watch 语法降级，核心动作有效。#2640 首次 api_timeout，未得到完整回答，transport_v1 退避 3 秒后成功，未重复行动。应用层重采样 0。新段已报推理 token 27，超时未报用量不估算。Observer 恢复 begin 与新运行匹配，end 序号 65127，丢失事件计数 0。无 checkpoint 警告。

## 新增存档与证据

|旗|全局步|tick|战略版本|checkpoint ID|
|---|---:|---:|---:|---|
|10|1250|144877|14|71939e2567fae56f5e902f76cad66a0c5ed42751a3e7ccf7ea0525b76209cc57|
|12|1431|166243|16|0405379ae0889038e24334fe20f660d251c44cb71f41b24784492cbf383dbade|
|14|1686|194401|19|f06b8d8491b4cb072e311060be6335f78d5d6be7f70960cd20f031e451171c91|
|16|1949|223698|22|3976880b3f9196632b8f341e1d51185e300f6429106fad0d288f81a68bb01185|
|18|2262|257180|25|22cf8d18a88ed4a9641b987455036a15af4116ad42466e5385b08dc49a9eaaea|
|20|2551|288481|29|f65aeb4d58207c92dea24ebdb504edef4959d4d4d5af234581bb2c9f72ff73ef|

父段保留于 logs/task048b/。子段 logs/task048c/ 内，source 是八旗副本，probe 是无动作探针，first_input.json 和 verified.json 留存首请求。checkpoints/ 下有六个原生包及 agent-memory/。逐包读取校验并重建战略状态，账本和目标游标均与交接步相符。没有以读档方式重新执行任何历史决策。

- game.jsonl、responses/、transport.jsonl、native.jsonl、summary.jsonl 保留原始证据。子段局部步加 1031 得全局步。原生实体跨段对照使用存档关系和生命周期，不重复登记资产。
- evidence.json 包含两段全部确认动作、合法选项、实体沿革、资源、计划和终局。checks.json 汇总核验。boards.json、action_windows.json、ledger.json、reviews.json、milestones.json、stages.json 可交叉定位。离场不明保留未知。
- 打开 review.html 可切换父子运行，timeline.html 统一查看全局步。具备后续独立复盘材料，届时仍需区分当步可见字段与 Observer 事后证据。

运行前完成配置和探针检查。结束后 57 项测试通过。可在保有两段本地档案的仓库根目录运行 `python3 scripts/ai/experience_chain.py` 离线重建派生数据与回放，另运行 `python3 -m unittest discover -s scripts/ai -p test_experience_continuation.py` 核对恢复与完整链。均无需游戏决策或模型请求。
