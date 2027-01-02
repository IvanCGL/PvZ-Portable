# Task 049C · 从空场至自然战败

沿用 049B 的阶段账本，按有效 tick / 100 计秒。余额为可支付加在途，普和双为工作普通花和双子，双子折算 2。在位投入按存续实体及升级前置累计，跨段存量不重新记支出。两段共实收 75725，实付 75750，初始 50，终局 0 可支付另有 25 在途。最后一行是未完成的两旗段。

|旗|起步|末步|战斗秒|收|付|净|收/s|付/s|净/s|余额|普|双|折算|在位投入|占格|车|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|2|1|353|412.95|5175|4825|350|12.53|11.68|0.85|400+0|10|0|10|4400|22|6|
|4|354|646|330.03|5400|3350|2050|16.36|10.15|6.21|2450+0|5|5|15|6675|24|6|
|6|647|920|296.61|5450|6325|-875|18.37|21.32|-2.95|1575+0|4|6|16|10825|35|6|
|8|921|1155|260.39|4375|3875|500|16.8|14.88|1.92|2075+0|2|6|14|13900|38|6|
|10|1156|1466|340.86|5225|6225|-1000|15.33|18.26|-2.93|1075+0|2|4|10|15800|41|6|
|12|1467|1775|317.91|5600|5300|300|17.62|16.67|0.94|1375+0|0|8|16|17950|38|6|
|14|1776|2081|308.92|5550|5775|-225|17.97|18.69|-0.73|1150+0|0|7|14|19175|40|6|
|16|2082|2340|288.71|4775|2125|2650|16.54|7.36|9.18|3800+0|0|7|14|19475|42|6|
|18|2341|2647|327.16|5275|6475|-1200|16.12|19.79|-3.67|2600+0|0|6|12|19525|45|6|
|20|2648|2906|270.01|4075|5650|-1575|15.09|20.93|-5.83|1025+0|0|5|10|19075|42|6|
|22|2907|3269|373.35|5425|5925|-500|14.53|15.87|-1.34|525+0|0|6|12|20000|45|6|
|24|3270|3653|408.73|6050|5950|100|14.8|14.56|0.24|625+0|0|6|12|18000|37|6|
|26|3654|3994|358.44|4775|5250|-475|13.32|14.65|-1.33|150+0|1|4|9|18075|43|6|
|28|3995|4358|368.98|4400|4400|0|11.92|11.92|0.0|150+0|2|4|10|15850|35|6|
|29 后战败|4359|4727|374.16|4175|4300|-125|11.16|11.49|-0.33|0+25|0|1|2|2400|8|5|

|旗|经济|持续攻击含刺|防御|底座|消耗品|被动离场|铲|发炮|
|---|---|---|---|---|---|---|---|---|
|2|500|3500|375|175|275|2|0|0|
|4|1250|1450|250|75|325|1|3|8|
|6|400|5000|375|50|500|8|0|9|
|8|0|2400|950|0|525|0|3|11|
|10|0|1825|2375|50|1975|3|7|15|
|12|1800|1100|1375|0|1025|14|5|12|
|14|600|2225|1375|0|1575|12|8|14|
|16|0|0|375|50|1700|0|1|14|
|18|0|1700|1325|75|3375|23|2|15|
|20|950|1300|1225|25|2150|17|5|13|
|22|450|1300|1500|100|2575|15|3|18|
|24|0|1700|1625|25|2600|38|3|23|
|26|50|700|1925|25|2550|13|2|19|
|28|650|300|375|0|3075|32|0|20|
|29 后战败|150|1700|725|75|1650|80|3|19|

从 16 旗 3800 降至 22 旗 525，连续三段净额 −1200、−1575、−500。随后一段净增 100。26 至 28 旗净额为零，28 旗交接仍有双炮和六车，终段则出现 80 条按阶段工具归类的被动离场。实体生命周期另列升级、瞬时、铲除及未知，不能把全部离场归为敌人击杀。

## 读图和时序

行列从 0 起。花为普通向日葵，双为双子，莲为底座，卷为卷心菜，瓜为西瓜，冰为冰西瓜，忧为忧郁菇，窝为窝瓜，伞为保护伞，甲为南瓜，刺与岩分别为地刺和地刺王。星号表示未工作，箭头表示同门炮的延伸。每段炮击列出全局步及距上一次确认发射动作的秒数，跨段连续，首发无前值。Observer 共记录 210 次炮弹生成，这里不估计命中收益。

## 2 · seed_selection · tick 43308

预告　buckethead、conehead、ducky_tube、normal

#1 选卡　sunflower、仿sunflower、cabbage_pult、lily_pad、potato_mine、squash、cherry_bomb、pumpkin、melon_pult、winter_melon

阶段目标原文　首两旗用双花扩产，六行各建一株卷心菜投手，优先保护两条水路。争取先升级受压陆行，留款供下段首炮。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|花|花|冰|卷|·|·|·|·|·|
|1|花|花|冰|卷|·|·|·|·|·|
|2|莲花|莲瓜|·|莲卷|·|·|·|·|·|
|3|莲花|莲瓜|·|莲卷甲|·|·|·|·|·|
|4|花|花|冰|卷|·|·|·|·|·|
|5|花|花|卷|冰甲|·|·|·|·|·|

在位实体　sunflower 10、lily_pad 6、cabbage_pult 6、pumpkin 2、winter_melon 4、melon_pult 2。

