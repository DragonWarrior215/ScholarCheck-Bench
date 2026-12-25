# 科研文献核查 · 50 题

仅读取本包的 public.json、manifest.json、papers.jsonl。候选范围为这 24 个指定版本，问题是中文，正文是英文。可用 Python 逐行加载 JSON，按英文关键词缩小范围，阅读全文核对。不得把未命中解释成全球没有相似研究。

返回单个 JSON 对象，键为题号。每题附 evidence 字符串数组，格式为论文 id、英文冒号和 spans 的键。p003b012 代表 PDF 第 3 页第 12 文本块，页从 1 开始。使用论文版本号。每题按 limit 限制证据数量，优先选满足全部限定的最小完整段落。若题目指定摘要或正文位置，仅核查那一范围。

- retrieval 给 ranked 数组，最多 k 个不重复论文 ID，首项是最终回答，证据必须来自首项。可以只给一篇。
- idea 给 paper 和 axes。题目给定 paper 时比较该文，否则找最接近的原始方案。axes 为四个键的对象：problem 比具体任务、mechanism 比实施手段、insight 比核心假设、domain 比应用领域。各取 match（相同）、partial（只覆盖部分）、differ（不同）或 insufficient（不足）。评估方法重合，不认定学术不端。
- citation 核查指定 paper 的论断，给 label。support 表示证据支持，contradict 表示证据明确冲突，insufficient 表示证据不足。证据不足也要标出体现范围限制的原段落。

漏答计失败。任务若有其他合理证据，应在复核环节记录以补充可接受集合。

- fields（多文献整合）按题面 fields 中所有字段分别提交。每个字段必须含 sources（版本 ID 数组）、value（数值）、unit（指定单位字符串）、evidence（证据数组）。不可比或未报告时也要显式填空数组和两个 null。顶层 evidence 是全部字段证据的去重并集，受 limit 限制。
- provenance（文本溯源）仅提交 sources 和 evidence。sources 以 paragraphs 中的段号为键，每段给出所有匹配论文的版本 ID 数组，无匹配时填 []。按每题范围判断，不能越页。顶层证据须覆盖全部命中陈述，不能夹带无关段落。全无匹配时提交空证据数组。

格式示例（虚构编号）

```json
{
  "B000": {"fields":{"x":{"sources":["X.v1"],"value":3,"unit":"倍","evidence":["X.v1:p001b002"]},"y":{"sources":[],"value":null,"unit":null,"evidence":[]}},"evidence":["X.v1:p001b002"]},
  "C000": {"sources":{"p1":["X.v1"],"p2":[]},"evidence":["X.v1:p002b003"]}
}
```
