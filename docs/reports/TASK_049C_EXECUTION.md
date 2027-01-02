# Task 049C · 续跑与证据清单

**原生自然战败，完成 29 旗。** #4727，tick 526258，第 30 旗所在阶段第 18 波。引擎返回 lost / terminal，进程正常退出。没有旗数上限、回滚、重采样、额外复盘或新局。

[实战与棋盘](TASK_049C_GAMEPLAY.md) · [周期目标](TASK_049C_MILESTONES.md) · [战略版本](TASK_049C_STRATEGY_EVOLUTION.md) · [经验追踪](TASK_049C_EXPERIENCE_TRANSFER.md) · [终局证据](TASK_049C_TERMINAL_EVENTS.md)

## 恢复与隔离

ai-dev 基线 8cdc9c90dc1e3953a4c85158b9b4475a37eb58b7。保留原有五处未提交修改。可选经济提示保持关闭。experience_continuation.py 以 Handoff 参数区分两代八旗档，保留 048C 默认入口。experience_chain.py 按相同来源配置离线归档。未改变战略、知识库、动作空间或游戏。仅支持这里核验过的八旗边界。

- 父运行 59192be0c1904e67b593a823e0a85c07，logs/task049b/game.jsonl SHA-256 为 1537f61b3b53cc05d6238c42b058740073ef36bc1cf79df87a31be1a8b10fb40。
- 第八旗原生包 43d091169738fa846b660cf6a29e66692db7aa79211dc50f755ad9313b768f44。校验父运行、manifest、构建、controller 与配套 agent-memory。探测和正式运行各复制一份，归档时逐文件对照父本。
- 受限环境首次探测遇 STARTUP_FAILED，保留 probe-startup-failed。改在本机执行无生成探测，probe/ 中传输为空、零步零 tick。调用包装器进入一次决策构造，在发送前以 verified 截止。探测与正式 first_input.json 仅替换各自运行 ID 后逐字节相同。
- required 恢复返回 FULL。#1155、tick 136607、seed_selection、2075+0、折算 14、38 格、六车、49 选 10。Observer begin 标记 restored。战略 v15、上一计划及上一阶段、空间历史、资源账本和目标游标连续。Journal、watch 等沿用侧车，历史两个已结周期逐项相等，8–12 旗 active 为空。没有在提示中拼入父轨迹或研究报告。
- 正式运行 f670bcf43ea143fd9a07c51b05573680，logs/task049c/game.jsonl SHA-256 为 71969528765fb3a19ff3f68d15293fb93ab73a77e2f7bc2ddc125dcc1b7b56f5。续段全局步为本地步加 1155。第一步 #1156，首输入指纹 9f85124cd11f515279adc706dce44435edc7a52f53a63f24756f36a022c8ede4。

## 运行条件

正式入口为 `caffeinate -i python3 -B scripts/ai/experience_continuation.py 049c live`，仅执行一次。相同构建 0.3.1-60-g89948427b67d，二进制 SHA-256 为 cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2。Pool Survival Endless、Full49、隔离 Codex CLI 0.180.0-alpha.5.1、gpt-6.2-sol / low、continuous-v1、milestone-v1、measurement-v1.1、experience-transfer-v2，来源 048c-r。原机制知识 1600、空间历史、冰瓜范围、阵型复查和决策协议保持。续段预算为 10000 决策、11000 物理请求、1500000 tick、54000 秒。

|段|确认决策|物理请求|推进 tick|运行秒|输入 token|其中缓存|输出 token|其中推理|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|049B|1155|1155|136181|3771.862|20560857|5552384|46964|0|
|049C|3572|3572|389651|12429.662|84762711|28865024|173554|186|
|合计|4727|4727|525832|16201.524|105323568|34417408|220518|186|

两段运行时间相加，不含间隔。transport_v1 保留原 3/10 秒退避，无技术重试或模型错误。journal_soft_v1 在 #1122（父段）、#1700、3194、3894 记录降级，核心动作继续执行。续段无 checkpoint 警告。Observer end seq 216084，lost=0 指事件未丢失。应用更新发生在终局和轨迹校验之后，未重启游戏。

## 归档

`python3 -B scripts/ai/experience_chain.py --task 049c` 只读两段轨迹，核验父包、全局游标、原生包、战略状态和阶段收付。46 项离线测试通过，覆盖新旧恢复入口、来源、传递、Agent Memory、连续战略、目标和测量。续段十次交接均有侧车。以下路径相对 logs/task049c/。

- source/、checkpoints/、probe/、preflight.json、verified.json、first_input.json、process.log、summary.jsonl 保存分支和启动证据。
- 两段分别保留 game.jsonl、native.jsonl、responses/、transport.jsonl、ledger.json、reviews.json、stages.json、milestones.json。父段保留 source/ 经验配置。末周期在 partial 内。
- evidence.json 与 checks.json 联合验证 4727 步、15 次选卡、620 个资产条目。生命周期中有 30 项归为未知，不能全部当作战损。action_windows.json、boards.json、audit.json 辅助定位。review.html 可切换两段，timeline.html 使用全局步号。后续可从空场重建事实，未构造或发送复盘请求。

|交接旗|全局步|tick|Checkpoint ID|
|---|---|---|---|
|10|1466|172225|a668b7cab3468658c66bad68c450fe407888f3ab132354b1ac3260c791b8c426|
|12|1775|205548|4f990faef82c394fe8106aa214e9cab0e2e79479b466f89fe53eefcb8db8acc4|
|14|2081|237972|3f44aaaf203fa1b7224805a6145499a7760553fe1884be48a4595cf0229fd2a1|
|16|2340|268375|9929db6f4180240aa88d7a831c73b17b5ecb67760a95a3c1c16daba9c3c014cb|
|18|2647|302623|e27e63c2b30ad5387caf8d5e120bfc6f2a4aa97ebbb8c6406baac8a4a3e35375|
|20|2906|331156|7f973134bf227242ec4fb83f34efe504c169eec8052d80c56ff1cbb701f27b95|
|22|3269|370023|888d2ae5bd960836c58ee0d172b83453fa11324821330f9b92fc2f4ce7fd70fa|
|24|3653|412428|9ffc825a1f1fbfb18dc50a283ea08b71ec38fb8e62e5bde1279714a47f844ec3|
|26|3994|449804|3c56cc62883303c5dd41c02baa92c6bcaa0e7350b404e58388382d08b8e5daba|
|28|4358|488234|71343c15ae8a089ab0021f2431e30cd527abfbdb7a2be40b6622b7d11384241c|
