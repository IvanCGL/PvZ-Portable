# Task 048C · 从空场至第 21 旗第 9 波

共完成 20 旗。八旗时 2500 阳光、折算 15、六车。至十六旗仍有六车和六行冰西瓜，但余额只剩 625。第十七旗开始的两段连续净支出，同时出现生产实体减少。二十旗剩四车，最后一段只余水路两车。

## 同局账本

以全局确认步为索引。每段 100 有效 tick 为一秒，仅计行动前为 playing 的时间。余额按可支付+在途显示，实收含已点击在途，初始 50。全局 2898.92 秒，收 44700，付 44725，净 −25，终局 0+25。在位投入沿升级链计历史支付，不重复计入支出。普、双为工作产阳实体。

|旗|起步|末步|战斗秒|收|付|净|收/s|付/s|净/s|余额|普|双|折算|在位投入|占格|车|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|2|1|382|408.33|6625|6075|550|16.22|14.88|1.35|600+0|11|2|15|3825|23|6|
|4|383|660|302.98|5375|3900|1475|17.74|12.87|4.87|2075+0|11|2|15|7400|31|6|
|6|661|850|209.84|3700|4275|-575|17.63|20.37|-2.74|1500+0|11|2|15|11575|44|6|
|8|851|1031|202.83|3500|2500|1000|17.26|12.33|4.93|2500+0|11|2|15|12975|50|6|
|10|1032|1250|243.38|3950|4125|-175|16.23|16.95|-0.72|2325+0|9|2|13|15675|54|6|
|12|1251|1431|198.34|3075|3900|-825|15.5|19.66|-4.16|1500+0|9|2|13|17625|53|6|
|14|1432|1686|266.26|4075|5025|-950|15.3|18.87|-3.57|550+0|9|2|13|15650|46|6|
|16|1687|1949|277.65|4400|4325|75|15.85|15.58|0.27|625+0|9|2|13|15825|48|6|
|18|1950|2262|319.5|4750|5225|-475|14.87|16.35|-1.49|150+0|6|2|10|12625|35|6|
|20|2263|2551|297.69|3775|3800|-25|12.68|12.76|-0.08|125+0|5|1|7|8575|24|4|
|20 后战败|2552|2723|172.12|1475|1575|-100|8.57|9.15|-0.58|0+25|3|0|3|7650|21|2|

|旗|经济|持续攻击含刺|防御|底座|消耗品|被动离场|铲|发炮|
|---|---|---|---|---|---|---|---|---|
|2|1000|4550|0|200|325|10|0|0|
|4|0|2950|500|125|325|0|0|8|
|6|0|3700|500|75|0|1|0|9|
|8|100|1600|575|75|150|4|2|9|
|10|50|2300|1000|100|675|0|5|10|
|12|0|2350|1125|0|425|9|3|10|
|14|0|2000|1750|0|1275|25|4|9|
|16|0|600|1750|0|1975|3|2|14|
|18|50|850|1500|0|2825|32|1|17|
|20|100|1300|0|0|2400|22|0|16|
|20 后战败|200|200|250|0|925|15|0|10|

全局 333 次购买，升级离场 25、铲除 17、正常瞬时离场 108、确认被动离场 121、终局在位 48，另 14 个离场类型不确定（10 刺、2 高坚果、2 甲）。下表及分段被动离场依公开空间记录，不推定攻击者。发炮只计动作，原生建弹 112 次，未据此推定命中。

棋盘行列从零起，按底座、主植物、防护层叠写。莲为睡莲，花与双为普通及双子向日葵，卷为卷心菜，瓜与冰为西瓜及冰西瓜，炮与箭头共一门炮，高为高坚果，刺与岩为地刺与地刺王，甲为南瓜头，伞为叶子保护伞，忧为忧郁菇。星号表示非工作，点为空。炮的工作状态不代表装填完成。

## 2 · seed_selection · tick 42846

预告　buckethead、conehead、ducky_tube、normal

#1 选卡　sunflower、仿sunflower、potato_mine、squash、cherry_bomb、lily_pad、cabbage_pult、melon_pult、winter_melon、twin_sunflower

