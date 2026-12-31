# Task 047E · 三个周期的目标与预测

每四旗结算，阶段内重新选卡不重置。所有目标版本为 v1，按周期独立登记。表中达标数按条件计，不作评分。

|周期|初始来源与条件|交接实测（同序）|满足|
|---|---|---|---|
|0–4|继承。折算 ≥10、余额 ≥750、三类工作投手 6 行、工作冰西瓜 ≥4 株、车 6|15、2750、6、6、6|5/5|
|4–8|#625 自定。折算 ≥15、余额 ≥1500、冰西瓜 6 行、炮 ≥2、四陆路各有地刺类及高坚果、车 6|5、100、6、2、4、4、6|5/7|
|8–12|#1077 自定。折算 ≥8、余额 ≥500、炮 ≥2、冰西瓜 6 行、车 6|8、50、2、6、6|4/5|

首周期覆盖计三类工作投手，冰西瓜按株数；后两周期直接按工作冰西瓜所在行计，七株只能覆盖六行。工作炮不要求已装填。四陆路地刺类按行计，不限定前后排，不能说明前沿都完整。第三周期不再登记地刺与高坚果，未声明撤下这两个条件的独立理由。余额与产能可同口径比较，阈值随周期改变。第 8 旗前 #1025 明知经济不足仍 KEEP，并让预测低于目标。第 8 旗后才以新 ID 重设，不能将其计为上周期达标。

## 实测与模型原始声明

每组先列正式交接实测，再列所有非空操作原文。预测按对应条件顺序，误差为实测减预测值或最近区间端点，区间内为零，null 未知。变化表按每次确认后的整组真假发生改变列出，含首次观测，1 满足、0 未满足。原始读数逐步保存在两段 milestones.json 的 timeline.progress。

### 0–4 旗

首次完成 #621 tick 72623（余额 2675，在途 25），正式交接 #624 tick 73547（余额 2750，在途 0）。

|ID|实测|相对目标差|整体满足|
|---|---|---|---|
|pool-start-supply|[15,2750]|[5,2000]|True|
|pool-start-coverage|[6,6]|[0,2]|True|
|pool-start-mowers|[6]|[0]|True|

按上述 ID 及字段顺序（不是按预测提交顺序） #1 `00001`，#48 `10001`，#98 `10101`，#294 `10111`，#409 `11111`，#423 `10111`，#528 `11111`。

|提交步|ID|预测|偏差|
|---|---|---|---|
|1|pool-start-coverage|[6,4]|[0,2]|
|1|pool-start-mowers|[null]|[null]|
|1|pool-start-supply|[12,[500,1000]]|[3,1750]|
|365|pool-start-coverage|[6,4]|[0,2]|
|365|pool-start-mowers|[6]|[0]|
|365|pool-start-supply|[15,[1500,3500]]|[0,0]|
|477|pool-start-coverage|[6,6]|[0,0]|
|477|pool-start-supply|[15,[750,2000]]|[0,750]|

#0 · initial

```json
[{"op":"ADD","id":"pool-start-supply","topic":"经济与资源","description":"完成第4旗时工作产阳折算至少10，余额至少750阳光","conditions":[["equivalent",{},"ge",10],["balance",{},"ge",750]]},{"op":"ADD","id":"pool-start-coverage","topic":"阵型与长期建设","description":"完成第4旗时六行均有工作中的卷心菜投手、西瓜投手或冰西瓜，至少4株冰西瓜工作中","conditions":[["rows",{"type":["cabbage_pult","melon_pult","winter_melon"],"working":true},"eq",6],["working",{"type":"winter_melon"},"ge",4]]},{"op":"ADD","id":"pool-start-mowers","topic":"应急防线","description":"完成第4旗时六辆车均可用","conditions":[["mowers",{},"eq",6]]}]
```

#1 · selection

```json
[{"op":"KEEP","id":"pool-start-coverage","version":1,"topic":"阵型与长期建设","reason":"六行投手与冰西瓜目标仍适用","news":"首段带两种投手及冰西瓜","relation":"支持六行持续火力","forecast":{"values":[6,4],"basis":"两段可分批补齐投手和升级","uncertainty":"第二段敌种及升级支出未知","change":"首次预测"}},{"op":"KEEP","id":"pool-start-mowers","version":1,"topic":"应急防线","reason":"车辆消耗后无法补充","news":"选卡时车辆列表为空","relation":"优先拦截逼近后排的敌人","forecast":{"values":[null],"basis":"待入场核对车辆","uncertainty":"初始可用数尚未确认","change":"首次预测"}},{"op":"KEEP","id":"pool-start-supply","version":1,"topic":"经济与资源","reason":"后续升级和救场需要储备","news":"起步50阳光，双卡扩产","relation":"保障持续补防","forecast":{"values":[12,[500,1000]],"basis":"先扩产再分批升级","uncertainty":"救场频率和第二段支出未知","change":"首次预测"}}]
```

