# 组员 C · 首道样题与评分器

对应 #4。按 [合并顺序](../../../team/README.md) 先提交 C104，供 B 独立复核。后续题号为 C105–C110 和 D107。主清单与统一评分入口由组长合并。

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

只向作答方提供公开题目、作答协议和固定版本语料。下文、`gold/` 和 `examples/` 供内部验收使用。

## 构造与验收

先从两篇英文摘要各选一组可辨识的事实，再用中文重组到同一段。第二段独立编写，保留相似术语，引入摘要中没有的租户淘汰条件。证据与判定依据见 [私有答案](gold/keys.json)。负例只表示在题目限定范围内没有足够的对应内容。

| C104 作答 | 配对正确数 / 预测数 / 目标数 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 2 / 2 / 2 | 1 / 1 / 1 | 0 / 1 | 是 |
| 保留证据，把一个来源移到第二段 | 1 / 2 / 2 | 0.5 / 0.5 / 0.5 | 1 / 1 | 否 |

以上为样例回归结果。真实基线轨迹和修订复测待题库锁定后补充。

## 评分与集成

- `scholarcheck.provenance.score(task, gold, pred, corpus)` 接收单题。`gold.sources` 与作答同形，`sets` 中每组须覆盖该题全部目标论文。纯负例用 `[[]]`。组内证据必须全部命中，多组任选其一。证据所属论文集合还必须等于预测来源的并集。
- `evaluate(corpus, predictions, root)` 只统计批次内的 `provenance` 题。命令行可用 `--batch` 指向其他批次。按题号、段落和论文版本累计配对数再算微平均，分母为零时 P、R、F1 记零。纯负例答对仍严格通过。
- 误报率按负段统计。一个无来源段落被赋予任意数量的来源只计一次误报。没有可评的负段时返回 `null`。漏答或格式无效计入 `invalid`，保留目标对数，严格失败，不作为已判定负段。显式填写空数组属于有效预测。
- 合并入口应在原有的非空证据组校验前分派溯源题，以保留纯负例。未知题号与重复 JSON 键拒收。
