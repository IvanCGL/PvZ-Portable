# Task 047B · 四旗真实游戏数据

全新空场，#1–384 为首轮，#385–653 为次轮。全局 tick 426 至 77689，期间推进 77263 ticks。四旗时六车均可用，无自然战败。

## 经济与操作

ResourceLedger 按收取面值与实际种植付款记账，初始资金和升级前置不重复计入。按原卡或模仿目标归为单一支付类别。工作普通含已变身且工作的模仿者，双子权重为二。有效时间仅计起始为 playing 的动作，每秒 100 ticks。最高值取确认端点。存活资产按在位实体的历史投入含已消耗前置计。单株实际贡献、漏收和过期总量未能可靠拆分。

|项目|1–2 旗|3–4 旗|四旗|
|---|---|---|---|
|期初余额|50|375|50|
|期末余额|375|1600|1600|
|期末在途|0|0|0|
|有效战斗秒|425.98|315.46|741.44|
|实收|5750|4600|10350|
|天降|1275|725|2000|
|植物|4475|3875|8350|
|实付|5425|3375|8800|
|生产|600|0|600|
|常驻攻击|4000|2300|6300|
|防御|0|875|875|
|底座|125|125|250|
|一次性|700|75|775|
|净额|325|1225|1550|
|实收/秒|13.498|14.582|13.959|
|实付/秒|12.735|10.699|11.869|
|工作普通|12|12|12|
|工作双子|0|0|0|
|工作等效|12|12|12|
|区间峰值等效|12|12|12|
|区间最高余额|575|1600|1600|
|存活投入|4325|7625|7625|
|可用车|6|6|6|
|select_seeds|1|1|2|
|plant|52|23|75|
|collect_sun|230|184|414|
|wait|101|56|157|
|shovel|0|0|0|
|fire_cob|0|5|5|
|wait 累计 ticks|14270|9018|23288|

等待统计只计 wait 动作的实际推进时间，含交接等待。四旗首次出现于 #650，余额 1575。#651 收取、#652–653 等待后交接，最终 1600。未发第三次选卡。

## #1 选卡与本轮使用

|卡片（原顺序）|实际种植|
|---|---|
|sunflower|9|
|imitater:sunflower|3|
|potato_mine|3|
|squash|7|
|lily_pad|5|
|cabbage_pult|8|
|melon_pult|7|
|winter_melon|4|
|cherry_bomb|1|
|tangle_kelp|5|

按实际建设类型合并模仿目标，含消耗品和升级购买。

sunflower × 12，potato_mine × 3，cabbage_pult × 8，squash × 7，lily_pad × 5，melon_pult × 7，winter_melon × 4，tangle_kelp × 5，cherry_bomb × 1。

### #384 · tick 44611 · 2 旗

零基坐标。底、主、甲、附分别标层，→ 为同一实体右格，※ 为未工作。· 为空。

|行 / 列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|主cabbage_pult|·|·|·|
|1|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|·|·|·|·|
|2|·|·|·|底lily_pad<br>主cabbage_pult|底lily_pad<br>主melon_pult|·|·|·|·|
|3|·|·|·|底lily_pad<br>主cabbage_pult|底lily_pad<br>主winter_melon|底lily_pad|·|·|·|
|4|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|·|·|·|·|
|5|主sunflower|主sunflower|主sunflower|主cabbage_pult|主melon_pult|·|·|·|·|

sunflower × 12，cabbage_pult × 7，lily_pad × 5，winter_melon × 4，melon_pult × 2。共 30 个在位实体，占 26 格。

## #385 选卡与本轮使用

|卡片（原顺序）|实际种植|
|---|---|
|sunflower|0|
|lily_pad|5|
|tall_nut|3|
|pumpkin|4|
|melon_pult|0|
|winter_melon|2|
|kernel_pult|4|
|cob_cannon|2|
|tangle_kelp|3|
|cherry_bomb|0|

按实际建设类型合并模仿目标，含消耗品和升级购买。