阶段目标原文　空场以双向日葵扩产，按来敌建立六行火力。首段预告铁桶，优先保障近身救场和第1、4行减速。水炮留到换卡后建设。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|花|卷|瓜|·|·|·|·|
|1|花|花|花|冰|·|·|·|·|·|
|2|·|·|·|莲花|·|·|·|·|·|
|3|·|·|·|莲卷|莲冰|·|·|·|·|
|4|双|花|花|卷|冰|·|·|·|·|
|5|花|花|花|卷|卷|瓜|·|·|·|

在位实体　sunflower 11、lily_pad 3、cabbage_pult 5、winter_melon 3、twin_sunflower 2、melon_pult 2。

购买支出（含重建）　sunflower 650、potato_mine 75、lily_pad 200、cabbage_pult 700、melon_pult 2400、winter_melon 1450、squash 100、twin_sunflower 350、cherry_bomb 150。

主动移除　无。

被动离场　#344 winter_melon [[2, 5]]、#352 winter_melon [[2, 5]]、#354 lily_pad [[2, 6]]、#357 lily_pad [[2, 5]]、#361 lily_pad [[2, 5]]、#369 cabbage_pult [[2, 4]]、#370 melon_pult [[2, 5]]、#373 cabbage_pult [[2, 4]]、#374 lily_pad [[2, 5]]、#376 lily_pad [[2, 4]]。

## 4 · seed_selection · tick 74676

预告　conehead、ducky_tube、newspaper、normal、pogo

#383 选卡　jalapeno、squash、lily_pad、melon_pult、winter_melon、kernel_pult、cob_cannon、cherry_bomb、tall_nut、pumpkin

阶段目标原文　先解第2行近敌，恢复该行投手并补第四株冰西瓜。预告有跳跳僵尸，按实际来路布高坚果，留足救场资金后建首门水炮。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|花|卷|冰|·|·|高|·|
|1|花|花|花|冰|·|·|·|·|·|
|2|·|莲炮|莲→|莲花|莲冰|·|·|·|·|
|3|·|莲炮|莲→|莲卷|莲冰甲|·|·|·|·|
|4|双|花|花|卷|冰|·|·|高|·|
|5|花|花|花|卷|卷|冰|·|高|·|

在位实体　sunflower 11、lily_pad 8、cabbage_pult 5、winter_melon 6、twin_sunflower 2、cob_cannon 2、tall_nut 3、pumpkin 1。

购买支出（含重建）　lily_pad 125、jalapeno 125、melon_pult 300、winter_melon 1200、kernel_pult 400、cob_cannon 1050、tall_nut 375、squash 50、pumpkin 125、cherry_bomb 150。

主动移除　无。

被动离场　无。

## 6 · seed_selection · tick 97192

预告　conehead、ducky_tube、normal、pogo、zamboni

#661 选卡　spikeweed、spikerock、tall_nut、pumpkin、jalapeno、squash、cherry_bomb、仿jalapeno、melon_pult、lily_pad

阶段目标原文　守住六行减速和双炮，优先拦截冰车与跳跳僵尸。保留至少300阳光应急，暂缓拆除第0列花群，保留水路第5至8列救场空间。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|花|卷|冰|瓜|·|高|岩|
|1|花|花|花|冰|瓜|瓜|·|高|岩|
|2|·|莲炮|莲→|莲花|莲冰甲|莲瓜甲|·|·|·|
|3|·|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜|·|·|
|4|双|花|花|卷|冰|瓜|·|高|岩|
|5|花|花|花|卷|卷|冰|瓜|高|岩|

在位实体　sunflower 11、lily_pad 11、cabbage_pult 5、winter_melon 6、twin_sunflower 2、cob_cannon 2、tall_nut 4、pumpkin 4、spikerock 4、melon_pult 8。

购买支出（含重建）　tall_nut 125、spikeweed 500、spikerock 800、pumpkin 375、melon_pult 2400、lily_pad 75。

主动移除　无。

被动离场　#771 spikeweed [[0, 8]]。

