# Task 047B · 目标与预测结算

两项目标均在空场声明。首次选卡至结束只有 KEEP 和空数组。没有 SKIP、修改、替换、放弃或新增目标。两次 ADD 分别给出首次预测，之后四轮共八次按目标更新，保留十条预测记录。两旗实际取 #384，预测取 #385 决定时对四旗的估计。

|主题|指标|初始目标|初始预测|两旗实际|两旗时预测|最终目标|四旗实际|相对初始和最终目标|
|---|---|---|---|---|---|---|---|---|
|经济与资源|工作等效单位|≥8|7–10|12|11–12|≥8|12|+4|
|经济与资源|可用阳光|≥400|200–850|375|400–1800|≥400|1600|+1200|
|阵型与长期建设|投手行数†|=6|5–6|6|6|=6|6|0|
|阵型与长期建设|工作冰西瓜数†|≥2|1–3|4|4–5|≥2|6|+4|

**† 是独立棋盘核对，程序正式结果均为 unknown。** 初始数组与预测解析正确。rows 的 type 是带 plant. 前缀的列表，working 的 type 是带该前缀的字符串。v1 要求单个目录短名，rows 本身也没有工作状态过滤。原始表达式、复查时的两个 null 读数及结算中的 null 均未改写。按模型原文在确认棋盘取工作中的 cabbage_pult、melon_pult、winter_melon、kernel_pult 行并集及工作 winter_melon 实体数，两端均可独立核对。经济项程序标记 full，两项均满足。所有条件都是期末存量。中途读数不代表当时已结算。

## 逐次预测

按等效单位、阳光、投手行、工作冰西瓜顺序。点误差为实际减预测，区间内为零，区间外减最近端点。后两项误差仅为上述独立核对。#0 为初始声明。#100、249、532、639 交空数组，没有新预测。

|决定步|决定前 tick|已完成旗|期末预测|期末误差†|
|---|---|---|---|---|
|0|426|0|[[7,10],[200,850],[5,6],[1,3]]|[2,750,0,3]|
|1|426|0|[[8,10],[200,850],[5,6],[1,2]]|[2,750,0,4]|
|195|23500|0|[[8,12],[300,850],[5,6],2]|[0,750,0,4]|
|385|44611|2|[[11,12],[400,1800],6,[4,5]]|[0,0,0,1]|
|480|57221|2|[12,[400,1600],6,6]|[0,0,0,0]|

最后一次更新在 #480。四项读数均落入最后声明的点或区间，其中阳光位于区间上界。阵型两项的程序误差仍为未知。

## 原始字段与依据

### #0 · tick 426 · 战略 v0

**经济与资源 · pool-economy-01 v1 · ADD**

- description　完成第4旗时保有至少8单位工作产阳折算和400阳光余额
- conditions　[["equivalent",{},"ge",8],["balance",{},"ge",400]]
- reason　建立持续供给和救场储备
- news　空场起步，初始50阳光
- relation　支持持续火力建设与临时补防
- tradeoff　扩产与留款会推迟重型火力建设
- rethink　若收阳挤占救场动作或产阳格频繁受损，重新评估供给规模
- forecast.values　[[7, 10], [200, 850]]
- forecast.basis　预计首段扩产，第二段集中补防
- forecast.uncertainty　第二段敌种、漏收与建炮时点未知
- forecast.change　首次预测

**阵型与长期建设 · pool-defense-01 v1 · ADD**

- description　完成第4旗时六行均有工作中的投手，至少两株冰西瓜工作中
- conditions　[["rows",{"type":["plant.cabbage_pult","plant.melon_pult","plant.winter_melon","plant.kernel_pult"]},"eq",6],["working",{"type":"plant.winter_melon"},"ge",2]]
- reason　建立六行常驻攻击和跨行减速
- news　首段敌种有限，水路无可靠车防
- relation　为后续水炮试验提供持续防守
- tradeoff　优先铺防可能推迟首门水炮
- rethink　若邻行减速收益有限或水路需要专门火力，重新评估布局
- forecast.values　[[5, 6], [1, 3]]
- forecast.basis　预计先铺廉价投手，再分批升级
- forecast.uncertainty　第二段损耗和升级卡刷新影响期末在位数量
- forecast.change　首次预测


