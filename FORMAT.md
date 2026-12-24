# Agent 作答协议

本包仅含虚构练习文献。仅依据给定材料作答。提交一个 UTF-8 JSON 对象，键为题号，值为下列对应对象。所有题均需 evidence 字符串数组，内容为论文 ID、冒号、段落键，例如 X.v1:S3。上限为题目 limit，不重复。表格的适用范围需要脚注时同时引用。以下为格式示意。

- retrieval 提交 ranked（按相关性排序的不重复论文 ID 数组，最多 k 个）与首篇的 evidence。
- idea 提交 paper（最接近的先例 ID，若题目指定则用指定论文）、axes 和 evidence。axes 是含 problem、mechanism、insight、domain 的对象，分别比较具体任务、实现方法、关键洞察、应用领域。各值为 match、partial、differ 或 insufficient。证据须覆盖判断所需的方法和动机。
- citation 针对题目指定论文提交 label 和 evidence。支持用 support，反驳用 contradict，材料不足用 insufficient。若缺指标，引用说明论文实际报告范围的段落。

检索不到或无法作答请省略该题。漏答计失败，不能用证据不足代替漏答。
