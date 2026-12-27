# Task040B · 被动游戏机制观察

本轮仅使用 Task038 既有轨迹和临时存档工程场景。未启动正式无尽实验，未调用决策或复盘模型，未修改正式知识等级。构建、原始事件和派生数据保留在本地 logs/task040b/。见[使用与维护](../ai/PASSIVE_GAMEPLAY_OBSERVER.md)。

## 数据边界

Level 1 由 [observe_mechanics.py](../../scripts/ai/observe_mechanics.py) 从 decision.before、动作、transition.observation 和公开事件提取。Task038 原读取器复核 1354 步、152580 ticks，无 checkpoint 警告。观察到 109 次 cob_fired、110 次就绪快照变化、857 次寒冷或冻结标记变化。初装、区间内多次作用和漏过短状态都可能影响数量。ep1-zombie-139984907 从 137909 到 138009、138109 的盾和本体同步减少 26、80，仅作候选。植物失血、消失或停止工作可同时关联多个候选，不能据此判定攻击者或种植意图。

Level 2 通过 evaluate.py → Runner → Environment → Game 向子进程传独立路径和 run ID。AIProcess 在 reset/load、step 结束和 close 管理 [MechanicsObserver](../../src/Lawn/MechanicsObserver.cpp)。AIAdventure 在原生更新前设置完成 tick。无新动作、协议字段、模型输入或 checkpoint 字段。只读事件按 seq 排序，使用稳定实体和弹体 ID。每步至多缓存 1 MiB，步末写出，丢失计数、缺尾及序号异常独立检查。未重跑任何随机、碰撞或伤害判定。投篮首次查找保留短路条件，把原返回值存入局部变量供记录。

## 七类证据与限制

|目标|原生位置与强度|结果或留白|
|---|---|---|
|炮|AIAdventure::TryFire / UpdateAim、Plant::UpdateShooting / Fire 和就绪分支、Projectile 爆炸半径调用。直接采集|动作进入瞄准、取消、接受、创建、重装、爆炸及就绪分开。爆炸不证明命中或击杀。|
|冰瓜|Plant::Fire、Projectile::DoSplashDamage 逐目标包围 TakeDamage。直接采集|保留 flags、主旁目标、旁目标数和各层、寒冷、冰冻前后值。单次结算可包含内部子事件。|
|投篮|Zombie::UpdateZombieCatapult / ZombieCatapultFire、Projectile 实际碰撞分支。直接采集|6 次瞄准、6 次发射、36 次触碰检查、6 次反射。用车和 shot 对照目标替换，未覆盖实际换靶和无伞受伤样本。|
|蹦极|Zombie 准星、BungeeLanding、抓取、提起、BungeeDropPlant、BungeeDie。直接分支|最终场景 2383 被伞弹回，早期场景有抓取、提起及离场。测试装置可覆盖初始目标，未穷尽中断或底座恢复。|
|保护伞|Plant::DoSpecial 和反射、空闲切换，加上篮球和蹦极的伞 ID。结果直接，邻近分组派生|伞 66322443 在 1785、2085、2385 各反射两球，行 61/63、99/101、132/134。行 125 蹦极早于最后一组 2 tick。仅此顺序，interaction.concurrent 仍 pending。|
|车辆|Zombie::SquishAllInSquare 围绕每株 Squish 记录，Plant::Squish 在即时 DoSpecial 前记录|1589 同格高坚果和南瓜分别被压，5468 炮被压。仅同 tick、同实体且位于 drive/driven 内的 special 归入车辆，特殊触发关联只做了合成单测。|
|寒冷|Zombie::ApplyChill、计数到期、RemoveColdEffects、RemoveIceTrap、Plant::IceZombies。状态直接，来源部分可知|22 对施加记录。冰瓜和冰菇可按包围事件查来源。其他来源、免疫早退、动画实际位移和舞团联动不完整，vx 不能直接当作实际每步位移。|

## 样本与离线结果

以下为 final.jsonl 的事件摘录。tick 1297，弹 65601536 来自植物 66125832，行 2 创建、4 命中。伤害标志均为 6，头盔为 0。

