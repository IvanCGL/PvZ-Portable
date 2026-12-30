# Task 047B · 战略与确认行动时间线

[初始自主战略全文](TASK_047B_MODEL_STRATEGY.md)选择冰西瓜分区防守，先建立六行持续火力，再试水炮。初始发展计划列出高坚果、南瓜，首选实际带了模仿向日葵、缠绕海草取代这两个卡位。高坚果和南瓜在第二轮选入。

以下各段同时生效 pool-economy-01 v1 与 pool-defense-01 v1。战略版本与目标版本独立。决定前进度按等效单位、余额、投手行数、工作冰西瓜排列。null 表示该字段未测出，模型仍可看公开棋盘。每段取本次复查动作至下次复查前，含首尾。声明和计划保留原字段内容。行动与声明按时间对应，不推断未声明的动机。

## 实际推进节点

#152、198 的冰西瓜分别落在 (4,4)、(1,4)。#249 声明补外侧火力，同步在 (0,4) 建西瓜投手，#258 确认离场。#297 该位置建成冰西瓜。#385 更换卡组时保留两个 v1，先提出第 5 行与水路保护。#421 和 #456 分别完成第 5、2 行冰西瓜。#485 建首门水炮。#532 在公开余额满足 watch 时建第二门。#639 再次复查至交接无新目标。按全局步可回查每次付款与布局变化。

## v1 · #1–99 · selection · tick 426 · 已完成 0 旗

可见进度 [0,50,null,null]。目标操作 两项 KEEP，更新预测。

### 战略声明原字段

- primary_goal　建立可持续产阳和六行投手防线，保住可用防线
- goal_status　ACTIVE
- supporting_evidence　当前无植物，50阳光只够一株向日葵，预告有路障和铁桶
- tradeoff　推迟水炮和冰西瓜升级，优先支付受压行火力及救场费用
- progress_indicator　工作产阳折算达到8，六行各有工作投手
- reconsider_when　铁桶逼近后排、任一行失去投手或救场卡均在冷却
- secondary_goals　[{"goal":"第1、4行各建一株冰西瓜","status":"OPPORTUNISTIC"},{"goal":"第2行第1、2列试建玉米炮","status":"DEFERRED"}]
- plan_update　KEEP
- action_relation　双向日葵卡加速起步，低价投手和一次性拦截支撑六行建设
- development_state　第0阶段尚未开战，先建立产阳与基础火力，稳定后转入减速建设
- scope　PERSIST

### 确认记录

余额 50 → 0，实收 1150，实付 1200，净额 -50。select_seeds × 1，plant × 21，wait × 31，collect_sun × 46。

在位数量净增 sunflower × 10，cabbage_pult × 4，lily_pad × 1，potato_mine × 1。净减 无。

建设与开炮　#2 sunflower[0, 0]，#6 sunflower[1, 0]，#11 potato_mine[5, 7]，#14 sunflower[4, 0]，#23 sunflower[5, 0]，#24 sunflower[4, 2]，#33 cabbage_pult[5, 3]，#35 potato_mine[0, 4]，#44 squash[5, 2]，#45 sunflower[1, 1]，#53 sunflower[0, 1]，#56 cabbage_pult[1, 3]，#60 sunflower[5, 1]，#65 sunflower[4, 1]，#69 sunflower[0, 2]，#77 cabbage_pult[4, 3]，#83 lily_pad[2, 3]，#86 cabbage_pult[2, 3]，#88 squash[4, 5]，#92 potato_mine[0, 5]，#99 cabbage_pult[5, 3]。

### #1 确认阶段计划