购买支出（含重建）　sunflower 500、potato_mine 75、lily_pad 175、cabbage_pult 600、pumpkin 375、melon_pult 1800、winter_melon 1100、cherry_bomb 150、squash 50。

主动移除　无。

被动离场　#337 lily_pad [[2, 4]]、#345 pumpkin [[2, 3]]。

炮击　无

## 4 · seed_selection · tick 77843

预告　conehead、ducky_tube、newspaper、normal、pogo

#354 选卡　twin_sunflower、lily_pad、kernel_pult、cob_cannon、pumpkin、仿pumpkin、cabbage_pult、squash、jalapeno、cherry_bomb

阶段目标原文　维持六行火力，先护住水路投手并升级双子向日葵。第2行先建炮，第二炮视余款和水路压力决定。预告有跳跳僵尸，预留150阳光救场。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|冰|卷|·|·|·|·|·|
|1|双|花|冰|卷|·|·|·|·|·|
|2|莲双|莲炮|莲→|莲卷甲|·|·|·|·|·|
|3|莲双|莲炮|莲→|莲卷甲|·|·|·|·|·|
|4|双|花|冰|卷|·|·|·|·|·|
|5|花|花|卷|冰甲|·|·|·|·|·|

在位实体　sunflower 5、lily_pad 8、cabbage_pult 6、winter_melon 4、pumpkin 3、twin_sunflower 5、cob_cannon 2。

购买支出（含重建）　pumpkin 250、twin_sunflower 1250、lily_pad 75、kernel_pult 400、cob_cannon 1050、squash 50、jalapeno 125、cherry_bomb 150。

主动移除　#364 pumpkin (3,3)、#423 melon_pult (2,1)、#491 melon_pult (3,1)。

被动离场　#597 lily_pad [[2, 4]]。

炮击　#461 (首发)、#516 (60.52)、#517 (1)、#547 (34)、#556 (9)、#603 (53)、#617 (16.1)、#636 (19.5)

## 6 · seed_selection · tick 109036

预告　conehead、ducky_tube、normal、pogo、zamboni

#647 选卡　melon_pult、winter_melon、lily_pad、spikeweed、pumpkin、仿pumpkin、jalapeno、cherry_bomb、squash、twin_sunflower

阶段目标原文　第5至6旗先防冰车碾压，补齐水路减速。维持双炮和六车，留675阳光应急。第2行第3列南瓜仅余2120血，重点监看。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|冰|卷|瓜|刺|·|·|·|
|1|双|花|冰|卷|冰|刺|·|·|·|
|2|莲双|莲炮|莲→|莲卷甲|莲冰甲|·|·|·|·|
|3|莲双|莲炮|莲→|莲卷甲|莲冰甲|·|·|·|·|
|4|双|花|冰|卷|·|刺|刺|·|·|
|5|双|花|卷|冰甲|瓜|窝|刺|·|·|

在位实体　sunflower 4、lily_pad 10、cabbage_pult 6、winter_melon 7、pumpkin 5、twin_sunflower 6、cob_cannon 2、spikeweed 5、melon_pult 2、squash 1。

购买支出（含重建）　spikeweed 1300、lily_pad 50、melon_pult 1800、winter_melon 1900、pumpkin 375、twin_sunflower 400、jalapeno 250、squash 100、cherry_bomb 150。

主动移除　无。

被动离场　#803 spikeweed [[0, 8]]、#842 spikeweed [[0, 5]]、#842 spikeweed [[4, 7]]、#842 spikeweed [[5, 5]]、#851 spikeweed [[0, 6]]、#869 pumpkin [[4, 6]]、#869 winter_melon [[4, 6]]、#876 spikeweed [[0, 5]]。

炮击　#708 (92.24)、#717 (9)、#760 (48.5)、#785 (31)、#811 (28)、#821 (10)、#855 (37.51)、#888 (34.51)、#890 (2)

## 8 · seed_selection · tick 136607

预告　catapult、conehead、ducky_tube、ladder、normal、pole_vaulter

#921 选卡　umbrella_leaf、pumpkin、仿pumpkin、spikeweed、lily_pad、melon_pult、winter_melon、cherry_bomb、jalapeno、squash

阶段目标原文　守住第8旗和六车。投篮车预告下用第1、4行第1列伞保护陆行花群及炮口，折算降至14。优先维护水路护甲，争取余额回到2000。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双|花|冰|卷|冰甲|刺|刺|·|·|
|1|双|伞|冰|卷甲|冰甲|刺|刺|·|·|
|2|莲双|莲炮|莲→|莲卷甲|莲冰甲|·|·|·|·|
|3|莲双|莲炮|莲→|莲卷甲|莲冰甲|·|·|·|·|
|4|双|伞|冰|卷|冰甲|刺|刺|·|·|
|5|双|花|卷|冰甲|冰甲|刺|刺|·|·|

在位实体　sunflower 2、lily_pad 10、cabbage_pult 6、winter_melon 10、pumpkin 10、twin_sunflower 6、cob_cannon 2、spikeweed 8、umbrella_leaf 2。

购买支出（含重建）　umbrella_leaf 200、pumpkin 750、squash 100、winter_melon 1800、melon_pult 300、cherry_bomb 300、spikeweed 300、jalapeno 125。

主动移除　#922 sunflower (1,1)、#924 pumpkin (2,4)、#927 sunflower (4,1)。

被动离场　无。

