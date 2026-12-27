# Task040 · 按公开状态组装游戏机制

**默认关闭，未进行正式游戏或模型调用。** pool-mechanics-v1.1 仍固定 863ceab85059，保留 v1 的 43 个规则 ID 和父级验证状态。六条 partial 分别提取已核实的炮计时、冰瓜伤害、蹦极、碾压、投篮和寒冷条件。边界保留在 limit，待查问题见 [facets.json](../../scripts/ai/knowledge/facets.json)。同伞并发仍 pending，无可注入文本。回本等派生记录保持条件和计算口径，未把经验当成事实。

## 冰西瓜复核

Projectile.cpp 392–425、462–508、824–836。主目标和旁目标都要通过受击过滤、行差与横向框测试。冰瓜走溅射分支，HITS_SHIELD_AND_BODY 和 FREEZE 两位合为 6，未设置 BYPASSES_SHIELD。主伤 80，旁伤整除得到 26。若 26×旁目标数超 560，按 max(1, floor(80×560/(26×人数×3))) 重算。主目标缺失仍可有旁伤。

Zombie.cpp 7977–8004、7607–7631、7732–7738、7828–7843、7526–7542、8039 起。开盒中和濒死直接返回。飞行分支先结算，正常铁门盾扣 min(当前盾血,D)，归零掉盾。随后恢复原 D 给头盔分支，剩余才进本体，普通无盔铁门本体直接扣 D。头盔和本体分支均可申请寒冷，符合条件则计数至少 1000，重复取长值。FREEZE 标志在这里不代表冰菇定身。以剩盾 10、D=26 为例，无盔时扣盾 10、本体 26。

Task038 ep1-zombie-139984907 在 tick 137909、138009、138109 的盾/体依次为 1100/270、1074/244、994/164，寒冷由否变是后维持。间隔内差值与两层同步伤害相容，无法排除其他攻击或多次结算。

## 接入与重建

[选择器](../../scripts/ai/knowledge/integration.py) 对公开预告、所选卡与模仿目标、在地及可见植物、敌种与状态、阶段波次和上个已确认步骤事件取条件交集。选卡和零波规划可用同段已见预告，常规战斗按可见实体筛选，临近末波加入水路机制，威胁和发炮等事件提高对应规则优先级。复盘只汇总给定窗口内的公开转移，未指定窗口的 overview 使用全段。按优先级及稳定 ID 去重，整条放入，投掷和冻结的前置解释缺失时连带省略。选卡已有 formation 时跳过重复的炮建设与升级计价。保留旧短提示以便对照，局部基础描述仍有重叠。未注入观察器数据、未知边界、随机结果、固定数量、阵型或行动指令。

Codex 的实际 stdin 为 instructions、两个换行与 prompt。Task038 原始 1354 份输入 10201–32469 字节，中位附近 18779。CLI 无准确 tokenizer 预检，默认新增上限 1600 字节约为中位输入的 8.5%，独立于输出 schema 和调用预算。可配 1..8192。不保证 token 数。关闭时保持旧路径。episode_start.config.mechanics 冻结清单摘要、候选短句、预算和组装器 pool-assembly-v1。每次 input.mechanics 记录公开选择参数、所选和因预算或依赖省略的 ID、原片段与前后字节，诊断不进 stdin。独立读取器用冻结数据与公开步骤重新选择、逐字核对。复盘另存 request.json。未增加模型调用，历史复现须使用对应版本的组装器。

## 实录离线重建

下表按原 model_call.input 拼入短句。数字为步骤号及 UTF-8 字节，省略列只列相关但未装入的项。未触发的机制不会进入候选。

