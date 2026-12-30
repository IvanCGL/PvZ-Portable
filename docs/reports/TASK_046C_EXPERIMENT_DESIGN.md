# Task 046C · 分领域纵向复盘设计

基线 d13b470ea33a27c248fc18d4e1548e75e9cc0480。研究同一份完整事实交给三个独立会话分别纵向分析时，各自如何确定时期边界、解释长期影响和提出待验证经验。对照为 [B 的综合复盘](TASK_046B_EXPERIMENT_DESIGN.md)，A、B 均不重新生成。

## 提示变化

从 logs/task046b/input.txt 直接读取冻结字节。[V2](../ai/retrospective/METHODOLOGY_V2.md) 原文件保持不变。仅把其中从“逐期复盘”标题到“跨期联系与时间尺度”标题之前的内容替换为[通用扩展](../ai/retrospective/DOMAIN_REVIEW_V1.md)和一个空行，消除三领域同等优先要求。模板只替换一个占位符，实际替换文字如下。

- 经济与资源管理。关注资源的获取、分配、投入、消耗、储备、恢复、使用效率及其对长期决策能力的影响
- 阵型与长期结构。关注空间分配、功能配置、资产结构、相互依赖、结构风险、能力变化、调整空间及长期稳定性
- 操作与战术执行。关注行动选择、时机、顺序、调度、执行效率、局部应变、计划落实及其对长期结果的影响

时期数、关键事件、替代选择、结论与研究建议均由各会话自行决定。保留原始通用提问、战略和游戏 JSON、输出说明及单一 review 字符串。没有新增样例、知识、费用统计、事件标记、历史评价或其他会话回答。读取 B 输入时用 temporal_review.prepare 核验上游文件，不重建轨迹投影。

## 冻结和隔离

scripts/ai/domain_review.py 在 freeze 中为全部领域独占建档，以 batch.json 记录三份 manifest 指纹。send 先对三组所有文件重新逐字节校验，再独占创建 started.json，顺序提交内存中已核验的请求。单组异常不阻断后续组，整批禁止重复提交。沿用 retrospective.submit 和 pvz_ai.codex_cli，独立临时目录内只有输出协议，临时只读会话禁用工具、搜索、项目访问、历史持久化、记忆和用户配置。请求不含归档目录名和 manifest。后端收到原始回答即落盘并记录指纹。事实核查在三次调用结束后单独完成。

## 共同 SHA-256

材料按末行原始 JSON 计算。游戏事实按移除 initialStrategy 后原键序 compact 编码计算，战略按解码后的 UTF-8 文本计算。配置为不含输入哈希的 request 元数据。

- baseline `825f54978f6446f26cb470766395de6fd04caf8500a29b43162d2a6f11543269`
- base_method `a5e2af4ca8831817732b293655f8536b442db7852c2ade8e2f4e4e02dc299bc9`
- template `cf3402ffb82a1f0bd448abcf429eb5c18492d0d01c4e73425c29f9d9313e9584`
- materials `94624592dbf7af42dfc4d6057113119dbe8f3d9a951d33499e48cbb86643b7e7`
- gameplay `b8efb6701450d2e493be9562d49e282a0255cef14c0316f714e004cb77766c96`
- strategy `5664069143d7195a6cd3bd9d201ad46f9fb826dffa44d8f9625be2203d3df7f5`
- schema `14337715f764bf106ac9aa52156ed081dee25a1dc370b613ed7044265579a446`
- configuration `39f705742ec136254b00319324d81f91d85e521fe2a0fbcdc52b949c45b80f5a`

### economy

- methodology `1063f61d66fb0942b996b3cf4f35e048386e5600a250d0376d12c0c104544716`
- prompt `b1a1cd5e75fb7a5d26f67a01f3ea2319553dd729451ad1b1cbe9d46b373689fe`
- input `16c343bc834fb21d413452a72ea5d5aa34ef752392e887a5915d818d93f87ba0`
- manifest `d0f4d3163965073c183f436c010c8f616fa30ccab1280a151773a83b611bd822`

### formation

- methodology `018a93d794fcb2ab9f078eb79bf028953c48c66f5b7402be7fa30f1833b1e55d`
- prompt `ea35d3b19adb1aa4ed1ccac9c5f316ccacdbb010540f5c245aa3227dcef6cd84`
- input `8df52ca7d6524eb3837c74b2ed2b27af059db5bdc60d73b04df53eeb67686c9f`
- manifest `e6138507668d5ab16cacf5132797eb21fb1468d3d11740726735a4bb3b578221`

### operations

- methodology `00ce61490c4603b55b333c9023ccc28245af22029e75f3895477b933f4a344b5`
- prompt `76f4d6ee1e7cd39ed24f638f983b03daaa53ccccdabe91c33cc6d7903457fd55`
- input `cb4c4075f034b58dd50af4815478ac0af65afd5eb887dc1d8e4c61847562ffe8`
- manifest `79c05e4ba727f454260e40c3b05abe705f01a8afbce6c5b9a24dcf0c420924f0`