- target_lineup　陆路后排集中向日葵，六行各有投手。第1、4行优先升级冰西瓜，外侧补直射火力。水路第2、3行各留第1、2列无甲双格，先试第2行玉米炮，观察装填空档再扩建。
- stage_goal　空场起步仅有50阳光。用双向日葵卡加速产阳，陆路布雷争取建设时间，水路靠缠绕海草和卷心菜投手守住两行。六行稳定后再投入冰西瓜。
- build_order　先种向日葵，逐枚收阳，交替补原卡和模仿卡。首批陆敌到来前按行预留25阳光和1500步布雷时间，来不及则用窝瓜。优先给受压行补卷心菜投手，水路先铺睡莲并留出炮位。铁桶逼近时用窝瓜或樱桃炸弹。六行有火力且能留150阳光救场时，先在第1、4行各建西瓜投手，再逐株升级。
- rethink_if　铁桶越过前排投手、任一行失去持续火力或末波水路升起敌人时，暂停升级并复查救场卡冷却和空格。若外侧行反复受压，先补该行投手。

## v2 · #100–194 · periodic · tick 13100 · 已完成 0 旗

可见进度 [10,0,null,null]。目标操作 空数组。

### 战略声明原字段

- primary_goal　补齐六行持续火力，维持产阳和可用防线
- goal_status　ACTIVE
- supporting_evidence　第0行地雷还需700步武装，第3行空置，四行已有投手
- tradeoff　暂缓冰西瓜和水炮，优先留阳光补投手及应急
- progress_indicator　10株向日葵工作中，四行有投手，六辆割草机可用
- reconsider_when　第0行地雷未及武装或被消耗，第3行来敌，或铁桶逼近后排
- secondary_goals　[{"goal":"第1、4行各建一株冰西瓜","status":"OPPORTUNISTIC"},{"goal":"第2行第1、2列试建玉米炮","status":"DEFERRED"}]
- plan_update　KEEP
- action_relation　收取25阳光，继续积攒补防费用
- development_state　第5波已生成，产阳达标，基础火力仍缺两行。补齐后转入减速建设
- scope　PERSIST

### 确认记录

余额 0 → 450，实收 1650，实付 1200，净额 450。collect_sun × 66，plant × 10，wait × 19。

在位数量净增 sunflower × 2，cabbage_pult × 2，lily_pad × 1，winter_melon × 1，melon_pult × 1。净减 potato_mine × 1。

建设与开炮　#106 lily_pad[3, 3]，#109 cabbage_pult[3, 3]，#116 cabbage_pult[0, 3]，#118 sunflower[1, 2]，#131 sunflower[5, 2]，#136 squash[1, 4]，#143 melon_pult[4, 4]，#152 winter_melon[4, 4]，#159 tangle_kelp[3, 7]，#173 melon_pult[1, 4]。

## v3 · #195–248 · watch · tick 23500 · 已完成 0 旗

可见进度 [12,450,null,null]。触发条件 seen:buckethead，tick 23500。目标操作 两项 KEEP，更新预测。

### 战略声明原字段

- primary_goal　完成第1行冰西瓜升级，维持六行持续火力
- goal_status　ACTIVE
- supporting_evidence　六行已有投手，第4行冰西瓜工作中，第1行西瓜可升级
- tradeoff　先花25阳光缓解水路压力，暂缓外侧增援和玉米炮
- progress_indicator　12株向日葵工作中，六辆割草机可用，冰西瓜已完成1株
- reconsider_when　铁桶越过第2行投手、任一行失去火力或末波水路升敌
- secondary_goals　[{"goal":"外侧行反复受压时补投手","status":"OPPORTUNISTIC"},{"goal":"第2行第1、2列试建玉米炮","status":"DEFERRED"}]
- plan_update　KEEP
- action_relation　第2行第7列放缠绕海草，升级卡冷却期间保留救场资金
- development_state　第10波已生成，基础火力和产阳已达标，转入双冰西瓜建设
- scope　PERSIST

### 确认记录

余额 450 → 450，实收 925，实付 925，净额 0。plant × 6，collect_sun × 37，wait × 11。

