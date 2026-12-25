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
数值和证据，重点不是复述摘要原话：f1 要抽两个吞吐数字再相减（原文未给差值）；f2 是单位陷阱
（参数预算 18M vs 存储量 35MB）；f3 需在容差内接受 0.373 或约 0.37 两个证据组；f4 是隐藏门槛的
不可比负字段（QLoRA 未在 GPT-3 175B 上报告参数占比，0.01% 与 0.2% 都是诱饵）。证据与判定依据
见 [私有答案](gold/keys.json)。

| B101 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 4 / 4 / 4 | 1 / 1 / 1 | 0 / 1 | 是 |
| 吞吐没减、预算写成 35MB、f4 误报 0.01% | 1 / 4 / 4 | 0.25 / 0.25 / 0.25 | 1 / 1 | 否 |

B102 取检索增强族（DPR 2004.04906v3 / REALM 2002.08909v1 / RAG 2005.11401v4），做多约束
与跨论文联合：f1 须在同一句分辨 k=10（40.8）与 k=50（41.5）；f2 是 5 vs 20 的检索量筛选；
f3 是跨论文联合字段，须同时引 DPR 与 REALM 才能算 100/5=20（缺一篇即 sources_ok 为否）；
f4 取 RAG 答案不在检索里的 11.8%（0% 为诱饵）；f5 为不可比负字段（REALM 未评测 TriviaQA）。

| B102 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 5 / 5 / 5 | 1 / 1 / 1 | 0 / 1 | 是 |
| k 取 41.5、检索量取 20、联合字段漏 REALM、f5 误报 4% | 1 / 5 / 5 | 0.2 / 0.2 / 0.2 | 1 / 1 | 否 |

B103 取推理策略族（Self-Consistency 2203.11171v4 / Zero-shot-CoT 2205.11916v4 / ToT
2305.10601v2 / ReAct 2210.03629v3）：多个字段需从摘要两个准确率相减（30.3、70），f4 是跨论文
联合字段（30.3-17.9=12.4，需同时引两篇），f5 为不可比负字段（ReAct 未评 GSM8K）。

| B103 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 5 / 5 / 5 | 1 / 1 / 1 | 0 / 1 | 是 |
| 单位写成倍、直接报 40.7、f5 误报 34 | 1 / 5 / 5 | 0.2 / 0.2 / 0.2 | 1 / 1 | 否 |

B104 取 agent 族（ReAct 2210.03629v3 / Reflexion 2303.11366v4 / Toolformer 2302.04761v1）：
f1、f2 同出 ReAct 摘要（证据复用），f3 为 Reflexion pass@1 91%（容差内接受 80/80.1 两种基线），
f4 是跨论文联合求和（34+(91-80)=45），f5 为不可比负字段（Toolformer 未报告 HumanEval）。

| B104 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 5 / 5 / 5 | 1 / 1 / 1 | 0 / 1 | 是 |
| 单位写成倍、求和算成 44、f5 误报 34 | 2 / 5 / 5 | 0.4 / 0.4 / 0.4 | 1 / 1 | 否 |

B105 取 PEFT 族（Prefix-Tuning 2101.00190v1 / AdaLoRA 2303.10512v2 / Prompt Tuning
2104.08691v2）：f1 为 4.1 BLEU，f2 为 XSUM 全量微调 ROUGE-L 37.25，f3 需由 37.25-35.05=2.2
得出，f4 为 AdaLoRA 在 RTE 的 1.8 百分点提升，f5 为不可比负字段（Prompt Tuning 未评测 XSUM）。

| B105 作答 | 字段正确 / 预测 / 目标 | P / R / F1 | 误报负段 / 负段 | 严格通过 |
| --- | --- | --- | --- | --- |
| 参考作答 | 5 / 5 / 5 | 1 / 1 / 1 | 0 / 1 | 是 |
| 差距算成 1.0、RTE 单位写成 %、f5 误报 0.01 | 2 / 5 / 5 | 0.4 / 0.4 / 0.4 | 1 / 1 | 否 |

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

## C101–C103 文本溯源题

C101–C103 为 `provenance` 题型，按 [溯源作答格式](FORMAT.md) 的 `sources` 格式作答，由组员 C 维护
的 `scholarcheck.provenance` 评分（本批临时取 `origin/work/C` 的模块验证，不纳入本分支）。
C101 拼接 BERT 与 RoBERTa 摘要、C102 拼接 ViT 与 DeiT、C103 拼接 Transformer 与 T5，各配一个
无来源负段。

| 作答 | 严格通过 | 配对正确/目标 | 误报负段 |
| --- | --- | --- | --- |
| 参考作答 | 3 / 3 | 6 / 6 | 0 |
| 错例（挪来源、漏一篇、证据不全） | 0 / 3 | 4 / 6 | 1 |

## 正式基线（codex + deepseek-flash, effort low）

环境：`codex-cli 0.180.0`，`~/.codex/config.toml` 配 `model=deepseek-flash`、官方源
`https://api.deepseek.com/v1`、`wire_api=responses`、`model_reasoning_effort=low`。评测在隔离目录
（只含 FORMAT.md、tasks/public.json、papers.jsonl、manifest.json、catalog.md）内运行：

```sh
codex exec --json --skip-git-repo-check --sandbox read-only -C /tmp/b-eval - < prompt.txt
```

轨迹保存在 `runs/codex-<题号>.jsonl`（含每步命令与最终答案）。结果：

| 题号 | 类型 | 通过 | 正确/目标 | 误报 |
| --- | --- | --- | --- | --- |
| B101 | fields | 是 | 4/4 | 0 |
| B102 | fields | 是 | 5/5 | 0 |
| B103 | fields | 是 | 5/5 | 0 |
| B104 | fields | 是 | 5/5 | 0 |
| B105 | fields | 是 | 5/5 | 0 |
| C101 | provenance | 是 | 2/2 | 0 |
| C102 | provenance | 是 | 2/2 | 0 |
| C103 | provenance | 是 | 2/2 | 0 |

8 题全部满分；轨迹内所有命令均在隔离目录内（无答案文件访问）。该基线未区分题目难度，后续需结合
轨迹分析题目有效性与修订方向。
