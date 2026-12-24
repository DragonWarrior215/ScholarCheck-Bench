# 组员 B · 多文献整合评分器与样题

对应 #?。按 [合并顺序](../../../team/README.md) 先提交 B101，供 [溯源格式](../../../real/batches/C/FORMAT.md) 对齐后，再扩充 B102–B105 和 C101–C103。主清单与统一评分入口由组长合并。

## 复现

先按 [真实集说明](../../README.md) 重建并校验语料。运行以下命令。

```sh
python -X utf8 -m scholarcheck.integration real/batches/B/examples/reference.json
python -X utf8 -m scholarcheck.integration real/batches/B/examples/wrong.json
python -X utf8 -m unittest discover -s tests -v
```

只向作答方提供公开题目、作答协议和固定版本语料。下文、`gold/` 和 `examples/` 供内部验收使用。

## 构造与验收

B101 比较 LoRA（2106.09685v2）与 QLoRA（2305.14314v1）的微调开销结论，逐字段抽取来源、单位、
数值和证据。f1、f2 同出 LoRA 摘要一句话（证据跨字段复用只计一条），f3 取 QLoRA 单卡 48GB 的
最大模型规模，f4 是跨骨干不可比的负字段（QLoRA 未在 GPT-3 175B 上报告显存节省倍数）。证据与
判定依据见 [私有答案](gold/keys.json)。

| B101 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 4 / 4 / 4 | 1 / 1 / 1 | 0 / 1 | 是 |
| 把 f2 单位写成 GB、f4 误报 3 倍 | 2 / 4 / 4 | 0.5 / 0.5 / 0.5 | 1 / 1 | 否 |

以上为样题回归结果。真实基线轨迹和修订复测待题库锁定后补充。

## 评分与集成

- `scholarcheck.integration.score(task, gold, pred, corpus)` 接收单题。`gold.fields` 与作答同形并附
  `tolerance` 与可接受证据组 `sets`。逐字段校验 `sources` 集合、`unit` 精确、`value` 落在容差内、
  证据命中任一可接受组。负字段用 `sources: []`、`value: null`、`unit: null`。作答不提交容差。
- 字段证据的论文集合必须等于该字段 `sources`；顶层 `evidence` 必须等于各字段证据去重并集且不超过
  全题 `limit`。缺字段、多出未知字段、证据错配按无效处理。同一证据可跨字段复用只计一条。
- `evaluate(corpus, predictions, root)` 只统计批次内的 `fields` 题。按题目与字段累计正确数再算微
  平均，分母为零时 P、R、F1 记零。漏答或格式无效计入 `invalid`，严格失败。合并入口应在原有
  非空证据组校验前分派 `fields` 题，以保留纯负例。未知题号与重复 JSON 键拒收。