|轨迹与步骤|原始→加入后|实际规则|省略|
|---|---|---|---|
| 038 # 1 | 24986 → 25964 | economy.break_even, economy.payment, economy.production, economy.shovel | 无 |
| 038 # 292 | 14368 → 14768 | spawn.pool | 无 |
| 038 # 370 | 15844 → 17407 | attack.winter, build.cob, economy.price, interaction.vault, build.replace, attack.cattail | timing.copy |
| 038 # 878 | 30973 → 32434 | attack.ball, interaction.umbrella, attack.drive, interaction.spike, interaction.vault | build.replace, attack.cattail |
| 038 # 984 | 23095 → 24556 | attack.ball, interaction.umbrella, attack.drive, interaction.spike, interaction.vault | 无 |
| 038 # 1213 | 21293 → 21862 | attack.winter | 无 |
| 038 # 1255 | 23235 → 24721 | attack.smash, attack.winter, movement.throw, movement.imp | movement.digger, interaction.chill, interaction.vault |
| 035-retry # 2 | 24950 → 26397 | attack.smash, attack.winter, interaction.chill, interaction.freeze | movement.throw, movement.imp, movement.digger, build.cob, economy.price, interaction.vault, build.replace, attack.cattail, timing.copy |
| 035-retry # 658 | 33589 → 35093 | interaction.umbrella, movement.bungee, attack.ball, attack.winter | interaction.chill, interaction.freeze, attack.jack, attack.drive, interaction.spike, spawn.bungee, interaction.vault |

Task038 平均新增 719.0 字节，273 次未追加。Task038 未见蹦极，另取 Task035 重试段。Task038 #1212–1214 单段复盘离线准备从 21701 增至 23275 字节，含冰瓜、矿工、炮计时、寒冷和跳跃。

### 实际短句去重展示

公共说明为“泳池机制，零基行列，时间为有效ticks。现价和合法动作优先。”