炮击　#938 (61.91)、#946 (8)、#978 (38)、#986 (8)、#1020 (43)、#1021 (1)、#1051 (34)、#1082 (35.5)、#1095 (14)、#1116 (25.5)、#1127 (11)

## 10 · seed_selection · tick 172225

预告　buckethead、conehead、dancer、digger、ducky_tube、newspaper、normal

#1156 选卡　fume_shroom、coffee_bean、gloom_shroom、pumpkin、仿pumpkin、cherry_bomb、jalapeno、squash、spikeweed、lily_pad

阶段目标原文　守住第10旗和六车。矿工预告下试验一处醒菇，记录各行首次啃食位置及近门救场支出。保留两株单花，优先维护第2行两处受损南瓜。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|甲|花|冰甲|卷甲|冰甲|刺|刺|·|·|
|1|·|伞|忧甲|卷甲|冰甲|刺|刺|·|·|
|2|莲双|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|3|莲双|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|4|双甲|伞|冰甲|卷甲|冰甲|刺|刺|刺|·|
|5|双甲|花甲|忧甲|冰甲|冰甲|刺|刺|刺|·|

在位实体　sunflower 2、lily_pad 12、cabbage_pult 5、winter_melon 9、pumpkin 22、cob_cannon 2、twin_sunflower 4、spikeweed 10、umbrella_leaf 2、gloom_shroom 4。

购买支出（含重建）　pumpkin 2375、fume_shroom 375、coffee_bean 375、gloom_shroom 1250、cherry_bomb 900、jalapeno 500、lily_pad 50、squash 200、spikeweed 200。

主动移除　#1157 pumpkin (2,3)、#1163 winter_melon (1,2)、#1262 pumpkin (2,4)、#1320 cabbage_pult (5,2)、#1354 pumpkin (1,0)、#1405 pumpkin (1,0)、#1447 pumpkin (5,0)。

被动离场　#1333 twin_sunflower [[0, 0]]、#1378 gloom_shroom [[0, 0]]、#1433 twin_sunflower [[1, 0]]。

炮击　#1172 (57.7)、#1184 (13.5)、#1204 (23.5)、#1218 (17)、#1239 (22)、#1277 (43.03)、#1278 (1)、#1313 (43.1)、#1330 (16.01)、#1349 (20)、#1384 (35.11)、#1386 (2)、#1419 (35.51)、#1420 (1)、#1463 (47.01)

## 12 · seed_selection · tick 205548

预告　conehead、dancer、digger、ducky_tube、jack_in_the_box、normal、pole_vaulter、zamboni

#1467 选卡　sunflower、twin_sunflower、pumpkin、仿pumpkin、spikeweed、cherry_bomb、jalapeno、squash、lily_pad、cabbage_pult

阶段目标原文　守住第12旗和六车，重点保护矿工接触的后排及水路双炮。先恢复两处空花位，再视收支升级单花。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|双甲|冰甲|卷甲|冰甲|刺|·|·|·|
|1|双甲|伞甲|忧甲|卷甲|冰甲|刺|刺|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|4|双甲|伞甲|冰甲|卷甲|冰甲|刺|刺|·|·|
|5|双甲|双甲|忧甲|冰甲|冰甲|刺|·|·|·|

在位实体　lily_pad 12、cabbage_pult 5、winter_melon 9、pumpkin 28、cob_cannon 2、twin_sunflower 8、spikeweed 6、umbrella_leaf 2、gloom_shroom 4。

购买支出（含重建）　sunflower 100、pumpkin 1375、twin_sunflower 1700、spikeweed 1100、cherry_bomb 600、jalapeno 375、squash 50。

主动移除　#1482 pumpkin (5,0)、#1616 pumpkin (4,0)、#1637 pumpkin (4,0)、#1703 pumpkin (4,0)、#1738 pumpkin (1,0)。

被动离场　#1602 spikeweed [[4, 8]]、#1613 spikeweed [[4, 7]]、#1623 spikeweed [[0, 7]]、#1633 spikeweed [[4, 8]]、#1636 spikeweed [[1, 7]]、#1656 spikeweed [[0, 7]]、#1657 spikeweed [[1, 7]]、#1675 spikeweed [[0, 7]]、#1675 spikeweed [[4, 7]]、#1675 spikeweed [[5, 7]]、#1684 spikeweed [[4, 7]]、#1688 spikeweed [[0, 6]]、#1688 spikeweed [[5, 6]]、#1716 spikeweed [[1, 7]]。

炮击　#1506 (62.91)、#1533 (35.6)、#1564 (36.1)、#1589 (28.5)、#1597 (8)、#1626 (28.51)、#1634 (8)、#1666 (31.01)、#1688 (22)、#1701 (13)、#1724 (22.51)、#1740 (15.01)

## 14 · seed_selection · tick 237972

预告　catapult、conehead、digger、ducky_tube、jack_in_the_box、normal、pogo、pole_vaulter、redeye_gargantuar、zamboni

#1776 选卡　pumpkin、仿pumpkin、cherry_bomb、jalapeno、spikeweed、spikerock、squash、sunflower、twin_sunflower、umbrella_leaf

阶段目标原文　守住第14旗和六车。矿工已在第1行后排，预告有红眼、冰车和投篮车。先护花与双伞，维持折算至少13，争取余额2000。双炮及冰西瓜本段缺重建卡，优先防止失守。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|双甲|冰甲|卷甲|冰甲|刺|岩|·|·|
|1|双甲|伞甲|忧甲|卷甲|冰甲|刺|岩|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|·|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺|岩|·|·|
|5|双甲|双甲|忧甲|冰甲|冰甲|刺甲|岩|·|·|

