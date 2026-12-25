# 科研辅助评测统一版 · 50 道真实论文题

[24 篇来源](catalog.md) · [公开任务](tasks/public.json) · [作答协议](FORMAT.md) · [内部证据复核表](review.md) · [标准答案](gold/keys.json)

## 作业三对照

按根目录作业文档第 5.1 至 5.4 节，推荐 5–7 人，原则上每人 7–10 题。现有 10 道检索、5 道多文献整合、10 道文本溯源、15 道想法比较、10 道引用核查。主清单含首批 18 题与四个批次各 8 题。batches 保留分组测试材料，不重复计分。

- 每题有中文指令、固定版本英文输入、可验证答案、证据和评分逻辑。证据精确匹配会遗漏未标注的等价段落，正式使用前应集中复核四维标签与可接受证据。题目只考查指定范围内的重合与支持程度。
- 最终全部 50 题均需检查有效性和验收条件，按课程通知的 Agent、模型版本及指定替代配置开展真实基线测试。保留工具权限、预算、原始输出、轨迹和修订复测记录。参考答案自测不能代替基线。报告建议分析至少 3 个代表案例，论文式 PDF 章节可调整。
- 组号_作业三 需含完整题目、资源、标准答案或验收条件、评测脚本、真实结果、轨迹、贡献记录及报告。建议附 README。当前未生成正式提交包。论文文件和解析文本供本地研究，向外分发前逐篇核实许可，可用版本清单和下载脚本重建。

## 从 ScholarCheck-Bench 目录运行

已有快照可直接检索。重建需要 Python 3.10+、Poppler（本次 pdftotext 26.12.0）、curl 和 shasum。运行 sh real/download.sh 按指定版本下载或验证现有 PDF，再运行 python3 -m scholarcheck.pdfbuild。不同解析器可能产生不同分块，快照哈希不一致时停止覆盖。请在独立副本升级并重标证据。

```sh
python3 -m scholarcheck.real search "asynchronous index refresh" -k 3
python3 -m scholarcheck.real search "stale" --paper 2002.08909v1
python3 -m scholarcheck.real locate 2002.08909v1:p004b011
python3 -m scholarcheck.real export
python3 -m scholarcheck.real evaluate real/examples/reference.json
python3 -m unittest discover -s tests
```

全库 BM25 每篇返回最高分块，文内查询要求所有关键词均在块内。locate 返回文本、页码和本地及在线页链接。只向隔离的待测环境提供 runs/real-agent.zip，换用真实回答路径评分。评分按 50 题全清单，漏答不通过。每道检索题仅标一个目标，Recall@3 和 MRR 单独计，严格通过还需排名第一和正确证据。想法比较检查论文、四维与证据，引用核查检查三分类与证据。轴准确率、宏 F1 不含证据条件。

解析范围为带 arXiv 首页版本戳的文本 PDF。按物理页分割，空行分块，过长块按长度切分，未进行 OCR 或表格结构恢复。双栏、连字符、数学公式可能失真。ViT 2010.11929v2 有 xref 重建警告，已核对总页数并抽查第 3 页渲染，本版 C102 和 D111 使用该文摘要。只抽查了部分渲染页，未逐页人工校对。

## 分项评测

report 的 by_type 列出五类题目的总数、严格通过数和漏答数。fields 同时计算字段级 F1，provenance 计算段落与论文配对 F1、负例覆盖率和误报率。单项分数不能代替整题通过。若单独检查某个混合批次，请使用 evaluation.evaluate(db, predictions, batch_path)。integration 和 provenance 模块的独立入口只评本题型。

请在独立上下文中运行每道题，避免别题题干或历史作答提示论文名称。标准证据允许不同题引用同一原文，实际评分仍要求每题对应的完整证据。正式运行前记录提交号及 manifest.json 的 corpus_sha256，保留原始轨迹。
