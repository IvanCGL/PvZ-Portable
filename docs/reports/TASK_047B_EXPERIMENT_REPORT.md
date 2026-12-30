# Task 047B · 首次自主量化目标四旗实战

基线 5115c56db928ea0d034469c9d8e5b4068d190311。仅运行一次，正常完成四旗。没有发起模型复盘、重抽目标、回档或第五旗选卡。实验过程中未修改代码、提示或策略。只在结束封存后对照历史成绩。

## 实验条件与停止核对

- 按 Task 047A 的 milestone_pilot.py 依次冻结 selection、提交 selection --send、以 caffeinate -i 运行 live。原 Task 044C 候选去掉推荐段，使用既有规则材料。初始请求 33480 B，输入 SHA-256 为 0591cc25ebffd8c3f76c5e36464cc4c67577a8a4d702ca12b5e384a80b212a72。独立临时 CLI 会话，gpt-6.2-sol、low，CLI 0.180.0-alpha.5.1。
- Pool Survival Endless，空场 50 阳光，Full49，自主选卡。continuous-v1 加 milestone-v1，decision 1600 B、空间知识和历史、冰西瓜范围、阵型评估、阶段计划、Journal 及辅助降级、账本和 Observer。预算 1200 决策、1200 物理调用、140000 ticks、5400 秒。仅保留传输层技术重试。
- run f89757db54ac4656ad83cb363c3ff37b，构建 0.3.1-60-g89948427b67d，二进制 SHA-256 为 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2。Observer begin 为新局，连续 5864 行，end tick 77689，lost=0，运行 ID、构建及事件完整性校验通过。
- #384 两旗 checkpoint 为 833ddc718cb7489a03917ae4c2a659774fb11aac2c5e0063832e10f5a25ac7ba，战略 v4。#653 四旗为 aab84062f089e748b3a1753380e0b4f080ba1b938beb11075002e20d6e8d8500，战略 v8。原生包哈希、轨迹和两份记忆重建一致。两旗声明前缀及四旗封存结果与导出相符。
- #650 到达四旗，#653 进入 seed_selection。退出码 2 与 interrupted / flag_limit 一致。仅两次选卡。无自然战败、预算耗尽、checkpoint 告警、模型错误、Journal 降级或技术重试。
- 两项目标均保留 v1，零次目标修改。初始两条预测，四轮更新合计八条，最后一次在 #480。经济目标两项可测。阵型目标解析为有效声明，但 type 筛选不受支持，程序两项均返回未知。独立工作实体核对值只放在报告中，没有改写原输出、档案或在线读数。

## 成本

|部分|逻辑 / 物理|输入|已缓存输入|输出|已报告推理|墙钟秒|
|---|---|---|---|---|---|---|
|独立战略|1 / 1|20165|0|2618|0|54.59|
|游戏|653 / 653|10868858|2597632|26848|0|2231.65|
|合计|654 / 654|10889023|2597632|29466|0|约 2286.24|

缓存包含在输入内。耗时为战略 CLI 至退出和游戏墙钟之和，不含人工核对和离线整理。游戏决策累计 2214.64 秒。推理计数仅按后端报告，不推断实际内部工作量。

## 同旗端点对照

Task 046 初选以水炮轮换为主，再用陆路冰西瓜等争取时间。047B 初选以冰西瓜分区持续火力为主，再试水炮。046 未启用 milestone-v1，不补历史目标。下表各列均从空场累计。命名与[游戏数据](TASK_047B_GAMEPLAY_DATA.md)一致。

|项目|046 两旗|046 四旗|047B 两旗|047B 四旗|
|---|---|---|---|---|
|期初余额|50|50|50|50|
|期末余额|650|100|375|1600|
|期末在途|0|0|0|0|
|有效战斗秒|487.99|784.32|425.98|741.44|
|实收|5875|9525|5750|10350|
|天降|1450|2100|1275|2000|
|植物|4425|7425|4475|8350|
|实付|5275|9475|5425|8800|
|生产|500|500|600|600|
|常驻攻击|3450|6050|4000|6300|
|防御|750|1625|0|875|
|底座|200|200|125|250|
|一次性|375|1100|700|775|
|净额|600|50|325|1550|
|实收/秒|12.039|12.144|13.498|13.959|
|实付/秒|10.81|12.081|12.735|11.869|
|工作普通|10|10|12|12|
|工作双子|0|0|0|0|
|工作等效|10|10|12|12|
|区间峰值等效|10|10|12|12|
|区间最高余额|700|900|575|1600|
|存活投入|4900|8025|4325|7625|
|可用车|6|6|6|6|
|plant|52|69|52|75|
|shovel|0|3|0|0|
|wait|118|173|101|157|
|fire_cob|10|38|0|5|
|等待 ticks|16497|25796|14270|23288|
|input_tokens|6875459|11327647|6128702|10868858|
|cached_input_tokens|1093248|2298624|1196032|2597632|
|output_tokens|17372|27550|15398|26848|
|reasoning_output_tokens|0|12|0|0|
|决策数|416|666|384|653|
|战略版本（含首次）|4|7|4|8|
|确认计划（含选卡）|6|11|5|10|