## 8 · seed_selection · tick 119007

预告　catapult、conehead、ducky_tube、ladder、normal、pole_vaulter

#851 选卡　umbrella_leaf、sunflower、pumpkin、cherry_bomb、jalapeno、squash、tall_nut、spikeweed、lily_pad、melon_pult

阶段目标原文　应对投篮车、扶梯和撑杆，先护后排再恢复储备。保留六行减速、双炮和现有前沿，暂缓第0列换刺。水路第7至8列留作救场。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|花|卷|冰|瓜|瓜|高甲|刺|
|1|花|伞|花|冰|瓜|瓜|瓜|高|岩|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|·|·|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|·|·|
|4|双|伞|花|卷|冰|瓜|瓜|高|刺|
|5|花|花|花|卷|卷|冰|瓜|高|岩|

在位实体　sunflower 11、lily_pad 14、cabbage_pult 5、winter_melon 6、twin_sunflower 2、cob_cannon 2、tall_nut 4、pumpkin 7、spikerock 2、melon_pult 12、umbrella_leaf 2、spikeweed 2。

购买支出（含重建）　lily_pad 75、sunflower 100、umbrella_leaf 200、pumpkin 375、melon_pult 1200、spikeweed 400、cherry_bomb 150。

主动移除　#854 sunflower (1,1)、#862 sunflower (4,1)。

被动离场　#984 spikerock [[0, 8]]、#989 spikerock [[4, 8]]、#990 spikeweed [[0, 8]]、#1017 spikeweed [[4, 8]]。

## 10 · seed_selection · tick 144877

预告　buckethead、conehead、dancer、digger、ducky_tube、newspaper、normal

#1032 选卡　sunflower、pumpkin、fume_shroom、coffee_bean、gloom_shroom、cherry_bomb、jalapeno、lily_pad、melon_pult、spikeweed

阶段目标原文　预告有矿工，先在第1行第0列试建醒忧郁菇，兼顾第0行。保留双子和双伞，维持六行减速及双炮。第0行第7列有梯，留意越墙敌人。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花|花|卷|冰|瓜|瓜甲|高甲|刺|
|1|忧甲|伞|花|冰|瓜|瓜|瓜|高|岩|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜|
|4|双甲|伞|花|卷|冰|瓜|瓜|高|刺|
|5|忧甲|花|花|卷|卷|冰|瓜|高甲|岩|

在位实体　sunflower 9、lily_pad 18、cabbage_pult 5、winter_melon 6、twin_sunflower 2、cob_cannon 2、tall_nut 4、pumpkin 15、spikerock 2、melon_pult 16、umbrella_leaf 2、spikeweed 2、gloom_shroom 2。

购买支出（含重建）　pumpkin 1000、fume_shroom 150、coffee_bean 150、gloom_shroom 350、sunflower 50、jalapeno 375、melon_pult 1800、lily_pad 100、cherry_bomb 150。

主动移除　#1034 sunflower (1,0)、#1048 sunflower (5,0)、#1094 melon_pult (0,6)、#1142 sunflower (5,0)、#1194 melon_pult (0,6)。

被动离场　无。

## 12 · seed_selection · tick 166243

预告　conehead、dancer、digger、ducky_tube、jack_in_the_box、normal、pole_vaulter、zamboni

#1251 选卡　pumpkin、仿pumpkin、spikeweed、jalapeno、cherry_bomb、lily_pad、melon_pult、winter_melon、sunflower、tall_nut

阶段目标原文　守住双炮和六行减速，观察矿工在两株忧郁菇附近的走向。水路已满，留意小丑爆炸和末波水中升起造成的连片缺口。优先护住双子和水路末列，保留补投手资金。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花|花|卷|冰|瓜|冰甲|高甲|刺|
|1|忧甲|伞|花|冰|瓜|瓜|瓜|高甲|岩|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|双甲|伞|花|卷|冰|冰|瓜甲|高|·|
|5|忧甲|花|花|卷|卷|冰|冰甲|高甲|刺|

