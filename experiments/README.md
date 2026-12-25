# 三轮实验归档

| 阶段 | 观测题数 | 严格通过 | 用途 |
|---|---:|---:|---|
| [首次试跑](pilot-off) | 5 | 2 | 发现证据上限、参数预算歧义及最后一轮格式问题 |
| [修订复测](retest-off) | 5 | 5 | 验证新题面和最终作答轮 |
| [正式基线](baseline-off-01/analysis.md) | 50 | 35 | 主结果，仅统计本轮 |

两轮试跑均限 A101、B101、C104、D104、E101。汇总程序以全库 50 题为分母，故两轮试跑须按实际运行的 5 题单独计算。首轮 C104 返回工具标记，原始内容保存在轨迹中，未被计入 answers.json。首次试跑对应 439c372，正式实验与修订复测使用同一快照。开发记录不替换正式答案。

每轮的 run.json 记录配置和文件指纹。各题目录的 JSONL 按时间记录公开输入、模型输出、工具参数和返回、用量与耗时。已移除服务商请求 ID，未收录私密配置、余额、启动脚本和论文 PDF。轨迹含论文片段，供课程内部核查，公开前需复核材料授权。原始 runs/ 仍被 Git 忽略。

在项目根目录重建语料后，执行以下命令即可离线复核，无需模型密钥。

```sh
python3 -m scholarcheck.real evaluate experiments/baseline-off-01/answers.json
python3 -m unittest discover -s tests
```

[逐题统计](baseline-off-01/tasks.csv) · [判分细节](baseline-off-01/report.json) · [证据审计](baseline-off-01/audit.csv) · [运行配置](baseline-off-01/run.json)