在位实体　lily_pad 12、cabbage_pult 5、winter_melon 9、pumpkin 28、cob_cannon 2、twin_sunflower 7、spikeweed 4、umbrella_leaf 2、gloom_shroom 4、spikerock 5。

购买支出（含重建）　pumpkin 1375、spikerock 1125、cherry_bomb 750、spikeweed 1100、jalapeno 625、squash 200、sunflower 100、twin_sunflower 500。

主动移除　#1779 pumpkin (1,0)、#1829 pumpkin (1,0)、#1890 pumpkin (5,0)、#1937 pumpkin (0,0)、#1968 pumpkin (4,0)、#2002 pumpkin (5,0)、#2038 pumpkin (5,0)、#2055 pumpkin (1,0)。

被动离场　#1913 spikeweed [[1, 8]]、#1920 spikeweed [[1, 8]]、#1945 spikeweed [[1, 7]]、#1959 pumpkin [[0, 0]]、#1962 twin_sunflower [[0, 0]]、#1967 spikeweed [[0, 8]]、#1986 spikeweed [[0, 7]]、#1995 pumpkin [[4, 0]]、#1996 twin_sunflower [[4, 0]]、#1998 sunflower [[4, 0]]、#2049 spikeweed [[0, 8]]、#2052 spikeweed [[4, 7]]。

炮击　#1778 (41.97)、#1837 (60.02)、#1849 (12)、#1869 (23.51)、#1880 (11.5)、#1911 (34.01)、#1912 (1)、#1946 (34.01)、#1948 (2)、#1982 (33.02)、#1984 (2)、#2021 (36.03)、#2035 (14.02)、#2058 (21.52)

## 16 · seed_selection · tick 268375

预告　buckethead、conehead、dancer、dolphin_rider、ducky_tube、football、ladder、normal、pogo、screen_door

#2082 选卡　pumpkin、仿pumpkin、cherry_bomb、squash、jalapeno、sunflower、twin_sunflower、spikeweed、lily_pad、tangle_kelp

阶段目标原文　守住第16旗和六车，保持折算至少13，争取余额2000。预告有海豚、撑杆跳跃类的跳跳僵尸、梯子和橄榄球僵尸。双炮与冰西瓜本段缺重建卡，优先保护水路前沿及陆路唯一减速株。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|双甲|冰甲|卷甲|冰甲|刺|岩|·|·|
|1|双甲|伞甲|忧甲|卷甲|冰甲|刺|岩|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲甲|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲甲|·|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺|岩|·|·|
|5|双甲|双甲|忧甲|冰甲|冰甲|刺甲|岩|·|·|

在位实体　lily_pad 14、cabbage_pult 5、winter_melon 9、pumpkin 30、cob_cannon 2、twin_sunflower 7、spikeweed 4、umbrella_leaf 2、gloom_shroom 4、spikerock 5。

购买支出（含重建）　cherry_bomb 750、pumpkin 375、jalapeno 625、squash 250、tangle_kelp 75、lily_pad 50。

主动移除　#2102 pumpkin (2,5)。

被动离场　无。

炮击　#2088 (46.6)、#2098 (10)、#2124 (29.01)、#2130 (6.5)、#2156 (29)、#2162 (6.5)、#2203 (51.5)、#2207 (4)、#2233 (31.5)、#2239 (6)、#2267 (30.51)、#2273 (6)、#2325 (54.52)、#2327 (2)

## 18 · seed_selection · tick 302623

预告　balloon、bungee、conehead、dancer、digger、ducky_tube、gargantuar、normal、pole_vaulter、redeye_gargantuar、snorkel

#2341 选卡　pumpkin、仿pumpkin、blover、ice_shroom、coffee_bean、cherry_bomb、jalapeno、spikeweed、lily_pad、umbrella_leaf

阶段目标原文　守住第18旗和六车。预告有气球、蹦极、矿工及两种巨人。维持现阵，优先保双伞、双炮及后排花群。双炮和冰西瓜本段缺重建卡，留675阳光应急。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|双甲|双甲|冰甲|卷甲|冰甲|刺|岩|·|·|
|1|甲|伞甲|忧甲|卷甲|冰甲|刺|岩|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲甲|莲|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺甲|岩|刺|·|
|5|双甲|双甲|忧甲|冰甲|冰甲|刺甲|岩|刺|·|

在位实体　lily_pad 15、cabbage_pult 5、winter_melon 9、pumpkin 31、cob_cannon 2、twin_sunflower 6、spikeweed 6、umbrella_leaf 3、gloom_shroom 4、spikerock 5。

购买支出（含重建）　ice_shroom 375、spikeweed 1700、cherry_bomb 900、coffee_bean 375、pumpkin 1125、jalapeno 625、blover 1100、lily_pad 75、umbrella_leaf 200。

主动移除　#2543 pumpkin (1,0)、#2589 pumpkin (0,0)。