在位数量净增 lily_pad × 1，winter_melon × 2。净减 melon_pult × 1。

建设与开炮　#195 tangle_kelp[2, 7]，#198 winter_melon[1, 4]，#210 lily_pad[3, 4]，#212 melon_pult[3, 4]，#222 tangle_kelp[3, 6]，#239 winter_melon[3, 4]。

### #223 确认阶段计划

- target_lineup　陆路后排集中向日葵，六行各有投手。保留第1、4行冰西瓜，外侧补直射火力。水路第2、3行各留第1、2列无甲双格，先试第2行玉米炮，观察装填空档再扩建。
- stage_goal　维持六行火力和12株向日葵产阳，升级第3行西瓜投手，预留末波救场阳光。
- build_order　逐枚收阳，等冰西瓜就绪且阳光达到450时升级第3行第4列。铁桶逼近时优先用窝瓜或樱桃炸弹，水路可用缠绕海草。外侧行反复受压时先补该行投手。
- rethink_if　铁桶越过前排投手、任一行失去持续火力或末波水路升敌时，暂停升级并复查救场卡冷却和空格。

### #241 确认阶段计划

- target_lineup　陆路后排集中向日葵，六行各有投手。保留第1、3、4行冰西瓜，外侧补直射火力。水路第2、3行各留第1、2列无甲双格，先试第2行玉米炮，观察装填空档再扩建。
- stage_goal　维持六行火力和12株向日葵产阳，补强第0、5行，预留末波救场阳光。
- build_order　逐枚收阳。阳光达到450时先在第0行第4列补西瓜投手，再补第5行第4列。冰西瓜就绪且阳光达到500时优先升级第0行。铁桶逼近时用窝瓜或樱桃炸弹，水路可用缠绕海草。
- rethink_if　铁桶越过前排投手、任一行失去持续火力或末波水路升敌时，暂停升级并复查救场卡冷却和空格。

## v4 · #249–384 · watch · tick 29911 · 已完成 1 旗

可见进度 [12,450,null,null]。触发条件 sun>=450，tick 29911。目标操作 空数组。

### 战略声明原字段

- primary_goal　补强第0、5行，维持六行持续火力
- goal_status　ACTIVE
- supporting_evidence　第1行升级已完成，现有3株冰西瓜。第0行仅有卷心菜投手，路障僵尸已到第5.74列
- tradeoff　第0行西瓜投手耗费300阳光，余150留作救场，暂缓玉米炮
- progress_indicator　六行均有投手，12株向日葵工作中，六辆割草机可用
- reconsider_when　铁桶越过前排投手、任一行失去火力或末波水路升敌
- secondary_goals　[{"goal":"冰西瓜就绪且阳光达到500时升级第0行","status":"OPPORTUNISTIC"},{"goal":"第2行第1、2列试建玉米炮","status":"DEFERRED"}]
- plan_update　KEEP
- action_relation　按阶段计划在第0行第4列种西瓜投手
- development_state　第14波已生成，双冰西瓜目标已超额完成，转入外侧行补强
- scope　PERSIST

### 确认记录

余额 450 → 375，实收 2025，实付 2100，净额 -75。plant × 15，collect_sun × 81，wait × 40。

在位数量净增 cabbage_pult × 1，lily_pad × 2，winter_melon × 1，melon_pult × 2。净减 无。

建设与开炮　#249 melon_pult[0, 4]，#257 squash[0, 5]，#271 melon_pult[0, 4]，#284 tangle_kelp[2, 4]，#289 squash[0, 5]，#297 winter_melon[0, 4]，#316 melon_pult[5, 4]，#318 squash[5, 5]，#326 lily_pad[2, 4]，#328 melon_pult[2, 4]，#339 tangle_kelp[2, 5]，#353 lily_pad[3, 5]，#354 squash[3, 5]，#356 cherry_bomb[3, 5]，#357 cabbage_pult[0, 5]。