### #1 · tick 426 · 战略 v1

**经济与资源 · pool-economy-01 v1 · KEEP**

- reason　保留产阳和救场储备目标
- news　起始50阳光，选用双向日葵卡
- relation　优先扩产并为防线留款
- forecast.values　[[8, 10], [200, 850]]
- forecast.basis　双卡可交替补花
- forecast.uncertainty　实收与救场支出尚无记录
- forecast.change　产阳预测下限升至8

**阵型与长期建设 · pool-defense-01 v1 · KEEP**

- reason　六行投手和两株冰西瓜仍适合首周期
- news　空场起步，预告有铁桶
- relation　先补六行再升级
- forecast.values　[[5, 6], [1, 2]]
- forecast.basis　本段可建卷心菜和冰西瓜
- forecast.uncertainty　后两旗预告及损耗未知
- forecast.change　冰西瓜预测上限降至2株


### #195 · tick 23500 · 战略 v3

**经济与资源 · pool-economy-01 v1 · KEEP**

- reason　现有产阳高于目标
- news　近60秒净增200阳光
- relation　支撑升级及救场储备
- forecast.values　[[8, 12], [300, 850]]
- forecast.basis　当前12单位产阳和450阳光
- forecast.uncertainty　后续补植和升级开支未知
- forecast.change　提高产阳上限和余额下限

**阵型与长期建设 · pool-defense-01 v1 · KEEP**

- reason　六行投手齐备
- news　第1行已有升级前置，第4行冰西瓜工作中
- relation　支持双冰西瓜建设
- forecast.values　[[5, 6], 2]
- forecast.basis　升级需250阳光，冷却剩401步
- forecast.uncertainty　后续敌种和投手损失未知
- forecast.change　冰西瓜预测提高至2株


### #385 · tick 44611 · 战略 v5

**经济与资源 · pool-economy-01 v1 · KEEP**

- reason　保留产阳能力和换卡储备
- news　当前折算12，余额375，上段净增325
- relation　首炮支出服从救场储备
- forecast.values　[[11, 12], [400, 1800]]
- forecast.basis　开场已有12株向日葵，主要建设支出约1550
- forecast.uncertainty　收阳效率和后续补种支出影响余额
- forecast.change　上调产阳与余额预测

**阵型与长期建设 · pool-defense-01 v1 · KEEP**

- reason　六行投手与冰西瓜目标仍适用
- news　现有六行投手和4株冰西瓜
- relation　优先护住第5行并拦海豚
- forecast.values　[6, [4, 5]]
- forecast.basis　六行各有卷心菜投手，另有六株西瓜类投手
- forecast.uncertainty　末波升敌和第5行受损可能降低覆盖
- forecast.change　上调两项预测


### #480 · tick 57221 · 战略 v6

**经济与资源 · pool-economy-01 v1 · KEEP**

- reason　首炮建成后仍需恢复储备
- news　12株向日葵工作，近30秒净增450阳光
- relation　支持救场和后续建设
- forecast.values　[12, [400, 1600]]
- forecast.basis　首炮支出750，后续继续收集阳光
- forecast.uncertainty　救场支出和剩余战斗时间未知
- forecast.change　产阳预测收窄至12，余额上限下调

**阵型与长期建设 · pool-defense-01 v1 · KEEP**

- reason　六行持续火力仍是首要目标
- news　六株冰西瓜均工作
- relation　维持首炮建设期间的防线
- forecast.values　[6, 6]
- forecast.basis　六行各有卷心菜投手和冰西瓜
- forecast.uncertainty　末波水路升敌可能造成损失
- forecast.change　冰西瓜预测上调至6株
