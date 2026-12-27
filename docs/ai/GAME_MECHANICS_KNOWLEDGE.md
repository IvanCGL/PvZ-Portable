# 泳池无尽机制库维护说明

[pool-mechanics-v1](../../scripts/ai/knowledge/manifest.json) 仅用于离线检索。范围为白天泳池无尽、普通规则、full49。规则不读取对局、个人档案或行动经验。原生合法动作和当前报价始终优先。

## 使用

从仓库根目录进入脚本目录。查询只需 Python 标准库和已提交的 JSON。生成与逐字节检查还需 Git 本地存在历史提交。

```sh
cd scripts/ai
python3 -B -m knowledge --subject plant.sunflower --category economy
python3 -B -m knowledge --subject zombie.catapult --category attack --status partial
python3 -B -m knowledge --mode pool_survival_endless --id spawn.pool --json
python3 -B -m knowledge --status pending
python3 -B -m knowledge.generate --check
python3 -B -m unittest test_knowledge
```

```python
from knowledge import Knowledge
kb = Knowledge()
rules = kb.query(subject="plant.umbrella_leaf", category="interaction", status="verified")
entry = kb.entries["spawn.pool"]
evidence = [kb.sources[key] for key in entry["sources"]]
print(kb.manifest["revision"], evidence)
print(kb.sunflower(3000, collected=1))
print(kb.upgrade_price("plant.cob_cannon", 5))
print(kb.covers((4, 5), (3, 4)), (3, 5) in kb.pool_cells())
```

过滤条件取交集，精确匹配，顺序为原生目录后接规则文件顺序。对象名用协议短名加 `plant.` 或 `zombie.`。按对象返回定义及明确关联的机制，通用环境规则也可按 ID 查。空结果只代表没有匹配。程序复用时将返回的条目视为只读。

## 数据约定

| 文件 | 维护方式 |
| --- | --- |
| [rules.json](../../scripts/ai/knowledge/rules.json) | 人工核对调用链后编辑。按规则 ID 保存条件、作用、例外、数值、限制及证据键。 |
| [catalog.json](../../scripts/ai/knowledge/catalog.json) | 自动生成。按原生名连接枚举、定义表、AI 名称映射，附各对象覆盖清单。 |
| [sources.json](../../scripts/ai/knowledge/sources.json) | 自动生成。证据键对应历史文件、符号和一基行号。 |
| [manifest.json](../../scripts/ai/knowledge/manifest.json) | 自动生成。整个包共用版本、构建、源码提交、模式及三个文件的 SHA-256。 |
| [generate.py](../../scripts/ai/knowledge/generate.py) | 固定历史提交，使用 git show 读取。窄范围正则只适配当前定义写法。 |

- `id` 是稳定的语义名称。对象定义的 `status=verified` 仅表示已核对表值。其 `coverage` 单独标基础字段、适用的行为类别和升级前置。行为类只要有相关已核对分支就保守记 partial，未整理或仅有待核验问题记 pending。非升级对象的升级前置为 not_applicable。类别从关联记录推导，不能由 pending 推断对象具有某种能力。
- 机制的 `status` 在 `when` 的限定范围内判断。verified 已核实，partial 的证据止于 `limit` 所述边界，pending 仅为研究问题。`kind` 分 native、derived、unknown。派生公式和假设见 `when/effect`。历史经验、用途推断和战术建议不进入这里。
- `access` 说明应用规则所需的主要状态。direct 可读当前观察，computed 由公开对象及静态表计算，estimate 只能估算，hidden 无法获得实际抽取结果。目录字段可按公开类型查表。直接观察到状态也不能据此取得内部计数、后续动作或未来敌人。不要把规则中出现的字段名当作新增观察。
- 坐标为零基 (行,列)，距离用逻辑像素，ticks 为对应更新实际执行的次数。数值区间通常含端点，Rand(n) 取 0 至 n−1。表中 refresh_ticks 是阈值，launch_rate_ticks 是参数。模仿者表中占位数值不代表目标报价。僵尸首波、权重和关卡值也不保证实际入选。
- sunflower 只算新普通向日葵的有效生产更新，假设每次可创建阳光，无截顶、无附加成本。产生数量范围不以拾取数反推。完整收取净额是假设值，实际传入的 collected 仅计这株已收的枚数。upgrade_price 只含升级卡，count 包括未死残留。covers 要传入合格在地伞和实际目标原点。pool_cells 只给候选格集合。

## 修订与核验

1. 保持旧版本可从 Git 恢复。先对照目标构建与开发分支，核对调用者、更新顺序、模式、默认值和特殊分支。例如从仓库根目录执行下列命令。

   ```sh
   git diff 863ceab85059 HEAD -- src
   git show 863ceab85059:src/Lawn/Board.cpp | nl -ba | sed -n '4728,4780p'
   ```

2. 修改 rules.json。证据键由 generate.py 的 PATHS 文件代号和历史行号组成，例如 B4768。生成器向上找最近函数或定义。逐项确认生成的符号和上下文，行号存在本身不能证明结论。涉及跨函数条件时保留多个键。若更换源码版本，更新 REV、构建标记、版本号及所有受影响定位。发布数据修订也应换版本，保留旧提交和摘要。
3. 从仓库根目录执行以下命令。生成只重写三个自动文件，检查模式不写入。生成器复核目录规模与关键计算参数，单元测试另与当前协议常量和已提交历史快照交叉验证。

   ```sh
   cd scripts/ai
   python3 -B -m knowledge.generate
   python3 -B -m knowledge.generate --check
   python3 -B -m unittest test_knowledge test_full_plants test_formation_review test_action_experience
   git diff -- knowledge
   ```

4. 对照 [Task039 报告](../reports/TASK_039_GAME_MECHANICS_KNOWLEDGE.md) 复核派生结果。任何新增机制必须可独立定位。若原生表格式变化，先调整提取器与测试，再更新快照。不要回写旧轨迹或修改历史提示以匹配新规则。

## Task040 · v1.1 的部分核实规则与可选接入

v1.1 仍按相同历史树生成。新增人工维护的 [facets.json](../../scripts/ai/knowledge/facets.json)，随清单冻结。父项保留 status、when、limit 与 kind。六条 partial 的 facet.confirmed 只描述核实子集，来源合并父项定位，question 独立留作研究。pending 只有问题。查询完整结构用 `python3 -B -m knowledge --id attack.winter --json`。修订短句和选择顺序时同步更新组装器版本，检查 [integration.py](../../scripts/ai/knowledge/integration.py) 的预算和依赖。

默认关闭。在原 full49 泳池无尽 Codex 命令已有 --stage-plan 与 --trajectory 时追加 `--mechanics 1600`。单段复盘 --steps 或 --overview 也接受该参数。预算 1..8192，单位为每次请求新增 UTF-8 字节，含 JSON 包装。不要将它当作模型 token 上限。读取旧轨迹无需本地重建知识库。新轨迹冻结选用的全部候选短句、清单、版本、预算与摘要，实际发送片段和诊断随 input.mechanics 存储，只有 prompt 内的 mechanics 进入模型。历史重建保留当时的组装器代码。离线检查见 [Task040](../reports/TASK_040_MECHANICS_KNOWLEDGE_INTEGRATION.md)。
