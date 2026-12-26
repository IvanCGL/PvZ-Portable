# Task 032 · 选卡前的阵型评估

**模型新增看到了什么**　选卡时补充占格与连续空间、覆盖范围、保护条件、升级前置、唤醒与建设时间、无尽动态报价的说明。新指南要求比较维持和调整的代价，考虑部分设施失效、恢复条件和过渡风险。后续选卡能看到本分支上一阶段的客观变化。十旗首次读档没有可靠的本分支前段，明确传入 `previous_stage=null`。

**唯一一次真实预览**　模型依次选择睡莲、玉米投手、玉米加农炮、高坚果、南瓜、樱桃炸弹、火爆辣椒、寒冰菇、咖啡豆、三叶草，提出保留六门错峰炮，先给水路 (3,5) 高坚果补甲。十卡、四字段计划及 `n_ticks=1000` 通过现有校验。**未启动游戏、未提交选卡、未推进 ticks，未写回计划或存档。**

**与 Task031 首次选卡相比**　七张卡相同。本次用睡莲、寒冰菇、咖啡豆替换模仿樱桃、地刺、地刺王，首项补甲从陆路 (0,7) 转到水路 (3,5)。模型维持长期骨架，改变了准备工作和可用手段。一次独立输出无法区分指南、机制说明和生成波动各自的影响，也没有验证实战收益。

## 计划与当时的事实

| 对照项 | Task031 第一次确认计划 | Task032 预览提案 |
| --- | --- | --- |
| 长期结构 | 六炮、各行冰西瓜、两株受保护香蒲、后排双子，草地入口维持地刺王 | 保留六炮，明确水炮占第 3–4 列、各行第 2 列冰西瓜、水路第 0 列带甲香蒲，陆路后排生产 |
| 当期安排 | 保护第 3、1、0 行伤炮，先补 (0,7) 护甲，找空档更新 (0,8) 地刺王 | 同样关注三门伤炮，先补 (3,5) 护甲，地刺耗尽后用炮火，炮火空档考虑寒冰菇和咖啡豆 |
| 重建与改判 | 计划预留 1,000 阳光，水炮失去底座时推迟到能选睡莲 | 已带睡莲，先稳前排，再补底座、分次种两株投手、按现价升级。相邻水炮或底座损失、未完工炮位受威胁时可暂停。整行失去减速时考虑下次带升级链 |

棋盘坐标零基。十旗时余额 3,050、在途 0，三株普通向日葵、六株双子、八株冰西瓜、六门炮和六辆可用推车。(3,3) 水炮占 (3,3) 与 (3,4)，剩 144 HP。(0,5)、(1,5) 陆炮分别为 232、208 HP。(3,5) 高坚果 6,208 HP，(0,7) 高坚果 5,456 HP，两处当时均无南瓜。新旧计划中提到的这两处补甲都能对应到真实棋盘。选卡时睡莲、玉米投手、升炮报价分别为 25、100、800。失去一门炮后的价格和落点仍须重新观察，无法从此次请求确认后续投入或保护效果。

[Task031](TASK_031_EARLY_PLANNING.md) 后来已实际主动铲除腾位，十八旗也调整过六炮目标。本次只对照十旗首次规划。后续行动和结果均未提供给预览模型。

## 输入来源与开销