#365 · selection

```json
[{"op":"KEEP","id":"pool-start-coverage","version":1,"topic":"阵型与长期建设","reason":"六行投手和四株冰西瓜已达标","news":"第2行第4列冰西瓜在位","relation":"先保护现有投手再建炮","forecast":{"values":[6,4],"basis":"双路设高坚果并携带西瓜补种卡","uncertainty":"水路末波升起可能造成损失","change":"维持原预测"}},{"op":"KEEP","id":"pool-start-mowers","version":1,"topic":"应急防线","reason":"六辆车均可用","news":"预告有海豚，窝瓜可立即使用","relation":"救场优先于建炮","forecast":{"values":[6],"basis":"六行已有投手，水路计划拦跳","uncertainty":"海豚出现时间和数量未知","change":"由未知改为预计六辆"}},{"op":"KEEP","id":"pool-start-supply","version":1,"topic":"经济与资源","reason":"现有产阳足以支持分步建设","news":"折算15，余额400，上一阶段实收6175","relation":"暂缓双子升级，建炮后积累储备","forecast":{"values":[15,[1500,3500]],"basis":"现有产阳持续工作，双路拦跳和首炮合计1025阳光","uncertainty":"收阳效率、补种及救场支出会影响余额","change":"上调产阳和余额预测"}}]
```

#477 · periodic

```json
[{"op":"KEEP","id":"pool-start-coverage","version":1,"topic":"阵型与长期建设","reason":"六行覆盖及四株冰西瓜目标已达成","news":"第五株冰西瓜已工作","relation":"补齐第3行减速","forecast":{"values":[6,6],"basis":"已有五株冰西瓜及一株可升级西瓜","uncertainty":"投手损失及救场支出","change":"冰西瓜预测由4升至6"}},{"op":"KEEP","id":"pool-start-supply","version":1,"topic":"经济与资源","reason":"产阳折算15，仍有11波待生成","news":"双炮建成后余额降至150","relation":"优先恢复储备","forecast":{"values":[15,[750,2000]],"basis":"近期实收约每秒17阳光，计划升级支出450","uncertainty":"剩余战斗时长与应急开销","change":"下调余额预测"}}]
```

### 4–8 旗

首次完成 #1073 tick 123735（余额 100，在途 0），正式交接 #1076 tick 124659（余额 100，在途 0）。

|ID|实测|相对目标差|整体满足|
|---|---|---|---|
|pool-8-supply|[5,100]|[-10,-1400]|False|
|pool-8-defense|[6,2,4,4,6]|[0,0,0,0,0]|True|

按上述 ID 及字段顺序（不是按预测提交顺序） #625 `1111001`，#647 `1111101`，#712 `1111111`，#769 `1111011`，#772 `1011011`，#776 `1011111`，#781 `1111111`，#818 `1011111`，#819 `1111111`，#825 `1011111`，#826 `1111111`，#829 `1011111`，#834 `1111111`，#838 `1011111`，#846 `1111111`，#928 `0111111`，#931 `0011111`，#935 `0111111`，#951 `0011111`。

|提交步|ID|预测|偏差|
|---|---|---|---|
|625|pool-8-supply|[15,[3000,6500]]|[-10,-2900]|
|625|pool-8-defense|[6,2,[3,4],[3,4],6]|[0,0,0,0,0]|
|809|pool-8-defense|[6,2,[3,4],[3,4],6]|[0,0,0,0,0]|
|809|pool-8-supply|[[14,15],[1500,4000]]|[-9,-1400]|
|1025|pool-8-defense|[6,2,[3,4],4,6]|[0,0,0,0,0]|
|1025|pool-8-supply|[[4,5],[0,500]]|[0,0]|

#625 · selection

