# 首轮集中审核记录

基于 main 7c6893a，临时合并四个分支的新增文件，不改动 PR。四个提交均仅新增文件，未出现同路径冲突。组长统一审核，组员无需互审。

| PR | 版本 | 核查 | 待处理 |
|---|---|---|---|
| #8 A | dc8100e | verify.py 通过 8 个边界检查，10 组证据有效 | 手工检索 4 题都能首位召回，但直接选首块 0 题通过，真实运行需保留段落查找能力 |
| #6 B | 0cb6c09 | 5 道 fields 用 integration.score，3 道 provenance 用 C 的评分器通过 | B 单独运行 integration.evaluate 会跳过 C101–103 |
| #5 C | 6cac791 | 7 道 provenance 及 D107 均通过 | provenance.evaluate 不评分 D107，须按类型转交原评分器 |
| #7 D | b4639fe | 8 道 idea 正反例及三题试跑包检查通过 | d_smoke 只检查、打包和评分，仍需正式全量实验与轨迹 |

在包含本地冻结论文库的合并副本执行 python3 -m unittest discover -s tests（64 项通过）、python3 real/batches/A/verify.py、python3 -m scholarcheck.d_smoke。另逐题按类型路由 score，原 18 题加新增 32 题参考作答全部通过，新增 32 道反例全部拒绝。该结果验证样例一致性，未逐句人工校对全部论据，也不代表课程模型表现。

## 集成前需要解决

1. scholarcheck/real.py 当前只导出 real/tasks/public.json，批次目录未自动汇总。evaluation.py 仍要求顶层 sets，无法直接处理 fields 和 provenance。合并后需按题型分发、同步协议并验证导出包题号集合和实际评分题号均为 50 题。
2. A101 的 REALM 第 8 页 p008b016 明确给出并行重算嵌入、重建索引及约 500 步的频率。建议和 p004b011 并列为两个单元素证据组，保持 limit=1，单独测试两种答案及超限反例。
3. 试跑记录单列为开发实验。确认课程配置后再开展正式基线，保存原始输出、工具轨迹和版本。
