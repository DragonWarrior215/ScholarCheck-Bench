# Pi Agent 统一实验入口

在 ScholarCheck-Bench 根目录运行。使用 [Pi Agent Core](https://github.com/earendil-works/pi/tree/main/packages/agent) 1.11.0 和 Pi AI 的 DeepSeek provider。需要 Node.js 22.19+、Python 3.10+、macOS / Linux / WSL（文件锁用 fcntl）。首次克隆按 real/README.md 重建并校验语料。无需安装全局 Pi CLI。

```sh
npm ci --prefix runner --ignore-scripts
python3 -m unittest discover -s tests
python3 -m scholarcheck.run offline dry01 --ids A101 D104 E101
python3 -m scholarcheck.run offline dry01
```

offline 使用 Pi SDK 及模拟流式 HTTP 响应，每题检索一次并提交空证据占位对象，只测流程。其成功率、模拟 Token 都不可用作模型实验数据。

## 真实调用

[DeepSeek 模型表](https://api-docs.deepseek.com/quick_start/pricing/) 将 deepseek-flash 指向 DeepSeek-V4.1-Flash-1214。别名可能变化。开跑前核实当前映射，记录日期与模型表快照；若要求后端版本严格锁定，先向服务方确认。run.json 的 target 是预期版本，轨迹 response.model 是实际返回字段。若只返回别名，不能凭此证明具体后端版本。

请先确认课程允许外部 API 接收题目、标题及检索所得原文片段。只将 Key 写入本地环境，不要提交、发到群里或放在参数中。可在 Bash / zsh 中使用隐藏输入。
```sh
export DEEPSEEK_API_KEY="$(python3 -c 'import getpass;print(getpass.getpass("DeepSeek API key: "))')"
python3 -m scholarcheck.run live pilot01 --ids A101 B101 C104 D104 E101
```

核对 pilot01 的请求、实际返回模型、用量与工具记录，按账户账单评估可用额度。正式实验用新编号，避免混入调试记录。以下命令会发出计费请求。
```sh
python3 -m scholarcheck.run live baseline01
python3 -m scholarcheck.run report baseline01
unset DEEPSEEK_API_KEY
```

## 实验控制

- 每题新建一个 Pi Agent 和 Node 子进程。只提供该题、公共协议、论文标题目录和 search/page/evidence 三种只读工具。没有 shell、任意文件访问或外网搜索工具。评分仅在父进程进行。保存公开问答和工具事件，不存隐藏思维、认证头或密钥。
- config.json 默认非思考、温度 0、单次输出上限 4096、每题每次尝试 8 轮（最后一轮强制作答）、15 次工具执行、300 秒。串行。默认发送 thinking.type=disabled。加上 `--config runner/low.json` 则发送 thinking.type=enabled 和 reasoning_effort=low，其余配置相同。轨迹 request 事件记录模式，assistant 的 has_reasoning 只标记是否收到推理内容。不能把模型别名改成未经验证的名称。
- 最多 400 次模型调用（不含重试），单题临时故障最多重跑 1 次，极端上限 800 次。无总金额硬限额。认证、余额和请求参数等错误不自动重试。异常耗尽重试后停止批次。服务商可能对不完整请求计费。
- 中断后用同一模式、编号及配置再运行，已落盘题目跳过，中途未完成题从头开始。恢复已记录的服务错误需加 --retry-errors。正常答错、格式错误、超长输出不会按故障重跑。同名实验只允许一个运行进程。配置、模式、Node 版本、语料、题库或评分代码变化时用新编号。若希望独立重复实验也请换编号。
- report 不调用模型。总分母固定 50，试跑只看所选题的逐题表现，pending 不等于实际答错。原始题型指标沿用统一评测器。算力用量包含失败尝试及重试，限于收到的 usage；部分中断可能没有用量或耗时。input 为未缓存输入，cacheRead 为缓存命中，totalTokens 已包含缓存。费用按账户实际账单核对。
- runs/编号/run.json 保存配置与文件指纹；每题的时间戳.jsonl 保存提示、请求参数、响应标识、工具输入输出、最终文本和用量。outcome.json 是断点，answers.json 是可重评答卷，report.json 是逐题评分，summary.json 是汇总，tasks.csv 是逐题统计。运行目录不进 Git，提交前另存脱敏副本。若因断电未生成汇总，恢复后可先运行 report。