- `attack.ball`　车 x≤650，有弹且有目标：投篮车x≤650，有弹有目标时开始投篮。候选同排、在地、非刺且车x≥植株x+100，选最左列，发射再查。碰撞取同行横向重叠>8的首个候选，按覆盖层、主植、甲、底座选层，无伞扣75。瞄准与实际碰撞对象可能不同。
- `attack.cattail`　香蒲选择合格目标：跨行按植物中心到身体框中心的距离取负作权重，飞行加 10000，保留最高权重者。目标选择与最终命中分开。
- `attack.drive`　轮胎未瘪时检查碾压：冰车和投篮车轮胎未瘪时，同行横向重叠≥20选首个合格非刺目标，按原点压扁同格各层，跳过刺类。普通压扁可保留HP但失去占位和工作。樱桃、辣椒、三叶草、窝瓜不作直接目标，冰菇和毁灭菇仅睡眠时可作直接目标。
- `attack.smash`　敌方巨人进入砸击，动画事件 0.64：重新按啃食目标查找。普通目标按原点压扁同格各层，甲和高血不免疫。地刺王分支巨人受 20，刺王损 50，耗尽再压同格。
- `attack.winter`　冰西瓜溅射分支：冰西瓜仅对同或邻行、伤害类别合格且横向框重叠≥0的目标结算。主伤80，旁伤26，旁伤总量超560时按人数下调，最低1。主旁伤均带同时伤盾和本体、寒冷标志。非飞行存活铁栅门无头盔时，盾扣min(剩盾,伤害)，本体仍扣全额，盾未破也可寒冷。头盔先吸收本体分支，寒冷受免疫限制，开盒中或濒死不结算。
- `build.cob`　非作弊，左格作为升级原点：同一行两株相邻玉米投手，两格均无甲，有盆情况一致。水路分别需要底座。升级后一个主层实体占原点与右格，保留底座。
- `build.replace`　合法升级：消耗对应前置并新建升级实体。双子重新抽首次生产计数。忧郁菇继承大喷菇清醒或唤醒进度。香蒲消耗无主植的睡莲，炮消耗两株玉米投手。
- `economy.break_even`　新普通向日葵，连续有效更新，全部拾取、无截顶、忽略收取延迟和底座：成本50，第二枚生成2650..3750回本，第三枚5000..6250净增25。按实际收取另算。
- `economy.payment`　阳光拾取与支付：可支付额为 balance + pending。未点 collectible_sun 不计，在途仅计一次。付款直接扣 balance，可暂负。入账时加面值并封顶。按可拾取 ID 点击后进入收取，ScoreCoin 时入账。
- `economy.price`　泳池无尽，购买升级卡：cost_sun = 基价 + 50×同种未死实体数，包括仍未死的压扁实体。双格只计一个。普通卡按基价，前置和底座另付。
- `economy.production`　新实体，按实际进入产阳更新的次数计：首次300..1250，随后2350..2500有效生产更新。普通每次25，双子两枚各25。未收不计收入，观察无生产倒数。
- `economy.shovel`　合法铲除指定实体：目标 Die，零费用、无阳光返还、无升级前置退款。铲香蒲且仍有南瓜时补一片睡莲。
- `interaction.chill`　寒冷施加与行动：冰车、带雪橇队员、濒死、魅惑、矿工潜行及升起或失镐暂停、出土和舞者升起阶段排除寒冷。成功施加时普通寒冷至少1000，冰菇至少2000，取较长值。部分直接速度分支乘0.4，啃食检查间隔翻倍。
- `interaction.freeze`　冰菇先尝试寒冷，再判冻结：须可寒冷。撑杆越过、海豚入水或跳跃、潜水入水、飞行气球、小鬼飞行或落地、雪橇撞毁、开盒、弹跳等排除。蹦极仅到底等待可冻。可冻时水中 300，陆地已有寒冷或冰冻 300..400，否则 400..600，再调用 20 伤害。
- `interaction.spike`　带刺伤害命中冰车或投篮车：传入伤害 1800，普通地刺自毁，地刺王每次减 50，耗尽死亡。车辆有专门死亡分支，冰车爆胎停下并进入濒死。
- `interaction.umbrella`　未死且在地的伞，零基目标格：行列差分别≤1，含对角。篮球按碰撞选中实体的原点查找（炮取左格），未触发时启动伞并设 5 步计数，反射态消球。蹦极按准星格查伞后返回。空间覆盖只说明几何条件。
- `interaction.vault`　对应跳跃检查时找到高坚果：撑杆与海豚提前结束跳跃并转下落，弹跳杆在前跳第二段计数 70 触发折杆。
- `movement.bungee`　普通偷取分支，未定身：普通偷取未定身时高度3000..3150，每步下降8，≤40按准星格查伞，命中转上升。到底等待300后重选在地植物，排除炮和墓碑吞噬者。抓取动画后提起，每步升8，≥600离场。准星不锁定实体。
- `movement.imp`　敌方小鬼飞行及落地：初始竖速 0.5×(D/3)×0.05。每步竖速减 0.05，高度加竖速及行高差，x 减 3。高度≤0 转落地动画，结束才转普通行走。飞行及落地阶段排除普通行走和啃食。啃食另查目标、攻击框和年龄取模，通常每 4，寒冷每 8。
- `movement.throw`　敌方有头、未定身、仍携带小鬼且可开始新动作：本体血严格低于上限一半且 精灵x_px−360>40 才进入投掷。动画 0.74 事件消耗携带物，尝试同排生成。设释放时 X=精灵x_px，D=X−360，下限 40，原 D>140 时减 RandRangeFloat(0,100)。小鬼起点 X−133，高 88，继承寒冷计数。
- `spawn.pool`　阶段末波生成时设 200，刷怪更新将计数减至零时尝试：棋盘冰冻计数仍大于0则跳过。否则行2、3列5..8等权不放回，含已占格，最多三次。普通及允许的路障、铁桶池内升起，x=格左缘−25，升起计数50。

## 验证

从仓库根目录运行。复盘默认只写新的本地时间戳目录。35 项中 34 通过，跳过需显式启用的原生交接测试。覆盖模拟两次调用、篡改拒绝、预算、预告、复盘与旧格式。

```sh
python3 -B scripts/ai/retrospective.py logs/task038/game.jsonl --steps 1212 1214 --mechanics 1600
cd scripts/ai
python3 -B -m knowledge.generate --check
python3 -B -m unittest test_mechanics test_knowledge test_action_experience test_formation_review test_retrospective test_full_plants test_stage_planning
```

下次可在原 full49 Codex 阶段计划与轨迹参数后加 `--mechanics 1600`，同配置不加此项作为对照。当前仅支持单轨复盘的 steps 和 overview，未对跨段合并或经验提炼增加输入。

扩展回归覆盖旧冒险轨迹。首次运行发现两条旧测试的 transition 不包含 events，已将上一步事件缺省为空序列，保留原协议针对发炮的检查。单独复测 test_codex_pool 的 test_reader_and_deadline 和 test_llm_agent 的 test_plans_follow_confirmed_steps_only 均通过。