在位实体　sunflower 9、lily_pad 18、cabbage_pult 5、winter_melon 9、twin_sunflower 2、cob_cannon 2、tall_nut 4、pumpkin 20、spikerock 1、melon_pult 13、umbrella_leaf 2、gloom_shroom 2、spikeweed 2。

购买支出（含重建）　pumpkin 1125、winter_melon 1650、spikeweed 700、cherry_bomb 300、jalapeno 125。

主动移除　#1344 pumpkin (5,7)、#1378 pumpkin (0,0)、#1408 pumpkin (4,7)。

被动离场　#1331 spikeweed [[0, 8]]、#1347 spikeweed [[4, 8]]、#1353 spikeweed [[0, 8]]、#1366 spikeweed [[4, 8]]、#1385 spikeweed [[4, 8]]、#1390 pumpkin [[0, 8]]、#1391 spikeweed [[0, 8]]、#1421 spikeweed [[4, 8]]、#1421 spikerock [[5, 8]]。

## 14 · seed_selection · tick 194401

预告　catapult、conehead、digger、ducky_tube、jack_in_the_box、normal、pogo、pole_vaulter、redeye_gargantuar、zamboni

#1432 选卡　pumpkin、仿pumpkin、spikeweed、jalapeno、cherry_bomb、ice_shroom、coffee_bean、lily_pad、melon_pult、tall_nut

阶段目标原文　应对红眼巨人、冰车和矿工，维持双炮与六行减速。两炮装填期间留出冰菇唤醒位，优先恢复第4行拦车能力。暂停追加冰西瓜，保留救场资金。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花|花|卷|冰|瓜|高|·|·|
|1|忧甲|伞|花甲|冰|瓜|瓜|瓜甲|刺|·|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|双甲|伞|花甲|卷|冰|冰|·|·|·|
|5|忧甲|花|花|卷|卷|冰甲|冰甲|·|·|

在位实体　sunflower 9、lily_pad 18、cabbage_pult 5、winter_melon 8、twin_sunflower 2、cob_cannon 2、pumpkin 19、melon_pult 12、umbrella_leaf 2、gloom_shroom 2、tall_nut 1、spikeweed 1。

购买支出（含重建）　spikeweed 1100、pumpkin 1375、cherry_bomb 450、jalapeno 375、ice_shroom 225、coffee_bean 225、tall_nut 375、melon_pult 900。

主动移除　#1440 pumpkin (0,7)、#1468 pumpkin (5,7)、#1502 pumpkin (5,7)、#1622 pumpkin (4,2)。

被动离场　#1525 spikeweed [[0, 8]]、#1525 spikeweed [[4, 8]]、#1525 spikeweed [[5, 8]]、#1532 spikeweed [[0, 8]]、#1540 pumpkin [[4, 7]]、#1540 tall_nut [[4, 7]]、#1543 melon_pult [[4, 6]]、#1543 pumpkin [[4, 6]]、#1544 spikerock [[1, 8]]、#1544 spikeweed [[5, 8]]、#1546 pumpkin [[0, 7]]、#1546 tall_nut [[0, 7]]、#1550 pumpkin [[0, 6]]、#1550 winter_melon [[0, 6]]、#1554 pumpkin [[1, 7]]、#1554 tall_nut [[1, 7]]、#1556 pumpkin [[5, 7]]、#1562 tall_nut [[5, 7]]、#1565 melon_pult [[0, 6]]、#1565 pumpkin [[0, 6]]、#1584 melon_pult [[0, 6]]、#1586 spikeweed [[4, 7]]、#1601 spikeweed [[5, 8]]、#1614 spikeweed [[4, 7]]、#1651 melon_pult [[4, 6]]。

## 16 · seed_selection · tick 223698

预告　buckethead、conehead、dancer、dolphin_rider、ducky_tube、football、ladder、normal、pogo、screen_door

#1687 选卡　pumpkin、仿pumpkin、cherry_bomb、jalapeno、ice_shroom、coffee_bean、tall_nut、sunflower、melon_pult、winter_melon

