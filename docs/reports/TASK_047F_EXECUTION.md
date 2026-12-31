# Task 047F · 执行与复核

[设计及完整提示](TASK_047F_EXPERIMENT_DESIGN.md) · [结果](TASK_047F_COMPARISON.md)

同一局 1,655 个已确认步骤。离线顺序 A、B1、B2、B3、C。五次逻辑请求、五次物理调用，首次均成功，无应用层重试。五个会话指纹互异，独立临时目录，沿用隔离后端。唯一传入的复盘意见为 C 中按原顺序附加的 B1–B3 首次全文。无额外评审模型、游戏动作或经验写回。

模型 `gpt-6.2-sol`，low，Codex CLI `0.180.0-alpha.5.1`，每次上限 420 秒。下表缓存是输入子集，推理列照录后端值，无法据此判断内部推理过程。耗时为逐请求计时，未包含离线准备。

|会话|输入字节|输入 token|其中缓存|输出 token|推理|秒|
|---|---:|---:|---:|---:|---:|---:|
|A|166395|77553|0|5412|0|110.704148|
|B1|55460|31658|0|3221|0|66.703074|
|B2|54406|32149|8832|3256|0|67.296673|
|B3|66872|37685|0|2645|0|55.236242|
|C|194812|86657|8832|5811|0|118.545436|
|分层合计|—|188149|17664|14933|0|307.781425|
|全部|—|265702|17664|20345|0|418.485573|

直接组输入加输出 82,965 token。分层组 203,082，约 2.45 倍，串行耗时约 2.78 倍。全实验 286,047 token。没有实际账单数据。C 的前 166,395 字节与 A 完全相同，追加 28,417 字节。缓存计数不用于判断模型间信息流。

## SHA-256

|会话|输入|响应|复盘原文|
|---|---|---|---|
|A|`3a8648ef477693bf5fbad64be6fc420a66853dbeeb34f5edc3265089c4268378`|`672c144bf7da67afdb95cd6e10f96d2e7c248b8263abc2251f5989b461bc8539`|`ee315181a04ae3d673662b547828d3370beb323ca6c938f954a81fb28acb5513`|
|B1|`72213e664399558bf748b09bfaf0521a3a9ea9fc0b5ccd95629e8c08b077612e`|`b6cb60a8e812515426906b03280704af15d5ba07a2ca08f44280975c742fd32e`|`6f0da4b92d13baed7d222a5c5b7bd189efb311222493268827b19ed15350dc9e`|
|B2|`d5a4fe49361a31801e65d81bd13fd8a09b79d312c7c50b19313558866190d797`|`fba639382ed0320433ebe367f9866b0262ddb5499d99fe1040ac1b57d6b5f94b`|`c405ff296c8b407c74f3d309e4307eb251a31fb0c8e5d3b9340b3c9ba74e7232`|
|B3|`d74f2fe717d6d9f1e9b07a4e295f665e525af943e666695b37cceffde12f3540`|`11fbed00fd9bcaf256f481b10f667500dbee7e8bafde5db3a31912bfa97e632e`|`21bb7463b5c07b419f5b91e3c8e8988f87d1bec8d3f4e268f4d3360916095ff1`|
|C|`12d21d6be8c72a6d592298d7bbdd5c85a05e1ceb36144cbf8e4d04646f972858`|`5da514fd68d40d0cfcbcd368f038021e0082a943c01710c40bfb4323f8616c17`|`90e3177102ec708d7a77334b01ed395c2167c4f6e4c05e84f6d249a7e5f4f356`|

本地 `logs/task047f/` 根目录保存事实源指纹、提示、方法、对照标准、配置与清单。各同名子目录保留 input.txt、request.json、attempt.json、first_response.json、first_review.txt 和 result.json。仓库中的五份原文与 first_review.txt 逐字节核对。完整请求与运行数据只留在本机。

在保有归档的仓库根目录运行以下只读检查，无模型调用。仅克隆 GitHub 时可核验原文指纹，无法重建未发布的原始轨迹。

```sh
python3 -B scripts/ai/layered_review.py verify
shasum -a 256 docs/reports/TASK_047F_{A,B1,B2,B3,C}.md
cd scripts/ai
python3 -B -m unittest test_layered_review test_objective_evidence test_continue_milestones
```