- 来源为 `logs/task031/game.jsonl`，Run `b4e6b9bbbd33441abcc73f1c861eec6d`，源包 `e06bd3a857f4213d655ac696ba73ac98976395cf90f9dc1db91525c91224c8ea`。阶段 5，tick 158,605，revision 1,056。预览程序仅读开局行和首个模型调用行，先用原始观察、公开预告、阶段 4 的导入计划、完整候选及报价、`task026-v1` 原文和剩余调用数 2,000 重建并逐字段核对旧输入。历史回答没有加入请求。2,000 是原场景的显示值，实际只授权一次。
- 公开预告为 `balloon, buckethead, conehead, ducky_tube, football, jack_in_the_box, normal, redeye_gargantuar, zamboni`。未读取未来刷怪表。历史首次与本次均为 Codex CLI `0.180.0-alpha.5.1`、`gpt-6.2-sol`、`low`。复用独立只读临时会话、项目隔离与禁工具设置。
- 真实调用 **1 次**，120 秒上限，应用重试 0，耗时 **10.745 秒**（含预检），收到完整 turn，无重连通知。CLI 报告输入 **21,813** tokens（含缓存 9,344）、输出 **424**。历史首次为输入 20,704、输出 282。两次实测输入相差 1,109 tokens。按实际发送的指令与 JSON 正文计，UTF-8 长度从 29,368 到 34,011 字节，增加 4,643 字节。
- 本机忽略目录 `logs/task032/preview/` 保存 `input.txt`、`schema.json`、`request.json`、`attempt.json`、`first_response.json` 原文和 `result.json`。输入、schema 与响应摘要已核对。实际请求与发送前离线生成的正文和 schema 逐字节一致。仅调用现有 Codex 解码、`parse_output` 和 `allowed`，不走引擎 step。

## 接入与核验

在原有 Codex、baseline、泳池无尽、自主选卡、full49 命令中使用以下选项。省略 `--formation-review` 即保留旧输入。

```sh
--stage-plan --experience scripts/ai/experiences/task026-v1.json --formation-review
```

[阵型指南](../ai/FORMATION_REVIEW_GUIDE.md) 为 `formation-review-v1`，[机制及依据](../ai/ENVIRONMENT_SPEC.md#sources-for-pool-space-v1) 为 `pool-space-v1`，[阶段反馈](../ai/PROTOCOL_SPEC.md#formation-review) 为 `chooser-delta-v1`。组合输入版本 `pool-formation-v1`。每段运行冻结文本与摘要，读取器使用当时的记录重建。核对了保留构建标识 `0.3.1-29-g863ceab85059` 所指提交与当前工作区的相关 Lawn 源码。未改动游戏协议、四字段 `stage_plan.CONFIG`、检查点兼容条件或经验文件。

- 原 Task031 轨迹、来源与四次保存记录通过现有读取器检查。按时间顺序离线重建 1,072 条旧请求，全部与记录相同。临时套用新配置并通过读取和汇总检查，仅 5 次选卡增加内容，其余 1,067 条输入不变，所有输出 schema 相同。历史响应仅供离线检查。
- 十二旗第 228 次调用前，反馈只取前 227 个确认步骤。阶段 5 共 24,859 ticks，点击收取 3,875，种植回执支出 3,500，余额 3,050 → 3,425，两端在途均为 0。可工作炮 6 → 6，南瓜 10 → 14，地刺王 4 → 3，可用推车 6 → 6。(0,7) 从高坚果变为地刺，(0,8) 同类型但实体已更换。边界差异不指定离场原因，也不能还原期间所有临时变化。
- 32 项离线测试通过，跳过 1 项可选原生进程测试。验证分支隔离、缺段为空、同格不同实体、记录被改动时拒绝、指南变更后的历史重建、模拟预览原文归档及防覆盖。真实后续换卡和计划执行效果均未测试。

以下命令只做离线检查。最后一条需指定未使用的输出目录，保持不带 `--send`。

```sh
(cd scripts/ai && PVZ_STAGE_TEST_LOG='' python3 -B -m unittest test_formation_review test_checkpoints test_action_experience test_stage_planning test_endless)
python3 -B scripts/ai/read_trajectory.py logs/task031/game.jsonl --source logs/task023/game.jsonl --checkpoint-dir logs/task031/checkpoints
python3 -B scripts/ai/preview_formation.py logs/task031/game.jsonl --experience scripts/ai/experiences/task026-v1.json --out logs/task032/recheck
```

本轮唯一一次真实预览使用相同入口和来源，指定 `--out logs/task032/preview --send`。该选项会产生新模型请求。既有目录拒绝覆盖。
