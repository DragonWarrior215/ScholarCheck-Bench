# 组员 C · C104–C110 文本溯源与 D107 方法比较

对应 Issue #4、Draft PR #5。组员 C 负责本批八题和溯源评分器，按[分工](../../../team/README.md)由 B 独立复核。C 对 D101–D103 和 D108–D115 的复核见[复核记录](review.md)。本文、复核记录、`gold/` 和 `examples/` 只供内部验收。作答方只需要[公开题目](tasks/public.json)、[批次协议](FORMAT.md)、[真实题协议](../../FORMAT.md)、固定版本清单与语料。

## 复现

按[真实集说明](../../README.md)准备快照。在项目根目录运行以下命令。

```sh
python -X utf8 -m scholarcheck.provenance real/batches/C/examples/reference.json
python -X utf8 -m scholarcheck.provenance real/batches/C/examples/wrong.json
python -X utf8 -m unittest discover -s tests -p test_provenance.py -v
python -X utf8 -m unittest discover -s tests -v
```

前两条仅统计七道溯源题。`MemberCBatchTests` 另调用 `scholarcheck.evaluation.score` 验收 D107，逐组检查八题的完整证据及逐块删除后的结果。以下两份样例都覆盖全部五个负段，均无格式错误。

| 样例 | 溯源严格通过 | 证据通过 | 正确 / 预测 / 目标配对 | 微平均 P / R / F1 | 误报负段 / 负段 | D107 正确轴数 | D107 严格通过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `reference.json` | 7/7 | 7/7 | 14 / 14 / 14 | 1 / 1 / 1 | 0/5 | 4/4 | 是 |
| `wrong.json` | 0/7 | 4/7 | 9 / 16 / 14 | 0.5625 / 0.6429 / 0.6000 | 4/5 | 3/4 | 否 |

## 构造与修订

从指定版本选取能独立支撑完整陈述的文本块，重排条件、翻译改写、跨文拼接。五个负段使用相近的研究问题和词汇，另设干预、对照或决策规则。正负段均使用中文学术表述，去掉模型缩写、英文标签、排班等生活场景线索。七题统一作答说明和三块上限，保留范围差异。两类段落均有单句和双句，三个段位均出现过正负两类。无来源仅表示限定范围内缺少相应陈述。

| 题号 | 取材及辨别依据 | 故意错误的作答 |
| --- | --- | --- |
| C104 | 摘要中 QLoRA 的量化常数再量化与 Prompt Tuning 的跨域和集成效果。负段改为以残差初始化并打乱基底。 | 将 QLoRA 移到负段，保留证据。 |
| C105 | BERT 第 4 页的句对采样与输入表示。区分直接后继与 RoBERTa 复述的文档片段关系。 | 保留两段归属，漏交采样块。 |
| C106 | 第 4 页中 DPR 的语料清洗与标题、RAG 的冻结范围、FiD 的检索与解码设置。负段引入标题聚类抽样。 | 漏掉 RAG 的来源和证据。 |
| C107 | CLIP 第 4 页同一块分别支持批内损失及投影比较。负段按人工复核的近义比例降低惩罚。 | 把共用论文也分给第三句。 |
| C108 | 在工具选择与行动评估中引入替代返回值对照、步骤配对训练。两段均无来源。 | 分别误归 Toolformer 和 Reflexion。 |
| C109 | 第 4 页的轨迹评估、工具解码与失败复盘。Reflexion 的两个块须同时命中。 | 第一段错归 Toolformer，论文并集不变。 |
| C110 | Self-Consistency 的同模型抽样消融可引第 8 或 16 页。Tree of Thoughts 第 4 页对比单独评估与比较投票。 | 调换两段来源，保留完整证据。 |
| D107 | 将 Swin 第 5 页的循环移位与掩码批处理迁至振动分析，同时核对该页实验总览。 | 仅将机制误判为不同。 |

逐题依据见[私有答案](gold/keys.json)。本批 16 个不同标准块与首批 18 题及 D108–D115（`b4639fe`）的标准块均无交集。相同论文仍可用于不同考点。修订前的预测和轨迹不能直接用于新版。需在合并时复核后续批次，题库锁定后另做真实基线和轨迹分析。

## 评分口径

- `score(task, gold, pred, corpus)` 先校验题目与私有答案。段落须有有效编号和非空文本，`limit` 为非负整数。每个 `sets` 组去重前即须合法、无重复且不超限，所属论文恰为全部目标论文。拒绝重复组、被更小组完全覆盖的冗余组。纯负例用 `[[]]`。
- `evidence_ok` 要求证据、预测来源并集、目标论文三者的论文集合相等，至少包含一组完整证据，且每个块都属于该题某个可接受组。纯负例只接受空来源和空证据。证据按全题核验，不推断逐段绑定。配对错位可单独导致严格失败，漏引有效块也可能在 F1 满分时严格失败。未标注的等价块需经复核补入。
- `evaluate(corpus, predictions, root)` 按题号、段号、论文版本累计配对后算微平均，分母为零时 P、R、F1 记零。纯负例空答正确时严格通过。批次返回 `total`、`passed`、`invalid`、`valid_rate`、`evidence_passed` 和逐题结果。漏答计入无效题，保留全部目标配对数。
- 格式无效时不给正确配对分。已知段的来源数组中仍可辨认的非空论文字符串按段去重，计入预测数，即使该版本未知。负段有此类声明就计一次误报。破坏证据格式不能抹去误报。其余无效或漏答的负段不记为正确拒绝。
- `negatives` 统计有效题中的负段和无效题中已观察到误报的负段。`false_positive_rate` 为 `false_alarms / negatives`。`total_negatives` 为全部标准负段数。`negative_coverage` 为 `negatives / total_negatives`。`negative_failure_rate` 为 `(false_alarms + total_negatives - negatives) / total_negatives`。上述三个比率的分母为零时返回 `null`。应同时报告严格通过、有效率与负段指标。仅漏答 C108 时配对 F1 仍为 1，实际误报率为 0，但覆盖率仅为 3/5，负段失败率为 2/5。

## 团队集成

`--batch` 指定含 `tasks/public.json` 与 `gold/keys.json` 的目录。检查题号、题型、清单一致性和重复 JSON 键，只对 `provenance` 评分。识别并跳过 `retrieval`、`idea`、`citation`、B 协议中的 `fields` 及早期的 `integration` 标记。B 的字段级来源、单位、容差和证据由 B 的模块负责。

当前公共入口只分派三种原有题型，通用校验会拒绝 C108 的空证据组。合并时须在该校验前分派新题型，保留漏答的统计，更新导出协议和固定题数测试。当前公共导出不含本批题目。
