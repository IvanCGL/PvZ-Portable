# Task 018B · Codex 后端错误诊断与最小复测

**历史原因未确定，当前未复现。** 原始第 196 次输入和相邻第 195 次输入各请求一次，都返回了合法动作。两次 CLI 均自然退出，退出码 0。没有证据要求用户重新登录、换模型、换计费方式或重装 CLI。已修复客户端的宽泛数字匹配和首个错误事件一律中止的问题，但无法证明其中任一问题引发了原中断。

本轮使用 2/3 次生成额度，0 次应用重试、0 个 PvZ 进程、0 个 episode。没有额外探测或第三次复测。两个输出只做解码和合法性核验。原有成绩、报告、复盘快照和游戏轨迹保持不变。

## 1. 原始证据

在 `ai-dev` 的 `034dce6f3341b93e7fffffc0e8cc361642eba887` 上开始，初始工作区干净。原始来源为 [Task 018](TASK_018_POOL_SURVIVAL_HARD.md) 的本机 `logs/task018/game.jsonl`，Run ID 为 `b525a66558d04e05ada8068f3915bd92`，episode 为 `ep1`。检查前后 SHA-256 均为 `a7597b6f3dae699340056b8d44da277d52f28fcf7f6e16eea18a20fd3c31b429`。另一次补跑 `rerun-01.jsonl` 保留其第 501 次调用的 `api_transport` 结果，仅离线验证可读性，未用作模型输入。

- 第 584–586 行记录第 195 次成功调用、决策和确认的 step。模型选择 145，收取阳光，推进 100 ticks。最后确认状态为 `playing`，revision 195，tick 34,289，阶段 0，已生成 19/20 波，原生累计 1/10 旗，未判胜负。
- 第 587 行是第 196 次 `model_call`，第 588 行为 `episode_end`。没有第 196 条决策或确认步骤。保存了完整 `input`、原始合法动作、计时与 64 位十六进制 session hash。未保存 CLI 原始事件、错误正文、stderr、HTTP 状态、原始返回码或信号、终止请求和最终回收码。输出与 usage 均为 null。评估程序的退出码 3 属于外层程序。
- 历史记录未单独保存输出 schema 文件。用起点版本未改动的 `scripts/ai/pvz_ai/codex_cli.py::schema` 和原始输入重新生成约束。第 196 条为两个必填整数，choice 0–165、n_ticks 1–1,000，禁止额外字段。choice 146–165 才是可用 1 tick 的铲除动作。其余最低 100 ticks。共 1 等待、144 种植、1 收取、20 铲除，预算显示 1,805 次。对照第 195 条共 167 项，铲除从 147 开始，预算显示 1,806 次。没有重编码棋盘或改写显示预算。
- 旧计时相对调用起点，单位为秒。启动前 0.000855、启动后 0.002747、首个 CLI 事件 0.056676、清理开始 2.724589、观测到退出 2.730931、清理结束 2.731491，总耗时 2.731519。首事件不代表首个模型 token。日志没有 response 或 turn 完成标记。只能定位在 CLI 启动并输出事件之后、取得可用响应之前。旧实现会在事件异常时主动清理进程组，不能由退出时刻反推出 CLI 自然退出或原始信号。
- 原 `permission` 是旧分类结果。没有原消息就无法核实 403、账户权限、模型资格、系统隔离、网络、服务状态、误匹配或提前终止等解释。后一次补跑的不同错误标签也不足以判定同一原因。

## 2. 事件语义与改动

本机 `command -v codex` 指向 `/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex`。二进制与应用所附版本清单均为 `0.178.0-alpha.5`。本机 `exec --help` 只说明 JSONL，没有给出事件终结条件。为此只读核对了 OpenAI 同版本公开发布标签。未对本机二进制与公开源码做逐字节构建比对。