### #299 确认阶段计划

- target_lineup　陆路后排集中向日葵，六行各有投手。保留第0、1、3、4行冰西瓜，外侧补直射火力。水路第2、3行各留第1、2列无甲双格，先试第2行玉米炮，观察装填空档再扩建。
- stage_goal　维持六行火力和12株向日葵产阳，补强第5行，预留末波救场阳光。
- build_order　逐枚收阳。阳光达到450时在第5行第4列补西瓜投手。冰西瓜就绪且阳光达到500时优先升级第5行。铁桶逼近时用窝瓜或樱桃炸弹，水路可用缠绕海草。
- rethink_if　铁桶越过前排投手、任一行失去持续火力或末波水路升敌时，暂停升级并复查救场卡冷却和空格。

### #328 确认阶段计划

- target_lineup　陆路后排集中向日葵，六行各有投手。保留第0、1、3、4行冰西瓜，外侧补直射火力。水路第2、3行各留第1、2列无甲双格，先试第2行玉米炮，观察装填空档再扩建。
- stage_goal　维持六行火力和12株向日葵产阳，补强第2行，积攒末波救场阳光。
- build_order　第2行第4列补西瓜投手，逐枚收阳。水路铁桶逼近时用缠绕海草，末波聚敌时用樱桃炸弹。冰西瓜就绪且阳光达到500时优先升级第5行。
- rethink_if　铁桶越过前排投手、任一行失去持续火力或末波水路升敌时，暂停升级并复查救场卡冷却和空格。

## v5 · #385–479 · selection · tick 44611 · 已完成 2 旗

可见进度 [12,375,null,null]。目标操作 两项 KEEP，更新预测。

### 战略声明原字段

- primary_goal　稳住六行持续火力，优先保护第5行和两条水路
- goal_status　ACTIVE
- supporting_evidence　第0行已有冰西瓜和两株卷心菜，第5行西瓜剩108血，预告有海豚
- tradeoff　先花400阳光补护甲和水路屏障，推迟750阳光的首炮
- progress_indicator　六行均有投手，4株冰西瓜工作中，水路第3行第5列已有睡莲
- reconsider_when　海豚越过屏障、第5行西瓜离场或任一行失去持续火力
- secondary_goals　[{"goal":"保留150阳光后升级第5行冰西瓜","status":"OPPORTUNISTIC"},{"goal":"防线稳定且余额达到900时试建第2行玉米炮","status":"OPPORTUNISTIC"}]
- plan_update　ADJUST
- action_relation　选南瓜和高坚果补防，保留双格建炮所需卡片及水路救场卡
- development_state　外侧补强已推进至第5行护瓜，水路屏障建成后可转入首炮试用
- scope　PERSIST

### 确认记录

余额 375 → 900，实收 1775，实付 1250，净额 525。select_seeds × 1，plant × 6，collect_sun × 71，wait × 17。

在位数量净增 lily_pad × 1，winter_melon × 2，pumpkin × 1，tall_nut × 2。净减 melon_pult × 2。

建设与开炮　#386 pumpkin[5, 4]，#387 tall_nut[3, 5]，#390 lily_pad[2, 5]，#413 tall_nut[2, 5]，#421 winter_melon[5, 4]，#456 winter_melon[2, 4]。

### #385 确认阶段计划

- target_lineup　陆路后排保留12株向日葵，六行第3列保留卷心菜投手，第4列逐步补齐冰西瓜。水路第2、3行第1、2列留无甲双格，先试第2行玉米炮。水路前方用高坚果拦海豚。
- stage_goal　维持六行投手，先保护第5行仅剩108血的西瓜投手并拦截海豚。储备充足时完成第2行首炮，观察装填期间的防线压力。
- build_order　先给第5行第4列套南瓜。水路第3行第5列种高坚果，第2行同列先铺莲再种高坚果，按来敌换序。留150救场，攒到550升级第5行冰西瓜。再攒到900，分两次铺莲种玉米投手，合成第2行玉米炮。
- rethink_if　海豚越过高坚果、任一行失去持续火力或末波水路升敌时暂停建设，检查海草和樱桃冷却。首炮装填期间若有敌逼近第4列，暂缓扩炮。