被动离场　#2444 pumpkin [[0, 7]]、#2466 spikeweed [[5, 7]]、#2474 pumpkin [[5, 7]]、#2518 spikeweed [[5, 8]]、#2529 pumpkin [[5, 8]]、#2529 spikeweed [[5, 8]]、#2531 spikeweed [[4, 8]]、#2538 umbrella_leaf [[5, 8]]、#2541 pumpkin [[4, 7]]、#2545 spikeweed [[0, 8]]、#2552 twin_sunflower [[1, 0]]、#2554 spikeweed [[5, 8]]、#2555 spikeweed [[4, 7]]、#2559 spikeweed [[5, 7]]、#2562 spikeweed [[0, 8]]、#2566 spikeweed [[0, 7]]、#2568 spikeweed [[1, 8]]、#2582 lily_pad [[2, 7]]、#2585 spikeweed [[0, 7]]、#2611 lily_pad [[2, 7]]、#2618 spikeweed [[5, 7]]、#2623 spikeweed [[1, 7]]、#2630 spikeweed [[5, 7]]。

炮击　#2359 (51.49)、#2360 (1)、#2401 (46)、#2404 (3)、#2433 (33.01)、#2461 (32)、#2495 (36)、#2505 (10)、#2530 (25.51)、#2540 (10)、#2566 (25.01)、#2576 (10)、#2601 (26.11)、#2610 (9)、#2635 (26)

## 20 · seed_selection · tick 331156

预告　balloon、catapult、conehead、dancer、digger、ducky_tube、ladder、newspaper、normal、pogo、screen_door、zamboni

#2648 选卡　pumpkin、仿pumpkin、blover、sunflower、twin_sunflower、spikeweed、umbrella_leaf、cherry_bomb、jalapeno、lily_pad

阶段目标原文　守住第20旗和六车，优先保护六株双花与双炮。矿工和投篮车均在预告中，先加固后排再扩产。留675阳光应急，保留陆路空格供三叶草。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|·|双甲|冰甲|卷甲|冰甲|刺甲|岩|·|·|
|1|刺|伞甲|忧甲|卷甲|冰甲|刺甲|岩|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|莲双甲|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺甲|岩|·|·|
|5|刺|双甲|忧甲|冰甲|冰甲|刺甲|岩|·|·|

在位实体　lily_pad 15、cabbage_pult 5、winter_melon 9、pumpkin 31、cob_cannon 2、twin_sunflower 5、spikeweed 6、umbrella_leaf 4、gloom_shroom 4、spikerock 5。

购买支出（含重建）　pumpkin 1125、sunflower 100、twin_sunflower 850、spikeweed 1300、cherry_bomb 750、jalapeno 500、umbrella_leaf 100、lily_pad 25、blover 900。

主动移除　#2649 pumpkin (5,0)、#2741 pumpkin (1,0)、#2801 pumpkin (1,0)、#2811 pumpkin (0,0)、#2843 pumpkin (0,0)。

被动离场　#2761 spikeweed [[0, 8]]、#2761 spikeweed [[4, 8]]、#2761 spikeweed [[5, 8]]、#2762 spikeweed [[1, 8]]、#2766 spikeweed [[5, 7]]、#2772 spikeweed [[0, 7]]、#2780 spikeweed [[1, 7]]、#2785 spikeweed [[4, 7]]、#2786 pumpkin [[5, 0]]、#2786 twin_sunflower [[5, 0]]、#2804 twin_sunflower [[1, 0]]、#2816 lily_pad [[2, 8]]、#2828 spikeweed [[4, 8]]、#2858 spikeweed [[5, 7]]、#2864 pumpkin [[0, 0]]、#2865 twin_sunflower [[0, 0]]、#2886 spikeweed [[4, 7]]。

炮击　#2661 (39.86)、#2668 (8)、#2696 (32.5)、#2704 (8)、#2736 (35.01)、#2762 (28.01)、#2770 (8.6)、#2796 (26.51)、#2808 (11.01)、#2833 (24.51)、#2847 (13.01)、#2881 (37.5)、#2882 (1)

## 22 · seed_selection · tick 370023

预告　balloon、buckethead、conehead、dancer、digger、ducky_tube、football、ladder、normal、screen_door、snorkel、zamboni

#2907 选卡　pumpkin、仿pumpkin、blover、spikeweed、jalapeno、cherry_bomb、lily_pad、sunflower、twin_sunflower、umbrella_leaf

阶段目标原文　守住第22旗、六车和五株双花，优先止住净亏。第4行第6列地刺王仅剩100血，第0行第0列空缺，先补拦截并保留675阳光应急。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|刺甲|双甲|冰甲|卷甲|冰甲|刺甲|岩|刺|·|
|1|刺|伞甲|忧甲|卷甲|冰甲|刺甲|岩|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|莲双甲|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|莲双甲|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺甲|岩|·|·|
|5|刺|双甲|忧甲|冰甲|冰甲|刺甲|岩|·|·|

在位实体　lily_pad 16、cabbage_pult 5、winter_melon 9、pumpkin 33、cob_cannon 2、twin_sunflower 6、spikeweed 8、umbrella_leaf 4、gloom_shroom 4、spikerock 5。

购买支出（含重建）　spikeweed 1300、lily_pad 100、sunflower 50、pumpkin 1500、twin_sunflower 400、cherry_bomb 750、jalapeno 625、blover 1200。

主动移除　#2997 pumpkin (3,7)、#3058 pumpkin (2,7)、#3251 pumpkin (2,7)。

