# Task 049A · 离线校验与上下文成本

[继承机制和启动方式](TASK_049A_EXPERIENCE_TRANSFER.md) · [逐项保留分析](TASK_049A_EXPERIENCE_FIDELITY.md)

## 证据核对

048C-R 的 Git 提交、当前报告、first_review.txt 和 result.json 原文指纹一致。核对输入清单内各文件，slice.json 的章节位置及指纹、candidate.txt 原文、candidate.json 初始化事件和 comparison.json 的 048c_r 记录相符。正文与原声明均从报告直接切片。首请求使用的配对配置已封存，历史预测单列。

|核对项|SHA-256|
|---|---|
|原回答|bba9007a88b2e65770240e97090e3bd6765d6b5ba145539953a04d21a6b60ee9|
|含标题原切片|3fa8465a11edbe2dd71141bd27aff5c6ac75d04f122b97798c8a7db59dc0b8e7|
|战略正文|2101aa2a7ce0a9ff2ffe9748b9e823fdf53167ce3938b6fbdfa7fd2832623972|
|原声明|0fa1bebecbef316c758cc9e3da2b46d7e150c1761c2ac41cc166c63a59c5c74b|
|新局配置|01daedfbad050ba8d34ff3618592756c8e1263b0df5ab838b42420b587f58013|
|模拟首请求文本|d56671aba60db3727f1279a523b744b66f7362f8fc0509e395787b02f67536c7|

## 实际构造的文本长度

单位 UTF-8 字节。首请求复用 048B 的 revision 0 公开空场和正式 Pilot 构造函数，禁用 CLI 预检和生成。后续比较用同一组 047D/E 公开观测和测试声明模拟状态推进，不把这些轨迹作为下一局记忆。总长度为 instructions、两个换行和 prompt。不含 Schema 和后端封装。没有调用模型，不报告实测 token。

|内容|047G-R → 048B|048C-R → 049 准备|差值|
|---|---:|---:|---:|
|完整复盘含声明|21684|20710|−974|
|战略正文|2840|2454|−386|
|原始候选声明（按各自来源范围）|2602|3350|+748|
|去预测后初始化 JSON|1956|2528|+572|
|首选卡完整请求|36146|36366|+220|
|其中正文、依据及整个目标面板|5244|5464|+220|
|普通战斗|11317|11317|0|
|战斗战略复查|19972|20303|+331|
|两旗重选卡|41157|41100|−57|
|四旗新周期选卡|41202|41014|−188|

上述三个请求字段的成本按移除整个 JSON 成员的字节差计算，包含键名、转义和分隔符。首请求依次为 2491、1394、1579 字节。目标面板包含本局实测、技术元数据和版本，不能全部归于历史文字。后续选卡只重复正文 2491 字节（旧版 2879），不重复依据。同周期目标和交接结果按正常协议出现。两旗面板 1712 字节，新周期面板 783 字节。普通战斗与对照逐字节相同。战斗复查可看到本局目标，没有完整正文或初始依据。

## 测试和边界

- 旧源改用行范围，逐字节重现 v1 章节与声明，以及 048B 第一条真实请求。旧复盘本地 candidate.txt 在数组前含一个换行，旧 v1 声明从数组首字符开始。首次回归发现这个偏差后修正旧清单边界，未改原件。
- 切换为新源后首请求的 instructions 不变，prompt 只改变 initial_strategy_memo、initial_goal_basis、milestones。无旧局计划、棋盘、冷却或资源账本注入。空场 50 阳光，产能、投手、护甲与炮均为零。首次选卡前车辆列表为空，测量为 0，父样本确认选卡后才出现六车。没有预填车辆或预测。
- 五目标八条件可见，初始 active 编码 1416/3000 字节，模拟重选卡 1418 字节，omitted=0。模拟修改主目标、REVISE 和 ABANDON 后通过内存侧车往返；模拟新周期 active 为空。这里只是协议测试，未导入游戏存档。未来模型扩写目标仍可能触及现有面板上限。
- 57 项离线测试通过。含可变声明数量、字节与行定位、内容漂移、重复 ID、非法筛选、预测格式、面板溢出拒绝、旧局请求、完整轨迹投影、战略记忆、测量和阵型回归。未启动游戏或模型。测试依赖本机历史资料，缺少本地归档时相关用例会跳过。

本地 logs/task049a/source/ 保留独立配置和原始字段，fixtures/ 保存两套模拟上下文和 costs.json，regression.txt 为回归输出。复核命令如下。

```sh
cd scripts/ai
python3 -B -m unittest test_experience_source test_experience_transfer test_experience_continuation test_experience_review test_episode_review test_milestones test_milestone_measurement test_formation_review test_experience_pilot test_continuous test_agent_memory
```

已核对原游戏二进制文件 SHA-256 与 048B 一致。具备 049B 空场启动所需的来源和离线配置。真实新局的随机敌情、实际请求字节数、服务可用性和运行时 Observer 仍由下轮正式预检确认。没有修改当前默认来源。