阶段目标原文　守住第15至16旗，优先保护第4行后排和六行减速。预告有梯子、跳跳和海豚，留爆破应对越障。维持至少12等效产阳，争取期末存阳1500。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花|花|卷|冰甲|高甲|高甲|·|·|
|1|忧甲|伞|花甲|冰甲|瓜|瓜|瓜甲|刺|高甲|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|双甲|伞|花甲|卷甲|冰|冰|高甲|·|·|
|5|忧甲|花|花|卷|卷|冰甲|·|高甲|·|

在位实体　sunflower 9、lily_pad 18、cabbage_pult 5、winter_melon 7、twin_sunflower 2、cob_cannon 2、pumpkin 26、melon_pult 11、umbrella_leaf 2、gloom_shroom 2、tall_nut 5、spikeweed 1。

购买支出（含重建）　pumpkin 1250、cherry_bomb 750、ice_shroom 300、coffee_bean 300、jalapeno 625、tall_nut 500、winter_melon 600。

主动移除　#1703 pumpkin (4,2)、#1773 pumpkin (1,0)。

被动离场　#1837 winter_melon [[0, 5]]、#1938 pumpkin [[5, 6]]、#1940 winter_melon [[5, 6]]。

## 18 · seed_selection · tick 257180

预告　balloon、bungee、conehead、dancer、digger、ducky_tube、gargantuar、normal、pole_vaulter、redeye_gargantuar、snorkel

#1950 选卡　blover、pumpkin、仿pumpkin、cherry_bomb、jalapeno、ice_shroom、coffee_bean、sunflower、melon_pult、winter_melon

阶段目标原文　守住第17至18旗。预告有气球、蹦极和两类巨人，优先保留防空及爆发费用。第0行第4列冰西瓜仅余56血，重点保护其前挡并准备恢复减速。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花甲|·|·|·|·|·|·|·|
|1|忧甲|伞|·|冰甲|冰|瓜|瓜甲|·|·|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|双甲|伞甲|·|·|·|瓜|·|·|·|
|5|忧甲|花|花|卷|卷|冰甲|·|·|·|

在位实体　sunflower 6、lily_pad 18、cabbage_pult 3、winter_melon 5、twin_sunflower 2、cob_cannon 2、pumpkin 19、melon_pult 11、umbrella_leaf 2、gloom_shroom 2。

购买支出（含重建）　winter_melon 550、cherry_bomb 900、pumpkin 1500、ice_shroom 300、coffee_bean 300、jalapeno 625、blover 700、sunflower 50、melon_pult 300。

主动移除　#2066 pumpkin (5,7)。

被动离场　#1969 pumpkin [[1, 8]]、#1990 pumpkin [[1, 8]]、#2012 pumpkin [[0, 6]]、#2013 pumpkin [[1, 8]]、#2015 pumpkin [[5, 7]]、#2065 winter_melon [[4, 4]]、#2081 pumpkin [[1, 8]]、#2088 pumpkin [[5, 7]]、#2104 pumpkin [[1, 8]]、#2104 tall_nut [[1, 8]]、#2126 spikeweed [[1, 7]]、#2137 pumpkin [[5, 7]]、#2137 tall_nut [[5, 7]]、#2148 sunflower [[0, 2]]、#2159 pumpkin [[4, 6]]、#2159 tall_nut [[4, 6]]、#2163 sunflower [[0, 1]]、#2166 tall_nut [[0, 6]]、#2168 pumpkin [[1, 2]]、#2171 sunflower [[1, 2]]、#2173 pumpkin [[5, 0]]、#2179 pumpkin [[4, 5]]、#2179 winter_melon [[4, 5]]、#2187 pumpkin [[0, 5]]、#2187 tall_nut [[0, 5]]、#2190 pumpkin [[4, 2]]、#2191 sunflower [[4, 2]]、#2197 cabbage_pult [[4, 3]]、#2197 pumpkin [[4, 3]]、#2212 cabbage_pult [[0, 3]]、#2260 pumpkin [[0, 4]]、#2260 winter_melon [[0, 4]]。

## 20 · seed_selection · tick 288481

预告　balloon、catapult、conehead、dancer、digger、ducky_tube、ladder、newspaper、normal、pogo、screen_door、zamboni