被动离场　#3082 spikeweed [[5, 7]]、#3105 pumpkin [[4, 6]]、#3109 spikeweed [[0, 7]]、#3117 spikeweed [[1, 7]]、#3120 pumpkin [[5, 6]]、#3129 pumpkin [[3, 8]]、#3132 lily_pad [[3, 8]]、#3139 pumpkin [[3, 7]]、#3148 spikeweed [[4, 8]]、#3159 pumpkin [[3, 7]]、#3163 pumpkin [[2, 8]]、#3165 lily_pad [[2, 8]]、#3165 spikeweed [[4, 7]]、#3193 lily_pad [[2, 8]]、#3210 pumpkin [[2, 7]]。

炮击　#2912 (45.15)、#2913 (1)、#2944 (34.5)、#2946 (2)、#2978 (33.5)、#2980 (2)、#3013 (33.51)、#3016 (3)、#3070 (58.02)、#3071 (1)、#3105 (34.01)、#3106 (1)、#3140 (34)、#3141 (1)、#3175 (34)、#3176 (1)、#3223 (47)、#3224 (1)

## 24 · seed_selection · tick 412428

预告　buckethead、catapult、conehead、dancer、dolphin_rider、ducky_tube、gargantuar、ladder、normal、redeye_gargantuar、snorkel

#3270 选卡　pumpkin、仿pumpkin、spikeweed、cherry_bomb、jalapeno、ice_shroom、coffee_bean、lily_pad、umbrella_leaf、sunflower

阶段目标原文　守住第24旗、六车和双炮，保护水路第7列花群。开局525阳光，先恢复675应急储备，争取期末1500。红眼巨人和投篮车在预告中，暂缓昂贵升级。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|刺甲|双甲|冰甲|卷甲|冰甲|刺甲|·|·|·|
|1|刺|伞甲|忧甲|卷甲|冰甲|·|·|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|·|莲双甲|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|莲双甲|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|·|·|·|·|
|5|刺|双甲|忧甲|冰甲|冰甲|刺甲|·|·|·|

在位实体　lily_pad 15、cabbage_pult 5、winter_melon 9、pumpkin 30、cob_cannon 2、twin_sunflower 6、spikeweed 5、umbrella_leaf 3、gloom_shroom 4、spikerock 1。

购买支出（含重建）　cherry_bomb 1200、spikeweed 1700、jalapeno 875、ice_shroom 375、pumpkin 1625、lily_pad 25、coffee_bean 150。

主动移除　#3388 pumpkin (2,7)、#3414 pumpkin (3,7)、#3612 pumpkin (2,7)。

被动离场　#3364 lily_pad [[3, 8]]、#3367 pumpkin [[3, 7]]、#3382 spikeweed [[5, 8]]、#3385 pumpkin [[4, 7]]、#3386 spikeweed [[4, 7]]、#3392 spikeweed [[4, 7]]、#3393 spikeweed [[1, 7]]、#3432 spikeweed [[0, 7]]、#3436 spikeweed [[1, 7]]、#3453 pumpkin [[5, 7]]、#3460 spikeweed [[5, 8]]、#3464 pumpkin [[3, 6]]、#3466 pumpkin [[3, 7]]、#3469 pumpkin [[2, 7]]、#3478 spikeweed [[5, 7]]、#3491 spikeweed [[0, 7]]、#3505 spikeweed [[0, 7]]、#3523 pumpkin [[3, 7]]、#3540 spikeweed [[0, 8]]、#3554 spikeweed [[0, 7]]、#3557 pumpkin [[2, 6]]、#3558 lily_pad [[2, 6]]、#3558 umbrella_leaf [[2, 6]]、#3559 spikerock [[4, 6]]、#3563 spikeweed [[0, 7]]、#3571 spikerock [[0, 6]]、#3581 pumpkin [[3, 7]]、#3587 spikerock [[1, 6]]、#3625 spikeweed [[4, 7]]、#3629 spikeweed [[1, 6]]、#3634 pumpkin [[5, 6]]、#3635 spikeweed [[1, 6]]、#3640 pumpkin [[4, 5]]、#3640 spikeweed [[4, 5]]、#3641 spikerock [[5, 6]]、#3643 pumpkin [[1, 5]]、#3643 spikeweed [[1, 5]]、#3652 spikeweed [[4, 5]]。

炮击　#3275 (69.13)、#3276 (1)、#3305 (35.5)、#3306 (1)、#3340 (37.51)、#3342 (2)、#3373 (33.5)、#3375 (2)、#3409 (33.51)、#3412 (3)、#3441 (32.51)、#3444 (3)、#3473 (32.5)、#3476 (3)、#3508 (32.51)、#3511 (3)、#3543 (32.01)、#3546 (3)、#3577 (32)、#3581 (4.5)、#3608 (30.51)、#3614 (5.01)、#3643 (30)

## 26 · seed_selection · tick 449804

预告　buckethead、bungee、catapult、conehead、dancer、digger、dolphin_rider、ducky_tube、newspaper、normal、pogo

#3654 选卡　pumpkin、仿pumpkin、lily_pad、umbrella_leaf、spikeweed、sunflower、cherry_bomb、jalapeno、ice_shroom、coffee_bean

阶段目标原文　守住第26旗和六车，恢复水路双伞覆盖。第3行第6列伞仅40血，预告有蹦极、投篮车和矿工。暂缓刺王升级，力留300阳光供樱桃与冰菇唤醒。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|刺甲|双甲|冰甲|卷甲|冰甲|刺甲|刺|花|·|
|1|刺甲|伞甲|忧甲|卷甲|冰甲|刺甲|刺甲|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|刺|刺|·|·|
|5|刺|双甲|忧甲|冰甲|冰甲|刺甲|刺|·|·|