### #422 确认阶段计划

- target_lineup　陆路后排保留12株向日葵，六行第3列保留卷心菜投手，第4列补齐冰西瓜。水路第2、3行第1、2列留无甲双格，先试第2行玉米炮。水路第5列保留高坚果。
- stage_goal　维持六行投手和水路屏障，升级第2行西瓜投手。储备充足时完成第2行首炮，观察装填期间的防线压力。
- build_order　收集阳光，留150救场。冰西瓜冷却结束且余额达到600时升级第2行第4列。再攒到900，分两次铺莲种玉米投手，合成第2行玉米炮。
- rethink_if　海豚越过高坚果、任一行失去持续火力或末波水路升敌时暂停建设，检查海草和樱桃冷却。首炮装填期间若有敌逼近第4列，暂缓扩炮。

### #457 确认阶段计划

- target_lineup　陆路后排保留12株向日葵，六行第3列保留卷心菜投手，第4列维持冰西瓜。水路第2、3行第1、2列留无甲双格，先试第2行玉米炮。水路第5列保留高坚果。
- stage_goal　维持六行投手和水路屏障，储备充足时完成第2行首炮，观察装填期间的防线压力。
- build_order　收集阳光，留150救场。余额达到900时分两次铺莲种玉米投手，合成第2行玉米炮。
- rethink_if　海豚越过高坚果、任一行失去持续火力或末波水路升敌时暂停建设，检查海草和樱桃冷却。首炮装填期间若有敌逼近第4列，暂缓扩炮。

## v6 · #480–531 · periodic · tick 57221 · 已完成 2 旗

可见进度 [12,900,null,null]。目标操作 两项 KEEP，更新预测。

### 战略声明原字段

- primary_goal　维持六行持续火力和水路屏障
- goal_status　ACTIVE
- supporting_evidence　六行冰西瓜均工作，两株水路高坚果满血，两个路障僵尸均已减速
- tradeoff　首炮投入750阳光，保留150阳光救场，暂缓扩炮
- progress_indicator　第5行冰西瓜已有南瓜保护，余额达到900，开始铺设首炮底座
- reconsider_when　海豚越过高坚果、任一行失去持续火力或末波水路升敌
- secondary_goals　[{"goal":"完成第2行第1列首炮并观察装填期间的压力","status":"OPPORTUNISTIC"}]
- plan_update　KEEP
- action_relation　在第2行第1列铺睡莲，保留现有投手和屏障
- development_state　六行冰西瓜与水路屏障已建成，转入首炮试用
- scope　PERSIST

### 确认记录

余额 900 → 700，实收 825，实付 1025，净额 -200。plant × 10，wait × 8，collect_sun × 33，fire_cob × 1。

在位数量净增 lily_pad × 4，cob_cannon × 1，kernel_pult × 2。净减 无。

建设与开炮　#480 lily_pad[2, 1]，#481 kernel_pult[2, 1]，#483 lily_pad[2, 2]，#484 kernel_pult[2, 2]，#485 cob_cannon[2, 1]，#492 开炮，#516 tangle_kelp[2, 6]，#519 lily_pad[3, 1]，#520 kernel_pult[3, 1]，#525 lily_pad[3, 2]，#526 kernel_pult[3, 2]。

### #526 确认阶段计划

