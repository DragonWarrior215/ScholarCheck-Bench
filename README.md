# ScholarCheck-Bench

基于 24 篇固定版本的 AI 论文，评测 Agent 检索文献、整合实验数据、追溯文本来源、比较科研想法和核查引用的能力。共 50 题，严格通过要求答案与原文证据同时符合验收条件。

[50 道题](real/tasks/public.json) · [论文目录](real/catalog.md) · [作答协议](real/FORMAT.md) · [Pi 运行手册](runner/README.md) · [团队分工](team/README.md) · [集中审核记录](team/PR-review.md)

## Off 与 Low 实验结果

Pi Agent Core 1.11.0 使用 DeepSeek 官方接口返回的模型别名 `deepseek-flash`。两轮各独立运行同一组 50 题，题库、评分器、文献工具和预算相同。严格通过要求答案和引证同时合格。

| 任务 | Off 关闭思考 | Low 低强度思考 |
|---|---:|---:|
| 文献检索 | 7/10 | 7/10 |
| 多文献整合 | 3/5 | 4/5 |
| 文本溯源 | 9/10 | 10/10 |
| 科研想法比较 | 6/15 | 15/15 |
| 引用核查 | 10/10 | 10/10 |
| **合计** | **35/50（70%）** | **46/50（92%）** |

Low 比 Off 高 22 个百分点。33 题两轮均通过，13 题仅 Low 通过，2 题仅 Off 通过，另 2 题均未通过。两种模式各运行一次，结果不包含开发试跑和复测。单轮对比无法排除生成波动。

| 归档 | 请求数 | 工具执行 | Token 总量 | 累计用时 | 复核材料 |
|---|---:|---:|---:|---:|---|
| [Off 轨迹](experiments/baseline-off-01) | 165 | 213 | 888,870 | 182.68 秒 | [答卷](experiments/baseline-off-01/answers.json) · [判分](experiments/baseline-off-01/report.json) · [分析](experiments/baseline-off-01/analysis.md) |
| [Low 轨迹](experiments/baseline-low-01) | 152 | 196 | 750,662 | 318.95 秒 | [答卷](experiments/baseline-low-01/answers.json) · [判分](experiments/baseline-low-01/report.json) · [统计](experiments/baseline-low-01/tasks.csv) |

[四轮实验记录](experiments/README.md) · [50 题配对结果](experiments/paired.csv) · [Low 配置](runner/low.json)

### 离线复核

直接执行第一条命令可核对两组运行配置和请求模式，并输出逐题对比表。后两条命令需要先按下方步骤重建语料。三条命令均无需 API 密钥。

```sh
python3 experiments/compare.py
python3 -m scholarcheck.real evaluate experiments/baseline-off-01/answers.json
python3 -m scholarcheck.real evaluate experiments/baseline-low-01/answers.json
```

## 安装与验证

在项目根目录执行。使用 macOS、Linux 或 WSL，安装 Python 3.10+、Node.js 22.19+、npm、Poppler、curl 和 shasum。已重建语料时可以跳过下载和解析。版本不匹配时查阅[重建步骤](real/README.md)，不要删除快照校验。

```sh
npm ci --prefix runner --ignore-scripts
sh real/download.sh
python3 -m scholarcheck.pdfbuild
python3 -m unittest discover -s tests -v
python3 -m scholarcheck.real evaluate real/examples/reference.json
```

参考答案应通过 50/50。这个结果只验证评分程序。要在其他隔离环境中评测，可运行 `python3 -m scholarcheck.real export`，只向被测 Agent 提供 `runs/real-agent.zip`，不要提供含私有答案的仓库。

## 用 Pi Agent 运行实验

每题新建独立 Pi Agent，只能调用 search、page、evidence 三种本地论文工具。[默认配置](runner/config.json) 使用官方接口的 `deepseek-flash` 别名，目标版本为 DeepSeek-V4.1-Flash-1214。开跑前核实别名映射和课程要求。每次尝试最多 8 轮、15 次工具调用、300 秒，默认配置为 Off。Low 对照实验使用 `python3 -m scholarcheck.run live low02 --config runner/low.json`，使用新的运行编号并单独统计。

### 作业三实验与提交范围

本组以 Off 为基线，另以 Low 做配对对照，具体模型及 Agent 配置以课程通知为准。对 50 题逐一检查可解性和验收条件，统一工具权限及预算，保留真实输出和轨迹。结合轨迹排查环境、题目、评分器问题，修订后另开编号复测并保留原记录。不要将模拟结果或参考答案回放计入正式成绩。

按论文形式组织 PDF，汇总全部 50 题并按题型分析，按建议框架选至少 3 个代表性案例。记录实际的集中审核流程和个人贡献。最终以“组号_作业三”提交报告、题目及输入资源、标准答案或验收条件、评测脚本、基线结果、运行轨迹和贡献记录。运行目录默认不随仓库同步，需单独整理。

