# Task 020 · 泳池生存完整植物目录

在 `ai-dev` 的 `909702a00b9c354dda48593c6ca5b2819d81cd7c` 上开发。完整目录接入了 49 个正常选卡身份，适用于普通、困难、无尽的自主十卡入口。旧入口默认仍为 16 张候选。冒险、固定卡组、商店购买和正常游戏规则均未扩展。

## 接口和机制

- 运行参数 `--loadout agent --catalog full49` 对应 `pool_survival_full_10`，日志版本 `full49-v1`。`--catalog legacy16` 保留 `pool_survival_agent_10` 的 `legacy16-v1`。完整目录是在同一个隔离档案上扩大控制范围。空场 50 阳光，原生十槽，没有泳池清洁车、修补或额外购买。
- [AIProcess](../../src/Lawn/AIProcess.cpp) 校验请求外形、阶段和版本。[AIAdventure](../../src/Lawn/AIAdventure.cpp) 的 `Selection / TrySelect / AdvancePoolIntro` 保留原生选卡限制、风险提示和动画。可选、可拿卡和当前落点分别判断。组合先整组检查，缺升级前置不会阻止选卡。种植复用 `CanPickUp / CanPlantAt / MouseDownWithPlant`。提交前失败不会点击、推进或改变 revision。
- [原生模仿范围](../../src/Lawn/Widget/ImitaterDialog.cpp) 为前 40 种。模型结构化选择为 48 种原卡加 40 种 `imitater:<seed>` 形式，最多一张模仿卡。协议把身份与目标拆成 `seed` 和 `imitates`。模仿者和原卡可同时携带。变身前实体占用目标类型层，`Plant::ImitaterMorph` 创建新 ID，之后用目标类型与 `imitated:true` 标识。换槽按原生卡片身份传递刷新计数，改模仿对象时用新对象的周期。
- [状态编码](../../scripts/ai/pvz_ai/llm_prompt.py) 沿用原空间坐标，扩展版本为 `pool-loadout-v2`、`pool-full-layers-v1`、`pool-full-rules-v1`。完整机制表只给选卡请求。战斗显示当前卡、现存植物、复制目标和完整合法动作。没有加入对策表、固定开局或选卡建议。
- `NativeStatus` 对应原生状态并保留准备、特殊动作、射击和唤醒计数。未识别枚举会报错。地上启用条件见 `working`，还须查具体状态才能判断是否武装完毕、正在消化或可发炮。离地窝瓜、被提起和压扁的实体可有空层。睡眠、唤醒、变身和抓取期间不计正常工作。阵营由 `mMindControlled` 给出，冻结、黄油定身和弹坑单列。
- `fire_cob` 由模型选炮、时机与落点。每门就绪可点的炮对应 54 个格心，按零基行列解码为 `first_choice + 9*row + col`。原生 `Plant::MouseDown` 选炮，`Board::MouseDownCobcannonFire` 定向发射。近点保护可能占 30 tick，故协议统一要求 31–1000 tick。模型仍为普通操作 100–1000、铲除 1–1000。所有推进计入总预算。瞄准中若失去炮或战斗结束，记录 `cob_cancelled`。`cob_fired` 仅确认原生发射指令，无法据此认定命中。
- [环境规范](../ai/ENVIRONMENT_SPEC.md#full-plant-catalog) 与 [协议](../ai/PROTOCOL_SPEC.md#full-plant-actions) 给出了字段和边界。独立读取器核对整组动作、冷却、价格、占位和回执，页面显示复制体、双格炮、友敌、瞄准与弹坑。

## 一次自然模型冒烟

**已守住 2 旗，按首段评估上限停止，真实极限未知。** 唯一新模型局 `logs/task020/game.jsonl`，Run ID `c50582bff16b4cab91f621f21e6362fc`。正常空场 50 阳光，首轮结束进入阶段 1 的 `seed_selection`，已生成 0/20 波，`terminal.done=false`，结果为 `interrupted / flag_limit`。评估工具返回 2。未为下一阶段调用模型，未启动第二局。

| 记录项 | 实际值 |
|---|---|
| 后端 | 已有 ChatGPT 登录，Codex CLI 0.178.0-alpha.5，下限 0.177.0，`gpt-6.2-sol`，low，独立会话，plan 关闭 |
| 预算使用 | 模型 258/300，决策 258/300，确认 258 步，执行 42,244/50,000 tick |
| 计时 | Runner 879.840/1,200 秒，含 reset，不含进程启动。评估总耗时 881.441 秒。单次上限 90 秒或剩余时间，取较小值 |
| 单次调用 | 平均 3.384 秒，中位 3.202 秒，最大 7.012 秒 |
| CLI 用量 | 258 次均有输入和输出计数。输入 3,679,478，含缓存 105,984。输出 9,774，含推理 4,323。`total_tokens` 未返回 |
| 操作 | 初选 1，收阳光 215（83.3%），种植 37，等待 5，铲除 0，炮击 0 |
| 校验 | 258 个不同会话，模型错误 0，应用重试 0，记录到 CLI 通知 0。无人工接管或回退 |

按槽 0–9，模型自选向日葵、模仿向日葵、土豆地雷、窝瓜、荷叶、香蒲、西瓜投手、冰西瓜、双子向日葵、樱桃炸弹。对应实际种植次数为 10、2、2、0、7、2、8、3、3、0。模型未选玉米炮，主动发射能力由工程验证。

- 第 17 步，tick 4939 在 (1,1) 支付 50，种下模仿者 `ep1-plant-65929221`。该步确认时 tick 5439，已变为向日葵 `ep1-plant-65994758`，保留复制标记。第 42 步在 (1,2) 再种一次。
- 香蒲两次原生扣费为 225、275。双子向日葵三次为 150、200、250，冰西瓜三次为 200、250、300。种植回执排除了后续收款对扣费判断的干扰。
- 最后 tick 42,670 包含开局 426 tick，revision 258。阳光 350、在途 0，留下 9 株向日葵（含 2 株复制体）、3 株双子向日葵、5 株西瓜投手、3 株冰西瓜、2 株香蒲、5 片荷叶和 1 个土豆地雷。这段记录只说明接口能支持一次自然选择和首段战斗。

## 工程证据

[隔离场景脚本](../../scripts/ai/smoke_full_plants.py) 只接受报告 `engineering_fixture=full_plants` 的独立构建。普通 Runner 默认拒绝该构建。宏 `PVZP_AI_FULL_TEST` 仅用于预置前置植物、测试资金、首步激活、测试敌人与加速跨波，不向正式接口暴露摆阵或跳关命令。

- 无尽逐项入场、原卡实际种植 48/49，墓碑吞噬者因无墓碑不能种。40 个模仿目标全部与原卡同组选入，39 个完成原生变身。无目标、升级卡目标、模仿自身、未知对象、重复模仿卡和重复原卡均被拒绝。拒绝前后比较完整观测及合法表。普通、困难完整目录及旧 16 无尽另做了选卡和入场。
- 完整工程链 `logs/task020/engineering/check-1.jsonl`，Run ID `77ba37e30e53449591e4031b6c3545ab`。82 步、8,500 执行 tick，按测试上限 `tick_limit` 停止，零模型调用。脚本还核对紧凑输入能逐项还原合法动作。逐卡与模仿遍历的输出另存于同目录 `check-1.txt`。
- 一个测试玉米投手预置在 (0,1)，另一个由动作放在 (0,0)。tick 1091 支付 500，炮 `ep1-plant-66191369` 同时占两个主层。1790 选中近点，1820 收到发射回执，1890 观察到发射中。重装后 5490 铲除，两格均腾空。另测远点立即下达，未就绪、错误 ID、30 tick、重复发射和已铲目标拒绝。两门炮的 108 个目标在离线测试中逐项解码。
- 观察到土豆地雷准备、钻出和武装。南瓜内的大喷菇升级为沉睡忧郁菇，咖啡豆唤醒。毁灭菇留下弹坑，魅惑后普通僵尸 `ep1-zombie-66256905` 变为友方，另见蹦极提起及空层。针对覆盖层的复测在 (0,0) 铲掉咖啡豆，同格主植物保留，见 `engineering/overlay.txt`。
- 同一局跨入阶段 1，tick 8481，原坚果由槽 7 换到 8，剩余 1,942 tick。槽 2 的模仿坚果改为槽 0 模仿高坚果，剩余 2,022 tick，未与原卡合并。
- 首版加速夹具一次跨了两个旗边界并过早改动入场冷却，读取校验未通过。修正为按旗分步采样、入场后才设置工程条件。短冷却在交接时已耗尽，改用长冷却卡复核。保留这些开发记录，均不计入模型局。

## 逐项能力与验证依据

下表按原生种子编号排列。价格和完整重装周期取自本次空场选卡记录，单位为阳光和 tick。冷却在计数严格超过原生时长时完成。无尽中 40–47 号价格随原生同类存活计数变化，各次以 `Board::GetCurrentPlantCost` 为准。非升级植物与模仿者仍须通过 `Board::CanPlantAt`，水路、底座、同格层和已有前置均由引擎裁定。

- **S** 表示在隔离引擎中实际选入十卡并入场。49 项初选时均可选。
- **P** 表示 `sweep` 通过合法动作种下原卡，核对种植回执和实体。C++ 在提交时核对实际扣费。升级测试预置所需前置。
- **C** 表示 `copy_targets` 同时选了原卡和对应模仿卡，核对相同价格、独立冷却及同格变身新 ID。
- **G** 表示无墓碑时没有合法位置，原卡强行提交被拒绝，模仿卡同样没有可种位置。
- **E** 表示下文的跨阶段工程轨迹另有相关状态或操作证据。

机制列说明可观察或由引擎执行的行为。S、P、C 的验证止于入场、种下或变身，未逐项触发所有攻击和死亡动画。

| 编号 | 选卡身份 | 起价 / 周期 | 原生条件、状态与操作 | 证据 |
|---:|---|---|---|---|
| 0 | 豌豆射手 `peashooter` | 100 / 751 | 单行射击，观察射击计数 | S、P、C |
| 1 | 向日葵 `sunflower` | 50 / 751 | 生产可点击阳光，飞行中单列在途资金 | S、P、C |
| 2 | 樱桃炸弹 `cherry_bomb` | 150 / 5001 | 一次爆炸，启动计时后消失 | S、P、C |
| 3 | 坚果 `wall_nut` | 50 / 3001 | 阻挡，按当前 HP 观察，未购买修补 | S、P、C、E |
| 4 | 土豆地雷 `potato_mine` | 25 / 3001 | 受原生地面限制，准备、钻出、布好与爆炸状态 | S、P、C、E |
| 5 | 寒冰射手 `snow_pea` | 175 / 751 | 直线冰豌豆，敌人减速状态独立 | S、P、C |
| 6 | 大嘴花 `chomper` | 150 / 751 | 近距离咬合、吞咽、消化，区分咬空 | S、P、C |
| 7 | 双发射手 `repeater` | 200 / 751 | 双发，机枪射手的升级前置 | S、P、C |
| 8 | 小喷菇 `puff_shroom` | 0 / 751 | 昼眠，唤醒后短程喷射 | S、P、C |
| 9 | 阳光菇 `sun_shroom` | 25 / 751 | 昼眠，小型、长大中、大型及产阳光 | S、P、C |
| 10 | 大喷菇 `fume_shroom` | 75 / 751 | 昼眠，穿透喷雾，可升级忧郁菇 | S、P、C |
| 11 | 墓碑吞噬者 `grave_buster` | 75 / 751 | 原生要求墓碑，泳池无墓碑，落地与吞噬有映射 | S、G |
| 12 | 魅惑菇 `hypno_shroom` | 75 / 3001 | 昼眠，醒后被吃可产生友方僵尸 | S、P、C、E |
| 13 | 胆小菇 `scaredy_shroom` | 25 / 751 | 昼眠，远程喷射，缩下、躲藏、抬起 | S、P、C |
| 14 | 寒冰菇 `ice_shroom` | 75 / 5001 | 昼眠，唤醒后一次冻结，观察 frozen | S、P、C |
| 15 | 毁灭菇 `doom_shroom` | 125 / 5001 | 昼眠，唤醒后爆炸，留下禁种弹坑 | S、P、C、E |
| 16 | 荷叶 `lily_pad` | 25 / 751 | 水面底座，区分初始无敌及同格上层 | S、P、C |
| 17 | 窝瓜 `squash` | 50 / 3001 | 察看、起跳、下落，离地后不占格 | S、P、C |
| 18 | 三线射手 `threepeater` | 325 / 751 | 本行和相邻行射击 | S、P、C |
| 19 | 缠绕海草 `tangle_kelp` | 25 / 3001 | 裸水面，抓取并消耗 | S、P、C |
| 20 | 火爆辣椒 `jalapeno` | 125 / 5001 | 整行一次火焰，使用原生清冰 | S、P、C |
| 21 | 地刺 `spikeweed` | 100 / 751 | 受地面限制，践踏攻击，可升级地刺王 | S、P、C |
| 22 | 火炬树桩 `torchwood` | 175 / 751 | 按原生规则改变穿过的豌豆 | S、P、C |
| 23 | 高坚果 `tall_nut` | 125 / 3001 | 阻挡，独立 HP，未购买修补 | S、P、C |
| 24 | 海蘑菇 `sea_shroom` | 0 / 3001 | 裸水面，昼眠，短程喷射 | S、P、C |
| 25 | 路灯花 `plantern` | 25 / 3001 | 照雾，泳池白天无雾也可选 | S、P、C |
| 26 | 仙人掌 `cactus` | 125 / 751 | 低姿、升高、高姿、降低 | S、P、C |
| 27 | 三叶草 `blover` | 100 / 751 | 一次吹风，按原生作用范围结算 | S、P、C |
| 28 | 裂荚射手 `split_pea` | 125 / 751 | 朝前后射击 | S、P、C |
| 29 | 杨桃 `starfruit` | 125 / 751 | 五向发射星形弹 | S、P、C |
| 30 | 南瓜 `pumpkin` | 125 / 3001 | 护甲层，可与底座、主植物共存 | S、P、C、E |
| 31 | 磁力菇 `magnet_shroom` | 100 / 751 | 昼眠，吸取金属及恢复，可升吸金磁 | S、P、C |
| 32 | 卷心菜投手 `cabbage_pult` | 100 / 751 | 抛射卷心菜 | S、P、C |
| 33 | 花盆 `flower_pot` | 25 / 751 | 底座层，保留花盆初始保护 | S、P、C |
| 34 | 玉米投手 `kernel_pult` | 100 / 751 | 抛射玉米或黄油，区分黄油与定身 | S、P、C、E |
| 35 | 咖啡豆 `coffee_bean` | 75 / 751 | 睡眠目标，临时覆盖层和唤醒计时 | S、P、C、E |
| 36 | 大蒜 `garlic` | 50 / 751 | 被啃咬后触发原生改道 | S、P、C |
| 37 | 伞叶 `umbrella_leaf` | 100 / 751 | 邻近拦截，区分触发及反弹 | S、P、C |
| 38 | 金盏花 `marigold` | 50 / 3001 | 产钱币，无单独的拾币动作 | S、P、C |
| 39 | 西瓜投手 `melon_pult` | 300 / 751 | 溅射投掷，可升冰西瓜 | S、P、C |
| 40 | 机枪射手 `gatling_pea` | 250 / 5001 | 升级双发射手，连续射击 | S、P |
| 41 | 双子向日葵 `twin_sunflower` | 150 / 5001 | 升级向日葵，双份产阳光 | S、P |
| 42 | 忧郁菇 `gloom_shroom` | 150 / 5001 | 升级大喷菇，继承睡醒条件，周围攻击 | S、P、E |
| 43 | 香蒲 `cattail` | 225 / 5001 | 升级荷叶，替换底座，追踪攻击 | S、P |
| 44 | 冰西瓜 `winter_melon` | 200 / 5001 | 升级西瓜投手，减速溅射 | S、P |
| 45 | 吸金磁 `gold_magnet` | 50 / 5001 | 升级磁力菇，吸钱币，非昼眠 | S、P |
| 46 | 地刺王 `spikerock` | 125 / 5001 | 升级地刺，保留原生受损与攻击 | S、P |
| 47 | 玉米加农炮 `cob_cannon` | 500 / 5001 | 同一行相邻两株玉米投手，从左格升级，双格同 ID，手动瞄准、发射、重装、铲除 | S、P、E |
| 48 | 模仿者 `imitater` | 随目标 / 随目标 | 指定 0–39 号目标，单独卡槽，准备、变身、新实体和跨阶段冷却 | S、39 次变身、G、E |

## 验证边界

- 正式与隔离构建均在本机 macOS ARM64 编译。88 项 Python 检查通过。独立读取器及汇总工具核对了模型输入、合法动作映射、确认步骤和费用。WebKit 分别在宽 1360 和 450 的窗口中检查 17 条记录、574 个快照的导航、棋盘和身份。新增 22 个模型快照和 31 个工程快照，原 15 份记录逐项比较一致，包含 Task 019 的原始结果。
- 使用最终正式构建执行 `python3 -B scripts/ai/smoke_reset_observe.py build-mac/pvz-portable assets`。冒险 1-1 两次 reset 均为 856 个开场 tick，150 阳光、豌豆射手价格 100。冻结 1.5 秒、非法请求无变化和正常关闭通过。
- 模型进程启动后在代码审查中补齐握手的最少炮击 tick 字段、整理内部棋盘检查，并修正了咖啡豆覆盖层的独立铲除点击点与梯子记录。最终构建已重编，新增命中路径另用隔离工程进程复测。模型局没有携带咖啡豆或玉米炮，未为这些改动重跑模型。
- 本轮未覆盖实战中每种攻击、死亡或跨阶段组合，尤其未实测瞄准过程中丢炮的取消分支、墓碑吞噬实际吞食、带梯子的咖啡豆组合和长局稳定性。普通、困难未重打全局，冒险和人类模式未做新人工通关。未加入自动选目标、自动收阳光、金币拾取动作或持续记忆。

## 复查与启动

从仓库根目录运行。以下命令只读现有日志、运行离线检查，或生成本地 HTML。没有大日志的机器可直接用最后一条生成页面。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task020/game.jsonl
python3 -B scripts/ai/summarize_survival.py logs/task020/game.jsonl --details
python3 -B scripts/ai/smoke_full_plants.py --check logs/task020/engineering/check-1.jsonl
(cd scripts/ai && python3 -B -m unittest discover)
python3 -B scripts/ai/review_loadouts.py --from-json scripts/ai/diagnostics/pool_review.json
```

打开 `logs/review/pvz_review.html`。Task 020 默认是短模型冒烟，下方的工程记录含炮击和魅惑。虚线标明模仿关系，两格炮共用实体 ID。快照只代表确认边界，步内短暂动画可能不可见。

本地 macOS ARM64 沿用已配置的 CMake、Ninja 和现有依赖。下列工程命令会启动独立原生测试进程，不发模型请求。输出文件必须尚不存在。

```sh
cmake --build build-mac -j 5
cmake -S . -B build-mac/full-test -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$(sed -n 's/^CMAKE_TOOLCHAIN_FILE:FILEPATH=//p' build-mac/CMakeCache.txt)" \
  -DVCPKG_INSTALLED_DIR="$PWD/vcpkg_installed" -DVCPKG_MANIFEST_INSTALL=OFF \
  -DCMAKE_CXX_FLAGS=-DPVZP_AI_FULL_TEST
cmake --build build-mac/full-test -j 5
mkdir -p logs/task020/engineering
python3 -B scripts/ai/smoke_full_plants.py logs/task020/engineering/new-check.jsonl
```

本轮唯一一次模型启动命令如下。**执行会启动游戏并调用 Codex**。已有轨迹路径拒绝覆盖。新实验须换新路径。旧 16 卡入口使用 `--catalog legacy16` 或省略该参数，其余自主选卡参数不变。

```sh
/usr/bin/caffeinate -i python3 -B scripts/ai/evaluate.py build-mac/pvz-portable assets \
  --mode pool_survival_endless --loadout agent --catalog full49 \
  --agent llm --backend codex --episodes 1 --prompt baseline --max-retries 0 \
  --max-calls 300 --max-decisions 300 --max-ticks 50000 --max-seconds 1200 \
  --evaluation-flag-cap 2 --trajectory logs/task020/game.jsonl
```
