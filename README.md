# ScholarCheck-Bench

[团队分工](team/README.md) · [真实论文集与重建步骤](real/README.md) · [统一题库 50 题](real/tasks/public.json)

新克隆请先执行 `sh real/download.sh` 和 `python3 -m scholarcheck.pdfbuild` 重建真实语料，再运行完整测试。只做模拟练习可跳过下载，使用 `python3 -m unittest discover -s tests -p test_framework.py`。

## 正式题库

在根目录运行。发布给被测 Agent 的材料仅限 runs/real-agent.zip。参考答案回放验证评分器，正式成绩须另行采集。

```sh
python3 -m scholarcheck.real export
python3 -m scholarcheck.real evaluate real/examples/reference.json
python3 -m unittest discover -s tests
```

[集中审核记录](team/PR-review.md) · [作答协议](real/FORMAT.md)

## 模拟练习

离线科研辅助评测原型。Python 3.10+，仅标准库。示例的 3 篇微型文献和 6 道任务均为自编模拟材料，不代表真实论文或课程模型成绩。

## 快速运行

在本目录执行，若通过不保留空目录的方式复制项目，请先 mkdir -p runs。

```sh
python3 -m scholarcheck search "工单分类 低秩增量" -k 2
python3 -m scholarcheck read P01.v1
python3 -m scholarcheck.baseline > runs/rules.json
python3 -m scholarcheck evaluate runs/rules.json > runs/report.json
python3 -m unittest discover -s tests -v
python3 -m scholarcheck.export
```

最后一条命令生成 runs/agent.zip。只向隔离环境中的待测 Agent 提供该包，不能授予项目根目录访问权。取回按 [协议](FORMAT.md) 生成的 JSON 后运行 python3 -m scholarcheck evaluate runs/answers.json。命令输出每题结果和汇总。课程 Agent 接口、预算和轨迹记录尚待配置。

## 三个模块

- scholarcheck/corpus.py 按版本保存文献；用 DOI、arXiv、标题建立候选别名表，保留不同来源。检索按英文词和中文双字切分，段落 BM25 取每篇最高分。search 可加 --cutoff 2024-02-01。无跨语言模型，中文检索英文资料需要翻译关键词。评测默认使用完整快照。
- scholarcheck/baseline.py 用结构化字段演示四维比较和指标核查。方法标签完全相同为 match，竖线分隔的特征有交集为 partial。按匹配 2 分、部分 1 分选择候选。核查支持终值、百分点和相对变化，缺字段或分母为零时给出证据不足。它不解析任意自然语言，也不判断全球首次创新。规则基线使用人工整理的特征、查询和指标，导出包已排除这些辅助字段，结果不可与纯文本 Agent 直接比较。
- scholarcheck/evaluation.py 按任务表逐题评分。检索要求首位正确、覆盖目标集，报告 Recall@题目K 和 MRR。Idea 核查要求论文正确且四维全对，另报轴准确率。引用核查报告固定三类宏 F1，缺失类别按零计。严格通过还要求覆盖一组完整证据，且证据属于所选论文。诊断指标与严格通过分开。漏答计失败，未知题号或重复 JSON 键拒收。

## 添加任务

1. 在 corpus/papers.jsonl 添加版本化 ID、ISO 日期、标题及 spans。保存文献来源和再分发许可。正文变更时更新版本。若需运行结构化对照组，按现有字段补充 features、method_refs、metrics 等标注。
2. 在 tasks/public.json 添加题号、类型、要求及证据上限。该文件含规则基线辅助字段，实际对外只发导出包。
3. 在 gold/keys.json 配置目标及 sets，每组内部全部满足，组间任选。当前每题要求单篇证据。另一个成员审核后在 examples/reference.json 增加合理答案。
4. 补充困难负例和测试，更新示例题量断言。正式评测前锁定快照、配置、日志和评分版本。

[第三方代码与许可证](THIRD_PARTY_NOTICES.md)

## 真实论文集（独立于上述模拟练习）

查看 [50 道真实任务与复现步骤](real/README.md) 和 [论文目录](real/catalog.md)。使用 python3 -m scholarcheck.real 入口。首次从不含全文的副本运行，先按真实集说明重建输入再运行完整测试。