- target_lineup　陆路保留12株向日葵，六行第3列保留卷心菜投手，第4列维持冰西瓜。水路第2、3行第1、2列各建一门无甲玉米炮，第5列保留高坚果。
- stage_goal　维持六行火力和水路屏障，首炮待命，备足阳光后完成第3行第二门玉米炮。
- build_order　补齐第3行第2列玉米投手，收集阳光。炮卡冷却结束且余额达到700时合成第二炮，留150救场。
- rethink_if　海豚越过高坚果、任一行失去持续火力或末波水路升敌时暂停建设。首炮装填期间若有敌逼近第4列，暂缓扩炮。

## v7 · #532–638 · watch · tick 63322 · 已完成 3 旗

可见进度 [12,700,null,null]。触发条件 sun>=700，tick 63322。目标操作 空数组。

### 战略声明原字段

- primary_goal　维持六行持续火力和水路屏障
- goal_status　ACTIVE
- supporting_evidence　六行冰西瓜均在工作，两株高坚果均有6900以上生命，首炮就绪
- tradeoff　第二炮花费550阳光，留150用于救场，暂缓补甲
- progress_indicator　第3行两株玉米投手已齐，余额达到700，第二炮可合成
- reconsider_when　海豚越过高坚果、任一行失去持续火力或末波水路升敌
- secondary_goals　[{"goal":"完成第二炮并观察两炮装填期间的防线压力","status":"OPPORTUNISTIC"}]
- plan_update　KEEP
- action_relation　在第3行第1列合成第二炮，保留首炮待命
- development_state　六行火力和水路屏障已建成，第二炮进入初装阶段，接下来回补阳光
- scope　PERSIST

### 确认记录

余额 700 → 1375，实收 1775，实付 1100，净额 675。plant × 7，collect_sun × 71，wait × 25，fire_cob × 4。

在位数量净增 pumpkin × 3，tall_nut × 1，cob_cannon × 1。净减 kernel_pult × 2。

建设与开炮　#532 cob_cannon[3, 1]，#540 开炮，#560 pumpkin[1, 6]，#568 开炮，#582 tangle_kelp[2, 6]，#604 pumpkin[2, 5]，#611 tall_nut[1, 6]，#623 开炮，#624 开炮，#625 tangle_kelp[2, 6]，#633 pumpkin[3, 5]。

### #534 确认阶段计划

- target_lineup　陆路保留12株向日葵，六行第3列保留卷心菜投手，第4列维持冰西瓜。水路第2、3行第1、2列各保留一门无甲玉米炮，第5列保留高坚果。
- stage_goal　维持六行火力和水路屏障，回补阳光，第二炮初装期间保留首炮待命。
- build_order　逐个收集阳光，保留150救场。第3行玉米炮就绪后轮流应对密集敌群。
- rethink_if　海豚越过高坚果、任一行失去持续火力或末波水路升敌时优先救场。两炮均未就绪且敌人逼近第4列时预备樱桃炸弹。

## v8 · #639–653 · periodic · tick 75402 · 已完成 3 旗

可见进度 [12,1375,null,null]。目标操作 空数组。

### 战略声明原字段

- primary_goal　守住水路屏障并维持六行持续火力至第4旗
- goal_status　ACTIVE
- supporting_evidence　两炮均在装填，海豚正啃第2行南瓜，护甲余2740，内层高坚果余6468
- tradeoff　暂缓扩建，保留150阳光用于樱桃炸弹
- progress_indicator　六行各有冰西瓜和卷心菜投手，水路两道高坚果均在位
- reconsider_when　第2行护甲耗尽、敌人越过高坚果或任一行失去持续火力
- secondary_goals　[{"goal":"收取剩余阳光，为下阶段备资","status":"OPPORTUNISTIC"}]
- plan_update　KEEP
- action_relation　收取25阳光，短步复查第2行屏障受损情况
- development_state　两门玉米炮均已建成，末波收尾后将进入下一次选卡
- scope　PERSIST

### 确认记录

余额 1375 → 1600，实收 225，实付 0，净额 225。collect_sun × 9，wait × 6。

在位数量净增 无。净减 无。

建设与开炮　无。