```json
[{"op":"ADD","id":"pool-8-supply","topic":"经济与储备","reason":"维持持续补防能力","news":"第4旗末折算15株，余额2750","relation":"加固后积蓄阳光","description":"第8旗末保留至少15株等效产阳和1500阳光","tradeoff":"紧急补防可动用储备","rethink":"后排产阳受损或连续重建","conditions":[["equivalent",{},"ge",15],["balance",{},"ge",1500]],"forecast":{"values":[15,[3000,6500]],"basis":"上阶段净增2350，本阶段增加陆路屏障支出","uncertainty":"小丑损失与下阶段敌种未知","change":"新周期首测"}},{"op":"ADD","id":"pool-8-defense","topic":"阵型与防线","reason":"保留减速和炮击并补齐陆路屏障","news":"六行冰西瓜、双炮和六辆车齐备，陆路无地刺","relation":"陆路加固为当前首要目标","description":"第8旗末六行冰西瓜、双炮、四陆行地刺类及高坚果齐备，保留六辆车","tradeoff":"推迟第三门炮，先恢复受损行","rethink":"炮位失守或冰道持续封锁前沿","conditions":[["rows",{"type":"winter_melon","working":true},"eq",6],["working",{"type":"cob_cannon"},"ge",2],["rows",{"type":["spikeweed","spikerock"],"rows":[0,1,4,5],"working":true},"eq",4],["rows",{"type":"tall_nut","rows":[0,1,4,5],"working":true},"eq",4],["mowers",{},"eq",6]],"forecast":{"values":[6,2,[3,4],[3,4],6],"basis":"现有双炮和六行减速，陆路四行均有空位","uncertainty":"爆炸与碾压可能造成末波缺口","change":"新周期首测"}}]
```

#809 · selection

```json
[{"op":"KEEP","id":"pool-8-defense","version":1,"topic":"阵型与防线","reason":"现有五项均达标，继续守住至第8旗","news":"四陆行屏障齐备，预告矿工与巨人","relation":"优先护后排并用双炮保前沿","forecast":{"values":[6,2,[3,4],[3,4],6],"basis":"六行减速与双炮在位，备有补墙和地刺卡","uncertainty":"巨人砸击及炮弹空档可能造成缺口","change":"维持原预测"}},{"op":"KEEP","id":"pool-8-supply","version":1,"topic":"经济与储备","reason":"现有产阳和余额满足目标","news":"上阶段净支出800，现余1950阳光","relation":"先护产阳，余款充足再升级地刺","forecast":{"values":[[14,15],[1500,4000]],"basis":"现有15株等效产阳，计划投入四个南瓜","uncertainty":"矿工损耗和应急支出未知","change":"下调余额预测并计入产阳损失风险"}}]
```

#1025 · periodic

```json
[{"op":"KEEP","id":"pool-8-defense","version":1,"topic":"阵型与防线","reason":"五项条件当前均满足","news":"第1行巨人正在砸击，第4行前沿地刺王剩100血","relation":"优先保住六行减速和双炮","forecast":{"values":[6,2,[3,4],4,6],"basis":"四陆行均有后排地刺类或前沿地刺类，第4行仅有前沿地刺王","uncertainty":"末波敌群及巨人砸击","change":"高坚果预测收窄至四行"}},{"op":"KEEP","id":"pool-8-supply","version":1,"topic":"经济与储备","reason":"保留原目标供期末核对","news":"仅剩五株等效产阳和25阳光，本阶段无产阳卡","relation":"优先保住现有生产者，换卡后恢复","forecast":{"values":[[4,5],[0,500]],"basis":"已生成19波，近30秒实收225阳光","uncertainty":"末波持续时间及救场支出","change":"下调产阳和余额预测"}}]
```

### 8–12 旗

首次完成 #1654 tick 190155（余额 50，在途 0），正式交接 #1655 tick 191079（余额 50，在途 0）。

|ID|实测|相对目标差|整体满足|
|---|---|---|---|
|pool-12-supply|[8,50]|[0,-450]|False|
|pool-12-defense|[2,6,6]|[0,0,0]|True|

按上述 ID 及字段顺序（不是按预测提交顺序） #1077 `00111`，#1095 `10111`，#1323 `00111`，#1369 `10111`，#1476 `11111`，#1484 `10111`，#1486 `11111`，#1492 `10111`，#1508 `11111`，#1519 `10111`，#1521 `11111`，#1524 `10111`，#1530 `11111`，#1537 `10111`。

|提交步|ID|预测|偏差|
|---|---|---|---|
|1077|pool-12-supply|[[6,9],[100,700]]|[0,-50]|
|1077|pool-12-defense|[2,[5,6],[5,6]]|[0,0,0]|
|1241|pool-12-defense|[2,[5,6],[5,6]]|[0,0,0]|
|1241|pool-12-supply|[[6,8],[50,500]]|[0,0]|
|1359|pool-12-defense|[2,[5,6],[5,6]]|[0,0,0]|
|1359|pool-12-supply|[[6,8],[50,350]]|[0,0]|
|1550|pool-12-defense|[2,[5,6],[5,6]]|[0,0,0]|
|1550|pool-12-supply|[[6,8],[50,350]]|[0,0]|