046 游戏墙钟 2442.65 秒，81551 ticks。047B 为 2231.65 秒，77263 ticks。两局都未损失车辆。四旗时 047B 比 046 多实收 825，少支付 675，余额高 1500，存活投入低 400。046 的四旗阵型有 1 株冰西瓜和 6 门炮，047B 有 6 株冰西瓜和 2 门炮。实际游戏时长、预告、随机过程、初始战略、模型输出与输入机制不同，不能据此判断 milestone-v1 的独立效果。

### 046 选卡与在位实体

- #1 选卡　sunflower、potato_mine、squash、lily_pad、cabbage_pult、kernel_pult、cob_cannon、tall_nut、pumpkin、cherry_bomb
- #416 端点　sunflower × 10，cabbage_pult × 5，lily_pad × 8，kernel_pult × 7，cob_cannon × 3，pumpkin × 4，tall_nut × 2

- #417 选卡　tall_nut、pumpkin、cob_cannon、squash、jalapeno、cherry_bomb、kernel_pult、lily_pad、melon_pult、winter_melon
- #666 端点　sunflower × 10，lily_pad × 8，cabbage_pult × 4，cob_cannon × 6，tall_nut × 6，pumpkin × 5，kernel_pult × 1，winter_melon × 1

### 047B 选卡与在位实体

- #1 选卡　sunflower、imitater:sunflower、potato_mine、squash、lily_pad、cabbage_pult、melon_pult、winter_melon、cherry_bomb、tangle_kelp
- #384 端点　sunflower × 12，cabbage_pult × 7，lily_pad × 5，winter_melon × 4，melon_pult × 2

- #385 选卡　sunflower、lily_pad、tall_nut、pumpkin、melon_pult、winter_melon、kernel_pult、cob_cannon、tangle_kelp、cherry_bomb
- #653 端点　sunflower × 12，cabbage_pult × 7，lily_pad × 10，winter_melon × 6，pumpkin × 4，tall_nut × 3，cob_cannon × 2

## 复核材料

本机 logs/task047b/ 下，selection/ 存放初始请求、原文、指纹和用量，game.jsonl 记录请求和确认步，responses/ 及 transport.jsonl 保留响应与传输记录，native.jsonl 为离线 Observer，summary.jsonl 为停止摘要，checkpoints/ 含原生包和 agent-memory/，milestones.json 保存逐步进展及完整结算，review.html 为 654 帧真实回放。保留上述文件供后续独立研究。Observer 未反馈给模型。

[初始战略原文](TASK_047B_MODEL_STRATEGY.md)与本机首次回答逐字节一致。[目标及预测](TASK_047B_MILESTONE_RESULTS.md)与[战略执行](TASK_047B_STRATEGY_EXECUTION.md)按全局步关联。后续若读取目标数据，须区分 unknown 和未达标。端点采样不覆盖步内每一瞬间。没有将时间关联解释为因果关系。

在 scripts/ai 下运行 python3 -B -m unittest test_milestones test_transport_retry test_journal_soft test_continuous test_agent_memory，共 35 项通过。另执行 continuous_archive.verify、read_trajectory.verify_bundles 和 review_loadouts.py --journal。未启动第二局。

- game.jsonl SHA-256　bbfe16938d5203f3c8c9b4dd93da79ecd1ea3ee75525a8dc75114554ace54a15
- native.jsonl SHA-256　c013e41e7111fc7e1f8aba84da86877d0beed364ab9a0b3c1156a35582e93968
- milestones.json SHA-256　b11a0c092d96be51fc74e4b686e7b4a42c056ba1232a9fd1066f39a443b910d1
- selection/first_review.txt SHA-256　8aad284c0c38171f08deda07f87cf00d9cc34b557c1d32544a09397782bb24b0