[该版本的事件定义](https://github.com/openai/codex/blob/rust-v0.178.0-alpha.5/codex-rs/exec/src/exec_events.rs#L23-L38) 将顶层 error 描述为不可恢复，但[实际 JSONL 处理器](https://github.com/openai/codex/blob/rust-v0.178.0-alpha.5/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L630-L641) 收到错误通知时输出消息、丢弃内部的 will_retry 标志，然后仍返回运行中。[主循环](https://github.com/openai/codex/blob/rust-v0.178.0-alpha.5/codex-rs/exec/src/lib.rs#L1708-L1725) 对不再重试的错误以及失败或中断的 turn 设置失败标志。[完成分支](https://github.com/openai/codex/blob/rust-v0.178.0-alpha.5/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L739-L778) 分别发出 turn.completed 或 turn.failed，[退出路径](https://github.com/openai/codex/blob/rust-v0.178.0-alpha.5/codex-rs/exec/src/lib.rs#L1823-L1828) 还会检查失败标志。因此，不能从单独一个 error 推出原请求必定失败或必定会成功。

- **执行边界。** `CallTrace.event` 先记录事件，`stream/run` 在原时限内继续读取同一进程，`decode` 再检查完成事件、自然退出、唯一响应和原有严格 JSON 约束。仅允许响应前明确的传输重连提示或带肯定重试标记的传输通知随后成功。未知错误、明确拒绝、turn.failed、非零退出、缺少完成、重复或乱序响应均不放行。违规工具和无效事件立即停止。没有新增应用层重试，CLI 内部请求次数从 JSONL 无法精确推算。
- **分类。** `scripts/ai/pvz_ai/codex_diagnostics.py` 只读错误字段，优先看允许的结构化码和类型，再看明确状态及确定短语。裸数字、请求 ID 和 URL 查询串中的 401、403、429 不作为 HTTP 状态。远端认证或授权、本机文件或隔离权限、限流、配额、传输、模型不可用、事件和输出校验分开。单独的 permission denied 不足以断定远端拒绝。无证据的来源为 unknown，HTTP 状态为 null。
- **传播。** `BackendError.error_details` 经 `llm_agent.py`、`CodexAgent.drain_calls` 和 Runner 写入失败 `model_call`，快照对照入口也保留该字段。历史无该字段时继续沿用旧读取逻辑。成功但带有重连通知的记录可附 `cli_diagnostics`。本轮独立诊断的成功记录也保留该结构。
- **观察与推断。** 记录发生位置、最近 12 条事件的类型和单调时钟偏移、最多 4 条错误通知、是否见到最终响应及两种 turn 终结事件。错误字段分列来源、允许的类型与码、HTTP 状态及出处、短摘要、分类依据与推断来源。进程记录区分已观察到的自然退出码或信号、是否请求终止、是否实际发送终止信号、原因和回收后的 returncode。超时清理得到的 −9 不会被填为原始信号。CLI 版本、模型、推理强度、调用号、输入与 schema 指纹和原计时、会话散列用于关联。
- **数据边界。** 生成输出在内存中限制为 1 MiB，stderr 仅保留最后 16 KiB，在有限片段上提取证据。摘要只使用已知短语、状态和允许的错误码，最长 80 字符，不保存未识别原文。无凭据、账号、URL 查询串、个人路径、原始事件流或隐藏推理正文。保留原来的项目、会话和历史隔离、只读策略、禁工具约束与独立临时目录。没有更改模型策略或引擎协议。

## 3. 本轮独立请求

`scripts/ai/diagnose_codex.py` 先校验原文件哈希和独立轨迹读取器，再按 196、195 顺序将历史 `instructions`、两个换行及原始 `prompt` 送给后端。历史动作表仅在本地解码核对，模型收到的是原 prompt 中的完整紧凑动作表。未注入旧答案、评分或报告。第 196 条本次成功，历史原因仍不明，因此使用相邻成功输入作一次对照。两次请求都没有出现需再修复并进行第三次验证的问题。

沿用 `gpt-6.2-sol`、推理强度 `low`、ChatGPT 登录、plan 关闭、`adventure-spatial-v4`、`lawn-layers-v2`、`pool-hard-rules-v1`、`pool-hard-layers-v1`。CLI 最低数字核心仍为 0.177.0。一次本地预检通过，约 0.036 秒。每次上限为 90 秒与阶段剩余时间较小者，含预检的阶段计时约 11.063 / 300 秒。两次会话散列互不相同，均与原两条会话不同。

| 来源 | 结果，仅解码 | 首事件 / 响应 / turn 完成 / 退出（秒） | 总耗时（秒） | 已报告输入 / 输出 tokens |
|---|---|---|---:|---:|
| 196 | choice 97，槽 6，在零基 (4,3) 升级冰西瓜，100 ticks | 0.083 / 6.360 / 6.360 / 6.791 | 6.793 | 13,671 / 79 |
| 195 | choice 145，收取一枚阳光，100 ticks | 0.060 / 3.455 / 3.456 / 4.232 | 4.234 | 13,692 / 53 |

两次均观测到 thread.started、turn.started、item.completed、turn.completed。都未见 error 或 turn.failed，原始退出码均为 0，包装层没有发出终止请求。stderr 均有未识别内容，原文未保留。生成时该字段的分类器回退名为 `cli_error`，其依据和来源均为 unknown，顶层 error 为 null。离线检查后将这类未识别 stderr 的类别改为 `unknown`，避免把普通诊断误读为失败，未修改实测记录或重新生成。

本轮两次 CLI 报告输入共 27,363、输出共 132 tokens，缓存输入均为 0，推理输出分别为 57、31（输出子项）。未报告 total_tokens。原第 196 次的 usage 仍未知，不能用本轮数据填补。两次成功只说明这两个请求在复测当时可用，不能推断长期稳定性或原局可恢复。

### 指纹与离线复核

输入对象与重建 schema 的 SHA-256 使用键排序、紧凑分隔符的 JSON，与项目历史快照口径一致。原始 stdin 字节与合法表的独立散列另在本机日志中。

| 原调用 | input SHA-256 | schema SHA-256 |
|---|---|---|
| 196 | `7e5b0cf443c3294d7168aab63c4eba45ebf7e5ee15df6a51da7c5041239a6906` | `e84ae83ab01e8eec01109d0e9a35cfb8ca9f222050a0f327739e2e6e46569dde` |
| 195 | `5bfccf7854c53d162d2998f59821393139a6e48b8fc27a666d1bff628ec11575` | `b73d56e2a0d609be14e23e95e374396f65607853ffc3e991312f0830d2771a21` |

以下从仓库根目录执行，均不启动游戏、不发真实请求。前两条需要本机源轨迹。独立诊断日志位于忽略目录 `logs/task018b/diagnostics.jsonl`，使用 `backend_diagnostic` 类型，缺少完整原输入时停止。

```sh
python3 -B scripts/ai/read_trajectory.py logs/task018/game.jsonl
python3 -B scripts/ai/diagnose_codex.py
(cd scripts/ai && python3 -B -m unittest test_codex_diagnostics test_codex_cli test_codex_pool test_shovel test_loadout test_llm_agent)
```

53 项离线测试通过。合成事件与本地假进程覆盖结构化拒绝、权限来源、裸数字、脱敏、自然退出与信号、超时强制回收、重连后成功、终结失败、违规工具、严格校验和 Agent 到 JSONL 的失败传播。另用真实历史文件核对两份旧轨迹。实际执行的联网入口为 `python3 -B scripts/ai/diagnose_codex.py --live`，仅在独占创建新诊断文件后才会请求模型。此次已执行完毕，保留该文件，不追加调用。

**后续决策。** 当前没有明确的外部阻断证据，无需用户进行账户操作。下一次独立安排的困难局若再出现故障，优先核对结构化证据、事件顺序、退出与清理状态，再决定是否需要账户、网络或客户端处理。本任务不启动该局。