#1077 · selection

```json
[{"op":"ADD","id":"pool-12-supply","topic":"经济恢复","reason":"上周期末产阳和余额均低于目标","news":"现有五株向日葵和100阳光","relation":"支持陆路扩产与应急支出","description":"第12旗末等效产阳至少8，余额至少500","tradeoff":"推迟扩炮与地刺王升级","rethink":"后排连续损失或补防耗尽储备","conditions":[["equivalent",{},"ge",8],["balance",{},"ge",500]],"forecast":{"values":[[6,9],[100,700]],"basis":"后排有一处空格和两处可替换地刺","uncertainty":"矿工袭击与补防支出","change":"新周期首次预测"}},{"op":"ADD","id":"pool-12-defense","topic":"核心阵型","reason":"双炮与六行减速支撑低储备过渡","news":"现有双炮、六行冰西瓜和六辆车","relation":"保护扩产期间的主力火力","description":"第12旗末保有双炮、六行工作冰西瓜和六辆车","tradeoff":"火力受损时优先修复并暂停扩产","rethink":"水炮受损或外侧行失去减速","conditions":[["working",{"type":"cob_cannon"},"ge",2],["rows",{"type":"winter_melon","working":true},"eq",6],["mowers",{},"eq",6]],"forecast":{"values":[2,[5,6],[5,6]],"basis":"上周期三项均守住，当前水路有双层屏障","uncertainty":"巨人突破与下一阶段预告未知","change":"新周期首次预测"}}]
```

#1241 · watch

```json
[{"op":"KEEP","id":"pool-12-defense","version":1,"topic":"核心阵型","reason":"双炮、六行冰西瓜和六辆车均在位","news":"矿工啃食后排，水路高坚果受袭","relation":"对应守阵目标","forecast":{"values":[2,[5,6],[5,6]],"basis":"水路双炮仍有高坚果遮挡","uncertainty":"后排矿工与巨人投掷小鬼","change":"维持原预测"}},{"op":"KEEP","id":"pool-12-supply","version":1,"topic":"经济恢复","reason":"八株花已工作，仍有时间蓄资","news":"近60秒净支出200，余额50","relation":"守阵后再积攒余款","forecast":{"values":[[6,8],[50,500]],"basis":"近期支出高于收入，补花空间有限","uncertainty":"后续应急消耗及花株损失","change":"下调产阳和余额预测上限"}}]
```

#1359 · selection

```json
[{"op":"KEEP","id":"pool-12-defense","version":1,"topic":"核心阵型","reason":"核心阵型与六辆车仍完整","news":"红眼巨人进入预告，双炮均在装填","relation":"首要目标","forecast":{"values":[2,[5,6],[5,6]],"basis":"水炮在位，陆路有地刺和高坚果","uncertainty":"红眼巨人数量及矿工出土时机未知","change":"维持原预测"}},{"op":"KEEP","id":"pool-12-supply","version":1,"topic":"经济恢复","reason":"第4行第2列可换回向日葵","news":"当前七株花，余额100，上阶段收支相抵","relation":"安全时补花蓄资","forecast":{"values":[[6,8],[50,350]],"basis":"上阶段消耗品支出1450，本阶段预告有红眼巨人","uncertainty":"补甲和爆炸卡支出取决于波次压力","change":"余额预测上限下调至350"}}]
```

#1550 · watch

```json
[{"op":"KEEP","id":"pool-12-defense","version":1,"topic":"核心阵型","reason":"核心阵型齐备","news":"双炮装填中，水路屏障受压","relation":"首要目标","forecast":{"values":[2,[5,6],[5,6]],"basis":"现有双炮、六行冰西瓜和六辆车","uncertainty":"末波水路突袭及红眼巨人推进","change":"维持预测"}},{"op":"KEEP","id":"pool-12-supply","version":1,"topic":"经济恢复","reason":"八株向日葵仍在工作","news":"余额225，近30秒净支出275","relation":"应急支出优先","forecast":{"values":[[6,8],[50,350]],"basis":"近期支出超过收入","uncertainty":"剩余波次的补防费用","change":"维持预测"}}]
```

初始继承只登记目标，#1 首次实战预测。#625、1077 均收到完整上期结算，无新目标预填。#809、1359 保持各自周期。11 次续段复查均无面板裁剪或声明解析问题，空数组仅表示本次未提交操作。不能从区间最终覆盖推断预测质量，尤其 #1025 距交接很近。
