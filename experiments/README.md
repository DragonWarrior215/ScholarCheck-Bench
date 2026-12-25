# 四轮实验归档

| 阶段 | 观测题数 | 严格通过 | 用途 |
|---|---:|---:|---|
| [首次试跑](pilot-off) | 5 | 2 | 发现证据上限、参数预算歧义及最后一轮格式问题 |
| [修订复测](retest-off) | 5 | 5 | 验证新题面和最终作答轮 |
| [正式基线](baseline-off-01/analysis.md) | 50 | 35 | Off 主基线 |
| [Low 配对实验](baseline-low-01/tasks.csv) | 50 | 46 | 独立运行，相同题库与工具预算 |

两轮试跑均限 A101、B101、C104、D104、E101。汇总程序以全库 50 题为分母，故两轮试跑须按实际运行的 5 题单独计算。首轮 C104 返回工具标记，原始内容保存在轨迹中，未被计入 answers.json。首次试跑对应 439c372，正式实验与修订复测使用同一快照。开发记录不替换正式答案。

每轮的 run.json 记录配置和文件指纹。各题目录的 JSONL 按时间记录公开输入、模型输出、工具参数和返回、用量与耗时。已移除服务商请求 ID，未收录私密配置、余额、启动脚本和论文 PDF。Low 公开轨迹对论文片段中的邮箱做了遮盖，不包含推理正文。原始 runs/ 仍被 Git 忽略。

在项目根目录重建语料后，执行以下命令即可离线复核，无需模型密钥。

```sh
python3 -m scholarcheck.real evaluate experiments/baseline-off-01/answers.json
python3 -m scholarcheck.real evaluate experiments/baseline-low-01/answers.json
python3 experiments/compare.py
python3 -m unittest discover -s tests
```

[逐题统计](baseline-off-01/tasks.csv) · [判分细节](baseline-off-01/report.json) · [证据审计](baseline-off-01/audit.csv) · [运行配置](baseline-off-01/run.json)

## Low 复核结果

[逐题配对表](paired.csv) 由 compare.py 核对配置、工具环境、题库指纹和请求模式后输出。运行器新增 Low 模式及推理存在标记，两个版本的差异文件为 runner/pi.mjs 和 scholarcheck/run.py。当前仓库保留新版运行器，原 Off 版见 c7d1b5f。两轮均以服务端返回的 deepseek-flash 为准。

两轮均通过 33 题，仅 Low 通过 13 题，仅 Off 通过 2 题，均未通过 2 题。每种模式单独计算。Low 的 152 次请求均设置 enabled 和 low，HTTP 均为 200。其中 149 次观察到非空推理块，仅保存是否存在的标记。50 题均有最终回答，没有重跑。196 次工具执行，另有 8 次工具错误，分布在 A103、B103、C106、C109。B103 和 C106 达到 15 次工具执行上限。

Low 未通过的 4 道题中，A101 和 A105 用 retrieval 替代 ranked，A109 多嵌套一层且提交两处证据。B103 的 5 个数值均正确，但只有 2 项同时满足字段级证据要求。保留原始判分。
