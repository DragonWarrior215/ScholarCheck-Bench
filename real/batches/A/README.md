# ScholarCheck-Bench · 组员 A 的交付目录

**作业三 · 文献检索与引用核查 · A107–A110、E107–E110 共 8 题**

本目录包含组员 A 的全部新增提交材料。题号中的 E 表示引用核查题型，E107–E110 同样由 A 负责。主题库合并前可在这里单独验收。

| 想查看的内容 | 文件 |
|---|---|
| 8 道中文题面 | [公开任务](tasks/public.json) |
| 目标论文、判断标签、可接受证据组和判定理由 | [私有答案](gold/keys.json) |
| 评分样例 | [正确作答](examples/reference.json) · [错误作答](examples/wrong.json) |
| 检查程序与实测记录 | [独立验收脚本](verify.py) · [贡献与验收记录](NOTES.md) |
| 题目质量与审核 | [设计说明](docs/design.md) · [独立复核表](docs/review.md) |
| 交给组长的材料 | [文献库复现报告](docs/reproduction.md) · [论文撰写素材](docs/report_material.md) |

## 在本地验收

从 ScholarCheck-Bench 仓库根目录运行，使用 Python 3.10 或以上版本。已准备好 24 篇论文及解析缓存的工作区可以直接执行下列命令。

```sh
python -X utf8 real/batches/A/verify.py --report
```

程序读取原始清单，核对本地 PDF 与语料哈希、版本和页码覆盖，再调用组内评分器验收本批题目。程序成功时退出码为 0，私有结果写入仓库忽略的 `runs/A-verification.json`。省略 `--report` 时只显示摘要。

- 新克隆缺少全文时，按[复现报告](docs/reproduction.md)重建输入。团队的 [24 篇论文目录](../../catalog.md)列出了来源及版本。
- 如果提示仅换行符不匹配，可以加 `--fix-crlf`。脚本只在转换所得摘要与原清单完全一致时恢复本地 JSONL 的 LF 行尾。
- 查单条证据可运行 `python -X utf8 -m scholarcheck.real locate 2103.14030v2:p005b021`。该编号指向 PDF 第 5 页第 21 个文本块。
- 原有回归测试用 `python -X utf8 -m unittest discover -s tests -v`。原有评分命令默认只读主清单，A 批次由本目录脚本单独回放。

## 审核与合并

**本目录含私有答案，不能整体提供给被测 Agent。** 隔离评测时只提供 [作答协议](../../FORMAT.md)、公开任务、文献清单和解析语料，且应由组内统一导出。说明文档、检查程序和正反例均保留在评测端。

组长合并时按题号追加任务数组、私有答案和参考作答，保留各题的证据上限及 E107 的三个备选组。已有评分器支持 `retrieval` 和 `citation`，无需新增题型。主库的题量断言由组长统一调整。

当前批次已完成作者侧自测。D 的独立审核、A 对 B 新题的交叉审核及正式基线复盘进度见[协作记录](docs/review.md)。