在位实体　spikeweed 11、pumpkin 32、sunflower 1、lily_pad 14、cabbage_pult 5、winter_melon 9、cob_cannon 2、twin_sunflower 4、umbrella_leaf 4、gloom_shroom 4、spikerock 1。

购买支出（含重建）　lily_pad 25、umbrella_leaf 300、pumpkin 1625、spikeweed 700、cherry_bomb 1050、jalapeno 750、ice_shroom 375、coffee_bean 375、sunflower 50。

主动移除　#3817 pumpkin (3,7)、#3848 pumpkin (3,6)。

被动离场　#3836 pumpkin [[1, 7]]、#3836 umbrella_leaf [[1, 7]]、#3858 umbrella_leaf [[5, 7]]、#3862 pumpkin [[3, 7]]、#3882 pumpkin [[3, 7]]、#3886 pumpkin [[2, 7]]、#3890 pumpkin [[0, 6]]、#3892 twin_sunflower [[2, 7]]、#3894 pumpkin [[3, 7]]、#3894 twin_sunflower [[3, 7]]、#3895 lily_pad [[2, 7]]、#3895 lily_pad [[3, 7]]、#3909 pumpkin [[2, 6]]。

炮击　#3661 (31.98)、#3673 (13.84)、#3692 (21.5)、#3704 (14)、#3723 (21.51)、#3737 (14)、#3758 (21)、#3787 (35.5)、#3788 (1)、#3823 (34.01)、#3824 (1)、#3859 (34.02)、#3860 (1)、#3894 (34.01)、#3895 (1)、#3929 (34)、#3932 (3)、#3967 (36.01)、#3968 (1)

## 28 · seed_selection · tick 488234

预告　balloon、dancer、ducky_tube、football、gargantuar、jack_in_the_box、newspaper、normal、pogo、screen_door

#3995 选卡　blover、sunflower、pumpkin、仿pumpkin、lily_pad、spikeweed、cherry_bomb、jalapeno、ice_shroom、coffee_bean

阶段目标原文　守住第28旗、六车和双炮。预告有气球和巨人，开局仅150阳光。保留后排四株双花，逐步补向日葵，水路残血双伞失守后按压力补挡。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|刺甲|双甲|冰甲|卷甲|冰甲|·|·|·|·|
|1|刺甲|伞甲|忧甲|卷甲|花|·|·|·|·|
|2|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|3|莲双甲|莲炮|莲→|莲卷甲|莲冰甲|莲忧甲|莲伞甲|·|·|
|4|岩|伞甲|冰甲|卷甲|冰甲|花|·|·|·|
|5|刺|双甲|忧甲|冰甲|冰甲|·|·|·|·|

在位实体　pumpkin 27、sunflower 2、lily_pad 14、cabbage_pult 5、winter_melon 8、cob_cannon 2、twin_sunflower 4、umbrella_leaf 4、gloom_shroom 4、spikerock 1、spikeweed 3。

购买支出（含重建）　sunflower 650、jalapeno 750、pumpkin 375、cherry_bomb 900、spikeweed 300、blover 1200、ice_shroom 150、coffee_bean 75。

主动移除　无。

被动离场　#4027 sunflower [[5, 7]]、#4037 sunflower [[0, 7]]、#4038 sunflower [[4, 7]]、#4039 sunflower [[5, 7]]、#4063 pumpkin [[1, 7]]、#4066 sunflower [[1, 7]]、#4070 sunflower [[5, 7]]、#4078 pumpkin [[5, 5]]、#4079 pumpkin [[4, 7]]、#4083 pumpkin [[3, 6]]、#4083 sunflower [[4, 7]]、#4099 pumpkin [[1, 6]]、#4102 pumpkin [[0, 5]]、#4151 sunflower [[1, 7]]、#4154 sunflower [[4, 7]]、#4160 spikeweed [[4, 5]]、#4160 spikeweed [[4, 6]]、#4160 spikeweed [[5, 5]]、#4160 spikeweed [[5, 6]]、#4163 spikeweed [[0, 7]]、#4169 spikeweed [[1, 6]]、#4175 spikeweed [[4, 5]]、#4241 spikeweed [[0, 6]]、#4253 pumpkin [[1, 5]]、#4253 spikeweed [[1, 5]]、#4261 spikeweed [[0, 5]]、#4268 sunflower [[5, 5]]、#4303 spikeweed [[1, 5]]、#4313 pumpkin [[1, 4]]、#4313 winter_melon [[1, 4]]、#4349 sunflower [[1, 6]]、#4353 sunflower [[1, 7]]。

炮击　#4002 (49.86)、#4003 (1)、#4037 (34)、#4038 (1)、#4071 (34)、#4073 (2)、#4106 (33)、#4108 (2)、#4138 (33)、#4140 (2)、#4172 (33)、#4174 (2)、#4207 (33)、#4209 (2)、#4242 (33)、#4244 (2)、#4277 (33)、#4279 (2)、#4320 (42)、#4321 (1)

## 29 后战败 · lost · tick 526258

预告　buckethead、bungee、conehead、dancer、dolphin_rider、ducky_tube、jack_in_the_box、ladder、normal、pole_vaulter、zamboni

