# Task 049B · 运行与交接

单局完成八旗。#1150（tick 135683）首次显示 8，余额 2000，阶段仍在过渡。#1151–1153 收取 75，#1155（tick 136607）抵达 seed_selection，余额 2075、在途 0。Runner 返回 interrupted / flag_limit（退出码 2），符合预定截止。没有第九旗决策、回档、第二局或额外模型复盘。

## 来源与隔离

ai-dev 基线 4ce64494be4361352dfc0dcbb54c81437ce392b0。原工作区有五处未提交修改，保留且未纳入本次提交。已有可选 economy-review-v1 未启用，轨迹中未发现其标识或附加提示。仅修改离线归档器的目录和历史对照选择。来源及入口单测 test_experience_source、test_experience_pilot 共 9 项通过。

唯一正式命令为 `caffeinate -i python3 -B scripts/ai/experience_pilot.py live --source 048c-r --output task049b`。独立 AI 档案，Pool Survival Endless，Full49，自选十卡。ep1 原生 begin 标记 restored=false，tick 426，零旗空场 50 阳光，未继承旧局资产、计划或进度。未筛选随机开局。

experience-transfer-v2 单代来源 048c-r，提交 f8ffae4cf00c3724dc613a8ac799be2039d0d9d0，复盘 SHA-256 为 bba9007a88b2e65770240e97090e3bd6765d6b5ba145539953a04d21a6b60ee9。source/config.json 与 049A 逐字节一致。只传原章、首周期五目标八条件及依据，候选预测独立归档，新局初始预测为空。首请求校验和后续可见性见 verified.json 和经验报告。没有人工策略增补或中途研究干预。

## 配置与消耗

- 原构建 logs/task043/build-release/pvz-portable，0.3.1-60-g89948427b67d，SHA-256 为 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2。资源可读，Observer 预检通过。
- 已登录的隔离 Codex CLI 0.180.0-alpha.5.1，gpt-6.2-sol / low。沿用 continuous-v1、milestone-v1、measurement-v1.1、机制知识预算 1600、空间历史、冰西瓜范围、阵型复查、阶段计划和 Journal。
- 逻辑决策 1155/3000，物理请求 1155/3300，推进 136181/400000 ticks，耗时 3771.862/18000 秒。输入 20560857 tokens（含缓存 5552384），输出 46964，报告推理 0，用量无缺项。
- transport_v1 无重试，无模型错误。#1122 的 journal.watch 格式异常由 journal_soft_v1 降级处理，合法 collect_sun 确认执行一次。Native Observer 以 seq 22152 正常结束，lost=0 表示无丢失事件。28 次开炮均有接受、生成、爆炸记录，未推断击杀。
- 运行配置指纹 69c8de46b9b992f221964df3f009bc78af1724af248242aa0093af71d1cb21fa，首请求 90481c8d801f4b155c59e4644e7cd21e5ad46fd2dc33278f670ab4c0122b8a37，game.jsonl SHA-256 为 1537f61b3b53cc05d6238c42b058740073ef36bc1cf79df87a31be1a8b10fb40。

## 同局交接

Run ID 为 `59192be0c1904e67b593a823e0a85c07`。四份回执与原生包一致，侧车绑定、战略反序列化、继承声明及轨迹复核通过，checkpoint_warnings 为空。

|旗|步|战略版本|已结周期|Checkpoint ID|
|---|---|---|---|---|
|2|353|4|0|854c1990172b98a3877701ebef6acc0e7088b7ad9f4e712e5fed5566390969ed|
|4|646|8|1|568ce44e19a95e01c9f002f9a471d54267e15c22a77e7db4f69172915688e2b8|
|6|920|12|1|5b79f8768690bbf67170cc17a74790cd86d59ca05bc2ad8c619e84887d4f680d|
|8|1155|15|2|43d091169738fa846b660cf6a29e66692db7aa79211dc50f755ad9313b768f44|

本地根目录为 logs/task049b/。保留 checkpoints/ID/ 下的 boundary.v4、handoff.cbor、controller.json、manifest.json 及 checkpoints/agent-memory/ID.json。末端棋盘和车辆见实战报告。交接预告为 buckethead、conehead、dancer、digger、ducky_tube、newspaper、normal。当前未选卡，seed_packets 为空，不能据此推断前轮卡片冷却。战略 v15，阶段计划来自 #921，账本游标 1155，已结算 4、8 旗，8–12 旗周期为空。Journal、空间历史、预测与结算应随侧车及原轨迹一并保留。

后续需用本次运行配置和同构建，从八旗包副本以 required 完整恢复，全局偏移 1155，下一步 #1156。先核验原生观测、侧车与请求连续性。没有启动引擎读档测试，不能直接使用绑定 048B 的续跑入口。

## 本地复核

原始证据为 source/、preflight.json、first_input.json、verified.json、responses/、transport.jsonl、game.jsonl、native.jsonl 和 summary.jsonl。离线运行 `python3 -B scripts/ai/experience_archive.py --task 049b` 可重建 ledger.json、reviews.json、milestones.json、stages.json、baseline.json、checked.json、usage.json、review.html 与 timeline.html。默认参数保留 048B 行为。两局分段实收与支付均经账本交叉核对。原始日志与存档只在本地保存。