#2263 选卡　blover、sunflower、melon_pult、winter_melon、spikeweed、pumpkin、cherry_bomb、jalapeno、ice_shroom、coffee_bean

阶段目标原文　第19至20旗先恢复第0行持续火力，再补第0、4行减速。预留100阳光防空，利用双炮轮流支援陆路。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|花甲|·|·|·|·|·|·|·|
|1|忧甲|·|·|·|·|·|·|·|·|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|·|伞甲|·|·|·|·|·|·|·|
|5|忧甲|花|·|·|·|·|·|·|·|

在位实体　sunflower 5、lily_pad 18、cabbage_pult 1、twin_sunflower 1、winter_melon 2、cob_cannon 2、pumpkin 15、melon_pult 8、umbrella_leaf 1、gloom_shroom 2。

购买支出（含重建）　jalapeno 750、cherry_bomb 600、ice_shroom 225、sunflower 100、coffee_bean 225、melon_pult 300、spikeweed 1000、blover 600。

主动移除　无。

被动离场　#2343 sunflower [[0, 5]]、#2360 spikeweed [[4, 8]]、#2379 pumpkin [[5, 5]]、#2379 winter_melon [[5, 5]]、#2386 spikeweed [[4, 6]]、#2393 melon_pult [[1, 6]]、#2393 pumpkin [[1, 6]]、#2394 melon_pult [[4, 5]]、#2403 spikeweed [[4, 6]]、#2416 cabbage_pult [[5, 4]]、#2421 melon_pult [[1, 5]]、#2429 sunflower [[0, 4]]、#2434 melon_pult [[0, 3]]、#2513 pumpkin [[4, 0]]、#2516 twin_sunflower [[4, 0]]、#2517 spikeweed [[0, 4]]、#2518 winter_melon [[1, 4]]、#2523 pumpkin [[1, 3]]、#2523 winter_melon [[1, 3]]、#2540 umbrella_leaf [[1, 1]]、#2543 cabbage_pult [[5, 3]]、#2551 sunflower [[5, 2]]。

## 20 后战败 · lost · tick 306301

预告　balloon、buckethead、conehead、dancer、digger、ducky_tube、football、ladder、normal、screen_door、snorkel、zamboni

#2552 选卡　blover、squash、cherry_bomb、pumpkin、sunflower、melon_pult、winter_melon、spikeweed、ice_shroom、coffee_bean

阶段目标原文　先守无车的第4、5行，保住双炮和产阳。陆路已无投手，争取先恢复下侧两行持续火力。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|·|·|·|·|·|·|·|·|·|
|1|·|·|·|·|·|·|·|·|·|
|2|莲花|莲炮|莲→|莲花|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|3|莲花|莲炮|莲→|莲卷|莲冰甲|莲瓜甲|莲瓜甲|莲瓜甲|莲瓜甲|
|4|·|刺|·|·|刺|·|·|·|·|
|5|忧甲|·|·|·|·|·|·|·|·|

在位实体　lily_pad 18、sunflower 3、cabbage_pult 1、winter_melon 2、cob_cannon 2、pumpkin 11、melon_pult 8、gloom_shroom 1、spikeweed 2。

购买支出（含重建）　squash 250、sunflower 200、cherry_bomb 450、ice_shroom 150、coffee_bean 75、pumpkin 250、spikeweed 200。

主动移除　无。

被动离场　#2556 sunflower [[5, 1]]、#2564 pumpkin [[1, 0]]、#2632 pumpkin [[0, 1]]、#2634 sunflower [[0, 1]]、#2639 pumpkin [[0, 0]]、#2644 pumpkin [[1, 0]]、#2646 pumpkin [[0, 0]]、#2647 twin_sunflower [[0, 0]]、#2648 gloom_shroom [[1, 0]]、#2654 pumpkin [[4, 1]]、#2658 umbrella_leaf [[4, 1]]、#2682 sunflower [[4, 1]]、#2693 sunflower [[5, 1]]、#2716 sunflower [[4, 0]]、#2721 sunflower [[1, 0]]。
