# 组员 C · C104–C110 文本溯源与 D107 方法比较

对应 Issue #4 和 Draft PR #5。组员 C 出题，按 [分工](../../../team/README.md) 由 B 独立复核。主清单与统一评分入口由组长合并。此前对 D101–D103 的复核见 [记录](review.md)。

## B、C 协作约定

根据 PR #5 中 B 的反馈，两类题共用 [证据与空值约定](FORMAT.md)。出题时检查每组可接受的完整证据去重后均能放入全题的 `limit`。多组可替代证据分别检查。

| 题号 | 作答字段 | 评分分工 |
| --- | --- | --- |
| C101–C110 | `sources` 按 `paragraphs` 原编号给出论文版本列表。单句可独立编号。 | C 的 `provenance.py` 校验段落与论文配对、来源并集和完整证据组。 |
| B101–B105 | `fields` 逐字段关联来源、数值、单位及证据。 | B 负责 `integration.py`，逐字段校验证据归属、单位和数值。 |

建议 B 将 `tolerance` 作为私有答案中的判分参数。即使作答中包含同名值，也不能据此放宽容差。字段级证据可引用顶层数组中的同一证据串，多字段复用只占一个名额。字段结构由 B 维护。

B 的批次文件就绪后，可用 `python -X utf8 -m scholarcheck.provenance real/batches/B/examples/reference.json --batch real/batches/B` 检查混合批次。该命令只统计溯源题，不验证整合题。

## 复现

先按 [真实集说明](../../README.md) 重建并校验语料。运行以下命令。

```sh
python -X utf8 -m scholarcheck.provenance real/batches/C/examples/reference.json
python -X utf8 -m scholarcheck.provenance real/batches/C/examples/wrong.json
python -X utf8 -m unittest discover -s tests -v
```

前两条命令仅统计 7 道溯源题。完整测试中的 `MemberCBatchTests` 另用现有 `scholarcheck.evaluation.score` 检查 D107 的论文、四轴与证据。D107 作答遵循 [真实题协议](../../FORMAT.md) 的 `idea` 格式。

| 样例 | 溯源严格通过 | 配对正确 / 预测 / 目标 | 微平均 P / R / F1 | 误报负段 / 负段 | D107 正确轴数 | D107 严格通过 |
| --- | --- | --- | --- | --- | --- | --- |
| `reference.json` | 7/7 | 14 / 14 / 14 | 1 / 1 / 1 | 0/5 | 4/4 | 是 |
| `wrong.json` | 0/7 | 9 / 16 / 14 | 0.5625 / 0.6429 / 0.6000 | 4/5 | 3/4 | 否 |

只向作答方提供公开题目、作答协议和固定版本语料。下文、`gold/` 和 `examples/` 供内部验收使用。

## 构造与验收

从固定版本论文中选取能区分相近研究的操作、对照或实验条件，再用中文改写、调整顺序或拼接。负段独立编写，沿用领域词汇并改变具体规则。判定范围限于题干指定的 24 篇论文及页段，不据此推断学术不端。精确块号与判定理由见 [私有答案](gold/keys.json)。

| 题号 | 取材与构造 | 错误样例的设计 |
| --- | --- | --- |
| C104 | 将 [QLoRA](https://arxiv.org/abs/2305.14314v1) 的显存管理与[软提示](https://arxiv.org/abs/2104.08691v2)的规模消融拼接，另写租户淘汰策略。 | 将 QLoRA 移到负段，证据不变。 |
| C105 | 颠倒 [BERT 第 4 页](https://arxiv.org/pdf/1810.04805v2#page=4)的讲述次序，分写句对标签与掩码比例。 | 两段论文均正确，漏交句对采样块。 |
| C106 | 拼接 [DPR](https://arxiv.org/abs/2004.04906v3) 的检索增益和 [RAG](https://arxiv.org/abs/2005.11401v4) 的两种生成方式，另述 [FiD](https://arxiv.org/abs/2007.01282v2) 的段数实验，加入回放规则。 | 漏掉第一段的 RAG 及其证据。 |
| C107 | 拆开 [CLIP](https://arxiv.org/abs/2103.00020v1) 摘要的预训练方法和迁移结果，在中间插入独立标注规则。 | 把共用的论文也分配给中间句。 |
| C108 | 借用工具调用和反馈词汇，自拟超时处理与工单排班。两段均无来源，完整空证据组为 `[[]]`。 | 为两段各填一篇主题相近的论文。 |
| C109 | 将 [Toolformer](https://arxiv.org/abs/2302.04761v1) 和 [Reflexion](https://arxiv.org/abs/2303.11366v4) 的机制并列，再单列后者的代码实验。 | 把实验归给前者，论文并集不变。 |
| C110 | 区分 [Self-Consistency 首页](https://arxiv.org/pdf/2203.11171v4#page=1)的终局汇总与 [Tree of Thoughts](https://arxiv.org/abs/2305.10601v2) 的过程搜索。前者摘要或引言均可与后者摘要组成完整证据组。 | 交换两段的来源，保留正确证据。 |
| D107 | 将 [Swin](https://arxiv.org/abs/2103.14030v2) 的局部注意力与移窗操作迁至工业振动序列，限定四轴比较范围。 | 仅将机制误判为不同。 |

按清单核对全部 24 份 PDF 的版本戳和 SHA-256。用 `pdftotext 26.12.0` 重建的语料哈希与清单一致，含替代证据在内的 14 个不同标准块均与快照一致。真实基线轨迹和修订复测待题库锁定后补充。

## 评分与集成

- `scholarcheck.provenance.score(task, gold, pred, corpus)` 接收单题。`gold.sources` 与作答同形，`sets` 中每组须覆盖该题全部目标论文。组内证据必须全部命中，多组任选其一。`evidence_ok` 要求证据所属论文集合、预测来源并集、目标论文集合三者相等。纯负例用 `[[]]`，只接受空证据。配对得分独立计算，C105 漏交一个块时 F1 仍为 1，严格判定失败。
- `evaluate(corpus, predictions, root)` 只统计批次内的 `provenance` 题。命令行可用 `--batch` 指向其他批次。按题号、段落和论文版本累计配对数再算微平均，分母为零时 P、R、F1 记零。纯负例答对仍严格通过。
- 误报率按负段统计。一个无来源段落被赋予任意数量的来源只计一次误报。没有可评的负段时返回 `null`。漏答或格式无效计入 `invalid`，保留目标对数，严格失败，不作为已判定负段。显式填写空数组属于有效预测。
- 合并入口应在原有的非空证据组校验前分派溯源题，以保留纯负例。未知题号与重复 JSON 键拒收。
