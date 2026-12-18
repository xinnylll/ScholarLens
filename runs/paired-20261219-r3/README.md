# 六题复测与失败定位

[公开数据与原始题目](../../tests/paired.json) · [固定规则](../../docs/plan/paired.md) · [复测计划](../../docs/plan/paired-post-fix.md) · [上一轮](../paired-20261219-r2/) · [本次评分表](report.json) · [校验清单](manifest.json)

**多智能体从 4/6 到 5/6，单次直出保持 5/6。** 本轮各有一道不同的失败题。

同一组题，两边各跑一次。沿用 168hours 返回的 `gpt-6.2-sol` 标识、温度 0.15 和公开 OpenAlex 快照。模型端未固定随机种子。2026 年 12 月 19 日在提交 `5e16900` 上串行运行，奇数题先跑单次直出，偶数题先跑多智能体。每题都从空会话开始。两轮直出请求的六份正文哈希逐题相同。未把旧记录、参考答案、评测 SQL 或私人文件交给模型。

## 逐题对照

每个结果都链接到对应的原始运行目录。通过需要交付图表、计数全部正确、行和通道绑定正确，且三个视口均满足悬停、点击和键盘选择要求。要求澄清、没有交付和执行出错都计失败。

| 题目 | 上轮直出 | 上轮多智能体 | 本轮直出 | 本轮多智能体 |
|---|---|---|---|---|
| 1. 各年单人署名论文 | [通过](../paired-20261219-r2/solo/direct/) | [通过](../paired-20261219-r2/solo/harness/) | [通过](solo/direct/) | [请求澄清](solo/harness/) |
| 2. 合并两年后的前八个主主题 | [循环检查拒绝](../paired-20261219-r2/topics/direct/) | [通过](../paired-20261219-r2/topics/harness/) | [通过](topics/direct/) | [通过](topics/harness/) |
| 3. 各国家或地区参与的论文 | [通过](../paired-20261219-r2/countries/direct/) | [通过](../paired-20261219-r2/countries/harness/) | [SQL 函数被拒](countries/direct/) | [通过](countries/harness/) |
| 4. 2024 年对合集内论文的引用 | [通过](../paired-20261219-r2/internal/direct/) | [规划字段类型错误](../paired-20261219-r2/internal/harness/) | [通过](internal/direct/) | [通过](internal/harness/) |
| 5. 参考文献长度分档 | [通过](../paired-20261219-r2/bibliography/direct/) | [依赖缺失](../paired-20261219-r2/bibliography/harness/) | [通过](bibliography/direct/) | [通过](bibliography/harness/) |
| 6. 作者活跃年份数 | [通过](../paired-20261219-r2/careers/direct/) | [通过](../paired-20261219-r2/careers/harness/) | [通过](careers/direct/) | [通过](careers/harness/) |

## 原来丢分在哪里

执行 `python -m tests.paired_diagnostics` 可核对上轮 12 份首版 SQL。它们都与独立读取快照得到的参考表一致。旧成绩仍按完整交付计算。

- **直出第 2 题**。静态检查拒绝了 [第 5 行的复合循环上界](../paired-20261219-r2/topics/direct/responses.json)。上界是两个数组长度的较小值。现有保守规则只接受简单数字或长度。图表未运行，计数正确也拿不到分。这条规则在复测中保留。
- **多智能体第 4 题**。[规划答复](../paired-20261219-r2/internal/harness/responses.json)给出键值对象，绘图中间表示要求字符串列表。[三次修复](../paired-20261219-r2/internal/harness/trace.json)重复检查同一份输入，未发出有效修改请求，绘图尚未开始。现已前移校验，符合条件时仅请求修正出错字段。
- **多智能体第 5 题**。[规划答复](../paired-20261219-r2/bibliography/harness/responses.json)未声明任何库，原程序第 20 行却调用了 `d3.select`。第一份补丁超长，后两次局部修改又遇到 `attr` 和 `selectAll` 错误。[三次修复](../paired-20261219-r2/bibliography/harness/receipts/)合计 22,563 个报告 token。离线只补上被遗漏的库后，同一个程序在三个视口都通过了。新机制允许规划角色确认缺失的本地依赖，再对原图复验。

## 本次变化

- **多智能体第 1 题**。[规划角色要求澄清](solo/harness/attempt.json) `team_size` 是否按署名原始条目计数。旧字典未交代这个口径。源码实际使用 `len(people)`。快照共有 12,428 条署名，其中 515 条缺少作者 ID。严格按一条原始署名统计得到 35 篇，只看一个可识别作者会得到 48 篇。这两种筛选的成员相差 15 篇。澄清保留为失败。
- **直出第 3 题**。[原 SQL](countries/direct/responses.json) 用 `CHAR()` 指定空白字符，在只读函数白名单处被拒。原记录显示 `DatabaseError`，通过在同一个只读执行器里重放该语句定位到函数权限。未放宽规则。
- **上次失败的两个多智能体试次**。[第 4 题](internal/harness/responses.json)初次就返回正确的列表，六个年份合计 2,395 对引用。[第 5 题](bibliography/harness/responses.json)初次即声明 D3，五档合计 2,601 篇。每题用了四次调用，均未触发补丁。修复工具的有效性另由离线故障回放验证。这两次新生成不能单独证明收益来自修复工具。

## 代价与限制

| 本次 | 交付通过 | 模型请求 | 报告 token | 六题耗时中位数 |
|---|---:|---:|---:|---:|
| 单次直出 | 5/6 | 6 | 14,695 | 23.35 秒 |
| 多智能体 | 5/6 | 21 | 94,224 | 62.49 秒 |

27 次请求都返回 HTTP 200，共报告 108,919 个 token。网关没有提供可核验的费用。多智能体每个成功试次使用四次请求，另一个试次只请求了一次澄清。耗时中位数包含失败。两边共同通过四题，各自另通过一题。多智能体的总 token 约为直出的 6.41 倍。

六道题都是指定输出格式的小规模计数任务，且本轮工程修改参考了上轮失败。直出只用一次请求，多智能体会看到中间表并可修改错误，两边的计算预算不同。样本量、模型波动和已知题目都限制结论。没有评估其他数据集上的通过率或阅读效率。

在已安装的项目环境运行 `python -m tests.paired_score --post-fix --browser`，会从原始压缩快照重算参考值，并再次执行已交付结果的查询与浏览器检查。`python -m unittest tests.test_paired_archive` 核对两轮请求及失败记录。这些命令不调用模型。