### 离线检查（无需密钥）

```sh
python3 -m scholarcheck.run offline dry01 --ids A101 D104 E101
python3 -m scholarcheck.run offline dry01
```

第一条运行三题，第二条接着运行剩余 47 题。模拟接口返回占位答案，分数和 Token 不可用作模型成绩。

### 真实试跑与全量实验（会产生费用）

先确认允许向 API 发送题目和论文片段。请在本地 Bash 或 zsh 隐藏输入密钥，切勿提交密钥。下面先从五类题目各取一题。

```sh
export DEEPSEEK_API_KEY="$(python3 -c 'import getpass; print(getpass.getpass("DeepSeek API key: "))')"
python3 -m scholarcheck.run live pilot01 --ids A101 B101 C104 D104 E101
```

核对试跑轨迹和账户费用后，再用新编号启动全量实验。当前没有总金额硬上限。

```sh
python3 -m scholarcheck.run live baseline01
python3 -m scholarcheck.run report baseline01
unset DEEPSEEK_API_KEY
```

- 断点续跑时使用同一编号重复 live 命令，已完成题会跳过。已记录的接口故障需排查后加 `--retry-errors`。配置、数据或代码发生变化时另开编号。
- 运行结果存于 `runs/实验编号/`。查看 `summary.json` 获取汇总，`tasks.csv` 查看逐题用量，`report.json` 查看判分，题号目录下的 JSONL 保存轨迹。报告分母始终为 50，试跑时注意 pending 数量。
- `report` 只重新统计本地结果，不调用模型。实验目录默认不进入 Git，请单独备份并在分享前脱敏。

## 模拟练习

离线科研辅助评测原型。Python 3.10+，仅标准库。示例的 3 篇微型文献和 6 道任务均为自编模拟材料，不代表真实论文或课程模型成绩。

### 快速运行

在本目录执行，若通过不保留空目录的方式复制项目，请先 mkdir -p runs。

```sh
python3 -m scholarcheck search "工单分类 低秩增量" -k 2
python3 -m scholarcheck read P01.v1
python3 -m scholarcheck.baseline > runs/rules.json
python3 -m scholarcheck evaluate runs/rules.json > runs/report.json
python3 -m unittest discover -s tests -v
python3 -m scholarcheck.export
```

最后一条命令生成 runs/agent.zip。只向隔离环境中的待测 Agent 提供该包，不能授予项目根目录访问权。取回按 [协议](FORMAT.md) 生成的 JSON 后运行 python3 -m scholarcheck evaluate runs/answers.json。命令输出每题结果和汇总。正式题库使用上方的 Pi 运行器。

### 模拟练习模块

- scholarcheck/corpus.py 按版本保存文献；用 DOI、arXiv、标题建立候选别名表，保留不同来源。检索按英文词和中文双字切分，段落 BM25 取每篇最高分。search 可加 --cutoff 2024-02-01。无跨语言模型，中文检索英文资料需要翻译关键词。评测默认使用完整快照。
- scholarcheck/baseline.py 用结构化字段演示四维比较和指标核查。方法标签完全相同为 match，竖线分隔的特征有交集为 partial。按匹配 2 分、部分 1 分选择候选。核查支持终值、百分点和相对变化，缺字段或分母为零时给出证据不足。它不解析任意自然语言，也不判断全球首次创新。规则基线使用人工整理的特征、查询和指标，导出包已排除这些辅助字段，结果不可与纯文本 Agent 直接比较。
- scholarcheck/evaluation.py 按任务表逐题评分。检索要求首位正确、覆盖目标集，报告 Recall@题目K 和 MRR。Idea 核查要求论文正确且四维全对，另报轴准确率。引用核查报告固定三类宏 F1，缺失类别按零计。严格通过还要求覆盖一组完整证据，且证据属于所选论文。诊断指标与严格通过分开。漏答计失败，未知题号或重复 JSON 键拒收。

### 添加模拟任务

1. 在 corpus/papers.jsonl 添加版本化 ID、ISO 日期、标题及 spans。保存文献来源和再分发许可。正文变更时更新版本。若需运行结构化对照组，按现有字段补充 features、method_refs、metrics 等标注。
2. 在 tasks/public.json 添加题号、类型、要求及证据上限。该文件含规则基线辅助字段，实际对外只发导出包。
3. 在 gold/keys.json 配置目标及 sets，每组内部全部满足，组间任选。当前每题要求单篇证据。另一个成员审核后在 examples/reference.json 增加合理答案。
4. 补充困难负例和测试，更新示例题量断言。正式评测前锁定快照、配置、日志和评分版本。

[第三方代码与许可证](THIRD_PARTY_NOTICES.md)
