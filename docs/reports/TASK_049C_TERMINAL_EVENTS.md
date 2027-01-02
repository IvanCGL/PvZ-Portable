# Task 049C · 原生终局事件

**完成 29 旗，第 30 旗失守。** 阶段波次 spawned=18/20，即本旗第 8 波。全局 #4727，续段本地 #3572，tick 526258，phase=lost，terminal.done=true，outcome=lost。第 3 行（从零计，下侧水路）海豚骑士 632291337 是终局唯一进入 entering_house 状态的实体，x_px −180.98。同路另有铁桶和另一只海豚骑士。无法由同路并发确定各自伤害贡献。

## 确认顺序

- #4358 交接时余额 150、八株冰瓜、两炮六车。#4438 (0,4) 冰瓜离场。#4650、4663、4673、4680 又失四株冰瓜。#4680 为最后一次开炮，Journal 提到三只海豚骑士接近第 2 列，未据此判定命中对象。
- #4682 (3,1–2) 炮离场，#4692 (2,1–2) 炮离场，均非铲除。#4693 和 #4724 各失一株冰瓜。终局仅 (4,2) 留冰瓜，(2,0) 留一株双子，折算 2。完整[终局棋盘](TASK_049C_GAMEPLAY.md)在最后一节。
- #4708 后第 3 行车可用，该行 x_px 小于 100 的敌人中有三只海豚骑士、一只普通和一只铁桶。#4709 等待后，tick 524516 已无该行车，另外五车仍可用。不能指定唯一触发车辆的敌人。最终进屋实体在这一步之前还在 x_px 720.9，和当时近门的一批分开追踪。
- #4721 在 (2,1) 种普通花，Journal 称「第3行铁桶已越过第0列，现有75阳光不足以用樱桃」。这条理由没有说明为何选择邻行。#4726 先前余额 25，海豚已越过零点，模型在 (3,0) 补荷叶。#4727 收取天降 25 后仅推进 42 tick 即战败，可支付仍为 0，在途 25。没有后续可用决策。

## 最后 27 个确认动作

全部位置为行动前 x_px，取一位小数。空值表示当步未找到该实体。合法数按类型计入不同落点和铲除对象。未选方案能否改变结果未知。

|步|tick|可付+在途|实际行动|合法动作数|632291337 位置|状态|
|---|---|---|---|---|---|---|
|4701|523616|0+0|wait|{'wait': 1, 'shovel': 29}|None|None|
|4702|523716|0+0|collect_sun|{'wait': 1, 'collect_sun': 2, 'shovel': 29}|None|None|
|4703|523816|25+0|collect_sun|{'wait': 1, 'plant': 14, 'collect_sun': 3, 'shovel': 29}|None|None|
|4704|523916|50+0|collect_sun|{'wait': 1, 'plant': 32, 'collect_sun': 2, 'shovel': 29}|None|None|
|4705|524016|75+0|collect_sun|{'wait': 1, 'plant': 50, 'collect_sun': 1, 'shovel': 28}|None|None|
|4706|524116|100+0|collect_sun|{'wait': 1, 'plant': 71, 'collect_sun': 1, 'shovel': 28}|None|None|
|4707|524216|125+0|lily_pad (3,1)|{'wait': 1, 'plant': 126, 'shovel': 27}|None|None|
|4708|524316|100+0|spikeweed (5,3)|{'wait': 1, 'plant': 74, 'shovel': 27}|766.1|dolphin_walking|
|4709|524416|0+0|wait|{'wait': 1, 'shovel': 28}|720.9|dolphin_into_pool|
|4710|524516|0+0|wait|{'wait': 1, 'shovel': 27}|720.9|dolphin_into_pool|
|4711|524616|0+0|wait|{'wait': 1, 'shovel': 26}|720.9|dolphin_into_pool|
|4712|524716|0+0|wait|{'wait': 1, 'shovel': 25}|626.4|dolphin_riding|
|4713|524816|0+0|wait|{'wait': 1, 'shovel': 25}|535.7|dolphin_riding|
|4714|524916|0+0|wait|{'wait': 1, 'shovel': 25}|445.0|dolphin_riding|
|4715|525016|0+0|wait|{'wait': 1, 'shovel': 25}|401.7|dolphin_riding|
|4716|525116|0+0|collect_sun|{'wait': 1, 'collect_sun': 1, 'shovel': 25}|365.4|dolphin_riding|
|4717|525216|25+0|wait|{'wait': 1, 'plant': 15, 'shovel': 24}|329.1|dolphin_riding|
|4718|525316|25+0|collect_sun|{'wait': 1, 'plant': 15, 'collect_sun': 2, 'shovel': 24}|292.8|dolphin_riding|
|4719|525416|50+0|collect_sun|{'wait': 1, 'plant': 31, 'collect_sun': 1, 'shovel': 22}|256.5|dolphin_riding|
|4720|525516|75+0|wait|{'wait': 1, 'plant': 47, 'shovel': 22}|220.2|dolphin_riding|
|4721|525616|75+0|sunflower (2,1)|{'wait': 1, 'plant': 47, 'shovel': 22}|184.0|dolphin_riding|
|4722|525716|25+0|wait|{'wait': 1, 'plant': 16, 'shovel': 21}|147.7|dolphin_riding|
|4723|525816|25+0|wait|{'wait': 1, 'plant': 16, 'shovel': 21}|111.4|dolphin_riding|
|4724|525916|25+0|wait|{'wait': 1, 'plant': 16, 'shovel': 21}|75.1|dolphin_riding|
|4725|526016|25+0|wait|{'wait': 1, 'plant': 16, 'shovel': 17}|1.8|dolphin_walking|
|4726|526116|25+0|lily_pad (3,0)|{'wait': 1, 'plant': 17, 'shovel': 16}|-40.3|dolphin_walking|
|4727|526216|0+0|collect_sun|{'wait': 1, 'collect_sun': 1, 'shovel': 13}|-80.7|dolphin_walking|

## #4727 行动前卡片

可支付为零，合法动作仅有等待、收阳和 13 个铲除对象。冷却为零也可能受支付或落点限制。

|槽|卡|模仿|费用|剩余冷却 tick|
|---|---|---|---|---|
|0|sunflower|None|50|151|
|1|pumpkin|None|125|0|
|2|imitater|pumpkin|125|0|
|3|spikeweed|None|100|0|
|4|jalapeno|None|125|201|
|5|cherry_bomb|None|150|0|
|6|ice_shroom|None|75|0|
|7|coffee_bean|None|75|0|
|8|umbrella_leaf|None|100|0|
|9|lily_pad|None|25|651|

证据位于 logs/task049c/game.jsonl 的 decision.before、legal_actions、transition.observation 及 native.jsonl。实体编号取原生 ID 尾段。离场由观测差分确认。Journal 记录的是当步判断，不能单独证明攻击者。炮损失、资金不足和失车均在进屋前出现，无法据此给三者分配因果权重。
