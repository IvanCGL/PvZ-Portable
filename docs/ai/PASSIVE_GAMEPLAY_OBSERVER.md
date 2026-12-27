# 被动游戏机制观察器 native-v1

仅用于离线研究。默认关闭。原生文件可能含隐藏信息，禁止接入决策、复盘提示或经验导入。无需启用知识注入。所有命令从仓库根目录运行，输出须为新路径。

## 读取历史或原生记录

```sh
python3 -B scripts/ai/observe_mechanics.py logs/task038/game.jsonl --out logs/task040b/history-new
python3 -B scripts/ai/observe_mechanics.py logs/task040b/checked.jsonl --native --out logs/task040b/doors-new --rule attack.winter --entity screen_door --event damage
```

不加过滤器可查看完整统计。输出 samples.jsonl 保留原文件和从 1 开始的行号，summary.json 含来源版本、过滤条件、计数、分布和错误，investigate.jsonl 单列冲突。原生文件先扫描完整性再提取，须在进程退出后分析。错误时退出码 2，不能将残片当作通过。原文件缺失须核对启动参数、二进制和输出权限。

- Level 1 关联同 run、episode、index 的 decision 和 transition。用稳定 ID 比较血量、寒冷、冻结、工作、被抓、消失、就绪与行为。公开发炮事件保留原 tick。相邻状态间可能有多次作用，规则标签只用于筛选候选，整段出现过的车辆、投篮、冰瓜等可以同时入选。消失还可能涉及主动铲除。先用 read_trajectory.py 校验历史协议。
- Level 2 直接记录原生路径。按文件、run、pid、begin.seq、episode、实体类别及 ID 关联，恢复分支由 restored 和 cp 前缀区分。header 携带构建、观察器及对照知识版本，kb 指记录器的参照版本，即使没有启用知识注入也有值。实体枚举对照 knowledge/catalog.json，公开 ID 如 ep1-plant-66060295。shot 为弹体 ID。位置用零基行列和引擎像素，生命值为 HP，计数按更新。seq 全文件递增，同 tick 依此排序。更新内使用即将完成的 tick，更新外用当前 tick。重置和恢复从获得初始状态后开始记录。
- observed 为筛选后有无记录，source 为当前知识库父规则状态。valid 和 incomplete 区分所选事件或组合记录的完整度。consistent、conflict、insufficient 独立判断知识符合性。只对版本匹配、来源齐全且适用的铁门伤害自动比对。无过滤时一发可有创建、命中、多目标结算等多条记录，不能当作独立试验次数。统计单发用 timing.cob 的 cycle，逐目标用 attack.winter 的 damage，伞用 interaction.concurrent 的 nearby。相邻拦截窗口为 0..5 tick，仅作分组。事件原始顺序看 seq，分析行可在配对完成时才输出。
- begin/end、序号、时钟、lost、截断和缺失配对用于识别残缺。序号断裂或缺尾时整份原生文件保守降为不足。未飞完或未就绪可单独形成 incomplete，不代表记录器损坏。未埋点的路径无法靠序号发现。发现冲突须复查对应构建、事件上下文、公式及例外，手工更新知识依据并重新验证。分析器没有写回机制。

## 构建与开关

macOS 沿用本机 vcpkg 和已有依赖。示例假定 VCPKG_ROOT 指向 Developer/vcpkg。正式构建使用全新目录，切勿复用工程测试缓存。

```sh
cmake -S . -B logs/observer-release -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" \
  -DVCPKG_INSTALLED_DIR="$PWD/vcpkg_installed" -DVCPKG_MANIFEST_INSTALL=OFF
cmake --build logs/observer-release -j 6
```

下次获准实验时，沿用 evaluate.py 的原参数，指定上述目录中的 pvz-portable 和原资源目录，另加 `--observer logs/<新实验目录>/native.jsonl`。去掉即关闭。每个进程、恢复分支分配独立文件，不跨不兼容构建恢复。与轨迹、checkpoint 目录分开。结束后检查文件存在且通过离线分析。旧二进制不会产生文件。保持实验时限和对照条件一致，磁盘写入和计时噪声可能影响墙钟预算。

工程测试另用上述配置，将构建目录换成 logs/task040b/build，配置时另加 `'-DCMAKE_CXX_FLAGS=-DPVZP_AI_FULL_TEST -DPVZP_OBSERVER_TEST'`。这会固定测试随机状态并创建合成场景，严禁正式使用。编译后运行下列命令。

```sh
python3 -B scripts/ai/smoke_observer.py logs/task040b/checked.jsonl
cd scripts/ai
python3 -B -m unittest test_observer
```

## 维护

环境只给 worker 子进程传 PVZ_OBSERVER_FILE 和 PVZ_OBSERVER_RUN，未指定时清除继承值。AIProcess 控制生命周期，MechanicsObserver 在 AI 构建中惰性求值，独占创建权限 0600，步末批量同步写入，单步缓存上限 1 MiB。容量溢出或异常累计 lost，写失败关闭文件，缺尾可检查。无异步线程，慢盘仍可能阻塞。新埋点只读取已有局部值，放在实际调用或状态改变处，不重新寻敌、采样或执行伤害。新增复合分析需按段清空引用，更新版本、枚举、测试与证据边界。参阅 [Task040B 报告](../reports/TASK_040B_PASSIVE_GAMEPLAY_OBSERVER.md)。