#4359 选卡　sunflower、pumpkin、仿pumpkin、spikeweed、jalapeno、cherry_bomb、ice_shroom、coffee_bean、umbrella_leaf、lily_pad

阶段目标原文　守住第30旗和六车，利用预告中无气球与巨人的窗口恢复产能。开局150阳光，优先保护残甲下的核心和水路双伞，暂缓昂贵升级。

|行/列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|刺甲|·|·|·|·|·|·|·|·|
|1|刺甲|·|·|·|·|·|·|·|·|
|2|莲双甲|·|·|·|·|·|·|·|·|
|3|莲|·|·|·|·|·|·|·|·|
|4|岩|伞甲|冰甲|·|·|·|·|·|·|
|5|刺|·|·|·|·|·|·|·|·|

在位实体　pumpkin 5、lily_pad 2、winter_melon 1、twin_sunflower 1、umbrella_leaf 1、spikerock 1、spikeweed 3。

购买支出（含重建）　sunflower 150、cherry_bomb 750、pumpkin 625、jalapeno 750、ice_shroom 75、coffee_bean 75、spikeweed 1700、lily_pad 75、umbrella_leaf 100。

主动移除　#4378 pumpkin (1,2)、#4381 pumpkin (5,4)、#4547 pumpkin (2,5)。

被动离场　#4399 sunflower [[1, 5]]、#4437 sunflower [[1, 4]]、#4437 pumpkin [[1, 5]]、#4438 pumpkin [[0, 4]]、#4438 winter_melon [[0, 4]]、#4438 sunflower [[1, 5]]、#4452 spikeweed [[4, 6]]、#4468 cabbage_pult [[0, 3]]、#4468 pumpkin [[0, 3]]、#4473 pumpkin [[1, 3]]、#4473 sunflower [[4, 5]]、#4496 spikeweed [[0, 4]]、#4496 cabbage_pult [[1, 3]]、#4504 pumpkin [[0, 2]]、#4512 pumpkin [[2, 6]]、#4532 pumpkin [[2, 6]]、#4534 umbrella_leaf [[2, 6]]、#4539 lily_pad [[2, 6]]、#4558 cabbage_pult [[3, 3]]、#4566 spikeweed [[1, 7]]、#4580 umbrella_leaf [[2, 6]]、#4582 lily_pad [[2, 6]]、#4603 pumpkin [[3, 5]]、#4608 pumpkin [[3, 6]]、#4609 pumpkin [[2, 4]]、#4609 gloom_shroom [[2, 5]]、#4609 lily_pad [[2, 5]]、#4609 spikeweed [[4, 5]]、#4613 umbrella_leaf [[3, 6]]、#4616 gloom_shroom [[3, 5]]、#4617 lily_pad [[3, 6]]、#4618 lily_pad [[3, 5]]、#4624 spikeweed [[5, 5]]、#4645 spikeweed [[4, 5]]、#4645 spikeweed [[5, 5]]、#4650 pumpkin [[5, 4]]、#4650 winter_melon [[5, 4]]、#4663 winter_melon [[2, 4]]、#4671 pumpkin [[3, 4]]、#4673 pumpkin [[4, 4]]、#4673 winter_melon [[4, 4]]、#4675 pumpkin [[3, 3]]、#4675 spikeweed [[5, 4]]、#4676 lily_pad [[3, 3]]、#4680 winter_melon [[3, 4]]、#4682 lily_pad [[2, 4]]、#4682 cob_cannon [[3, 1], [3, 2]]、#4683 lily_pad [[3, 2]]、#4683 lily_pad [[3, 4]]、#4692 cob_cannon [[2, 1], [2, 2]]、#4693 cabbage_pult [[4, 3]]、#4693 pumpkin [[4, 3]]、#4693 pumpkin [[5, 3]]、#4693 winter_melon [[5, 3]]、#4693 spikeweed [[5, 4]]、#4695 lily_pad [[2, 2]]、#4700 spikeweed [[1, 4]]、#4700 lily_pad [[3, 1]]、#4704 pumpkin [[3, 0]]、#4705 twin_sunflower [[3, 0]]、#4706 lily_pad [[3, 0]]、#4707 pumpkin [[5, 2]]、#4709 spikeweed [[5, 3]]、#4710 lily_pad [[3, 1]]、#4711 gloom_shroom [[5, 2]]、#4716 pumpkin [[5, 1]]、#4718 pumpkin [[2, 3]]、#4718 twin_sunflower [[5, 1]]、#4721 cabbage_pult [[2, 3]]、#4721 lily_pad [[2, 3]]、#4724 pumpkin [[0, 2]]、#4724 winter_melon [[0, 2]]、#4724 gloom_shroom [[1, 2]]、#4724 pumpkin [[1, 2]]、#4724 sunflower [[2, 1]]、#4725 lily_pad [[2, 1]]、#4726 pumpkin [[0, 1]]、#4726 twin_sunflower [[0, 1]]、#4726 pumpkin [[1, 1]]、#4726 umbrella_leaf [[1, 1]]。

炮击　#4366 (61.9)、#4368 (2)、#4401 (33.52)、#4403 (2)、#4436 (33.5)、#4438 (2)、#4471 (33.1)、#4473 (2)、#4506 (33)、#4508 (2)、#4541 (33)、#4554 (15.01)、#4574 (20.5)、#4590 (16)、#4609 (19)、#4625 (16)、#4644 (19.51)、#4660 (16)、#4680 (20)