|行号|僵尸|角色|盾 HP|本体 HP|寒冷计数|
|---|---|---|---|---|---|
|5–8|66256906|主|1100→1020|270→190|0→1000|
|9–12|66322443|旁|1100→1074|270→244|0→1000|
|150–153，tick 3064 另一弹|66715657|主|10→0|270→190|0→1000|

第一击行 6 已扣盾、本体尚未扣，行 7 寒冷生效，行 8 本体结算。弱盾耗尽后本体仍受全额 80。14 枚冰瓜有 22 对结算，其中报纸 5 对。按 attack.winter、screen_door、damage 过滤，doors/summary.json 得到以下结果。

```json
{"source":"partial","observed":true,"valid":14,"incomplete":0,"consistent":9,"conflict":0,"insufficient":5,"distributions":{"amount":{"80":8,"26":6}}}
```

自动判断仅覆盖正常阶段、存活、敌对、无盔、非飞行、无冰封、有盾且本次非致死的铁门，比较伤害公式、标志、盾、体及寒冷。其余含致死、无盾等保留不足。禁止由零冲突推定所有边界成立。冲突写入 investigate.jsonl，保留原位置、来源、前后值及弹体。其他规则提取样本和分布，不自动裁决。

炮 66060295 的实验动作在行 77、revision 3 进入瞄准。正式使用可用 run、episode、revision、动作及 tick 回查 decision 和对应 model_call；工程测试无模型。行 78、102、108、116、195 构成完整周期。以下均为零基坐标，时间为游戏 tick。

|目标|接受|建弹|开始重装|实际爆炸|重新就绪|
|---|---:|---:|---:|---|---:|
|水路 (2,6)，像素 (560,292)|1889|2094|2240|2267，(553,290)|5364|
|早期 pair1 陆地 (0,6)|5589|5794|5940|5965，(553,120)|采集结束未见|

两次接受到建弹均 205，接受到爆炸为 378、376。水路周期 3475，重装计数 3000 之外还有动画。早期简化装置没有冰车等扩展对象，第二发在 tick 6189 截止，分析识别为 incomplete。最终装置的炮在第二次尝试前已被压。不能把这两个时长当作任意条件下的固定命中时间。

## 隔离与回归

- 独立 Ninja Release 普通版和双宏工程版均编译通过。测试二进制的 CMake 版本串 0.3.1-52-g3cdce7651aad 来自配置时的 Task040 本地提交，含当时工作树的观察改动。之后 Task040 修复 Python 旧格式读取并重写提交，版本串不等于最终提交。正式实验应从新提交干净构建，不复用测试版。
- smoke_observer.py 固定测试种子 400，独立临时存档，按相同步长比较关闭、开启和独占创建失败。至 6189，逐步公开观测、合法动作、所用动作和执行结果联合 SHA-256 均为 `e4b6212ff376a86f0b8bf522d8f2b003463f3bbc13733bd0124bf4fdc689ec9f`，结束时 SaveAIRandomState 的同构建哈希均为 17895829389172320479。重复打开未改变旧文件。检查无研究字段泄露。这不证明全部隐藏内存相等。
- final.jsonl 198 行 62836 字节，lost 0。十步累计耗时关 0.1913 s、开 0.2506 s、创建失败 0.1890 s。串联复测 checked 分别 0.2280、0.2715、0.1811 s。未计启动时间，样本小、耗时有波动，正式长局应继续测量 I/O 和墙钟影响。
- scripts/ai 下执行 `python3 -B -m unittest discover` 共 145 项，144 通过，跳过需显式启用的加速原生交接。含缺尾、缺号、lost、坏行、跨段、冲突、并发、碾压和快照用例。知识生成校验 74 对象、43 规则、463 锚点通过。未实测真实磁盘耗尽或原生恢复分支。
- 下轮按[说明](../ai/PASSIVE_GAMEPLAY_OBSERVER.md)从普通新构建开始，加入 `--observer logs/<新实验目录>/native.jsonl`，两组都开观察器，仅改变 `--mechanics 1600` 开关。保持相同预算和经验输入，独立归档，结束后检查完整性再比较。未启动下一轮。