pumpkin × 4，tall_nut × 3，lily_pad × 5，winter_melon × 2，kernel_pult × 4，cob_cannon × 2，tangle_kelp × 3。

### #653 · tick 77689 · 4 旗

零基坐标。底、主、甲、附分别标层，→ 为同一实体右格，※ 为未工作。· 为空。

|行 / 列|0|1|2|3|4|5|6|7|8|
|---|---|---|---|---|---|---|---|---|---|
|0|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|主cabbage_pult|·|·|·|
|1|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|·|甲pumpkin<br>主tall_nut|·|·|
|2|·|底lily_pad<br>主cob_cannon|底lily_pad<br>主cob_cannon→|底lily_pad<br>主cabbage_pult|底lily_pad<br>主winter_melon|底lily_pad<br>主tall_nut<br>甲pumpkin|·|·|·|
|3|·|底lily_pad<br>主cob_cannon|底lily_pad<br>主cob_cannon→|底lily_pad<br>主cabbage_pult|底lily_pad<br>主winter_melon|底lily_pad<br>主tall_nut<br>甲pumpkin|·|·|·|
|4|主sunflower|主sunflower|主sunflower|主cabbage_pult|主winter_melon|·|·|·|·|
|5|主sunflower|主sunflower|主sunflower|主cabbage_pult|甲pumpkin<br>主winter_melon|·|·|·|·|

sunflower × 12，cabbage_pult × 7，lily_pad × 10，winter_melon × 6，pumpkin × 4，tall_nut × 3，cob_cannon × 2。共 44 个在位实体，占 32 格。

## 实体变化

无主动铲除。Spatial History 排除一次性消耗、模仿变身和升级前置后，确认两次被动离场。#41 卷心菜投手 (5,3)，#258 西瓜投手 (0,4)。未从离场反推攻击者。两轮建设共花 8800，减去 775 消耗品、400 被动离场投入，存活投入 7625。

|升级步|前置|新实体|原点|
|---|---|---|---|
|152|melon_pult|winter_melon|[4, 4]|
|198|melon_pult|winter_melon|[1, 4]|
|239|melon_pult|winter_melon|[3, 4]|
|297|melon_pult|winter_melon|[0, 4]|
|421|melon_pult|winter_melon|[5, 4]|
|456|melon_pult|winter_melon|[2, 4]|
|485|kernel_pult × 2|cob_cannon|[2, 1]|
|532|kernel_pult × 2|cob_cannon|[3, 1]|

两门炮共占四格，开炮确认步为 #492、540、568、623、624。动作次数不等同于命中次数。

## 工作等效产能新高

|等效|首次步|tick|余额|
|---|---|---|---|
|1|2|1389|0|
|2|7|2340|0|
|3|14|3590|0|
|4|24|4790|0|
|5|25|5090|0|
|6|45|7200|0|
|7|53|8200|50|
|8|60|9000|0|
|9|67|9800|25|
|10|69|10000|0|
|11|118|15200|0|
|12|131|16700|250|

## 每 60 游戏秒采样

从起始 tick 按 6000 ticks 取首个达到或越过该点的端点，不插值，另附终点。

|计划 tick|实际 tick|步|余额|累计实收|累计实付|工作等效|
|---|---|---|---|---|---|---|
|426|426|0|50|0|0|0|
|6426|6500|38|25|375|400|5|
|12426|12500|93|25|1075|1100|10|
|18426|18500|147|175|2000|1875|12|
|24426|24501|203|250|2875|2675|12|
|30426|30511|254|275|3850|3625|12|
|36426|36461|308|325|4675|4400|12|
|42426|42461|367|225|5600|5425|12|
|48426|48520|414|400|6175|5825|12|
|54426|54521|458|500|7125|6675|12|
|60426|60522|506|550|7925|7425|12|
|66426|66502|560|525|8850|8375|12|
|72426|72502|612|1075|9675|8650|12|
|77689|77689|653|1600|10350|8800|12|
