# A 的文献库复现记录

2026-12-24 · ScholarCheck-Bench · 提交 `7c6893a99b4ece4b90905be447c9064633c9327f`

从不含 PDF 和解析缓存的独立克隆开始，按指定 arXiv 版本下载 24 篇论文，共 39,183,734 字节。首次下载与第二次缓存复查的 SHA-256 校验均为 24/24。解析得到 **558 个物理页、11,675 个文本块**。恢复 LF 换行后，语料的 2,181,871 字节与主仓库原清单中的摘要一致。

## 实际运行环境

| 环节 | 环境 |
|---|---|
| 克隆 | Windows 11，系统版本 10.0.26300，Git 2.47.1.windows.1，独立副本关闭自动换行转换 |
| 下载与完整性检查 | WSL2 Ubuntu 20.04.6，sh、Python 3.8.10、curl 7.68.0、shasum 6.02 |
| 构建、定位、评分 | Windows Python 3.13.5，UTF-8 模式，Python 标准库 |
| 文本抽取与页数核查 | Windows Poppler 26.02.0 的 pdftotext、pdfinfo。主库记录的生成器为 26.12.0 |

下载脚本中的 Python 只负责读取清单。运行项目本身需要 Python 3.10 及以上，本机使用 Windows Python。实测 TeX Live 自带的 pdftotext 25.02.0 生成的语料摘要与清单不一致，改用 Poppler 26.02.0 后匹配。

## 复现步骤

以下命令在仓库根目录的 PowerShell 中运行。下载脚本在 WSL 中执行，文件保存在独立副本的 `real/pdf/` 下。首次克隆后应确认工作区干净，下载脚本的工作区行尾为 LF。

默认从 `PATH` 查找 `pdftotext`。若安装了多个版本，可先将 `$env:POPPLER_BIN` 设为包含目标 `pdftotext.exe` 的目录。相对路径以仓库根目录为准，切换到副本前解析，仅影响当前 PowerShell 会话。

```powershell
if ($env:POPPLER_BIN) {
    $bin = (Resolve-Path -LiteralPath $env:POPPLER_BIN -ErrorAction Stop).Path
    $env:PATH = $bin + [IO.Path]::PathSeparator + $env:PATH
}
pdftotext -v
git clone --no-local --single-branch -c core.autocrlf=false . runs/A-recheck
if ($LASTEXITCODE -ne 0) { throw '无法创建干净副本，请检查目标目录是否已存在。' }
Set-Location -LiteralPath runs/A-recheck
git status --short --branch
git ls-files --eol real/download.sh
$env:PYTHONUTF8 = '1'
python -m unittest discover -s tests -p test_framework.py
wsl.exe -d Ubuntu -- sh real/download.sh
python -m scholarcheck.pdfbuild
```

原构建器会重写当前副本的清单和索引元数据，因此在独立副本运行。它在写盘前检查生成的语料摘要。如果出现 `Snapshot changed`，应核对论文版本、解析器与分块，不要覆盖或删除清单。

**Windows 换行检查。** 下列命令从独立副本对照上一级主工作区的原清单。仅当恢复 LF 能精确复原目标摘要时，才写回副本的本地缓存。

```powershell
python -X utf8 -c "from pathlib import Path
import hashlib, json
p = Path('real/papers.jsonl')
b = p.read_bytes().replace(b'\r\n', b'\n')
h = json.loads(Path('../../real/manifest.json').read_text())['corpus_sha256']
if hashlib.sha256(b).hexdigest() != h:
    raise SystemExit('Snapshot mismatch')
if b != p.read_bytes():
    p.write_bytes(b)
print(h)"
python -m unittest discover -s tests -v
python -m scholarcheck.real evaluate real/examples/reference.json
wsl.exe -d Ubuntu -- sh real/download.sh
Set-Location -LiteralPath ../..
```

如果主工作区还没有缓存，将验过摘要的 `real/pdf/` 与 `real/papers.jsonl` 从独立副本复制到主工作区相同位置。保留主工作区的原清单与索引。之后运行 `python -X utf8 real/batches/A/verify.py --report`。已持有完整 A 目录的副本也可以用 `verify.py --fix-crlf` 执行同样的条件检查。

在具备 Python 3.10+、Poppler、curl 和 shasum 的 Linux 环境中，可以在干净克隆中直接运行 `sh real/download.sh` 和 `python3 -m scholarcheck.pdfbuild`。本次实测使用上面的 Windows 与 WSL 组合。

## 逐篇核对

完整来源、日期及摘要见[原始清单](../../../manifest.json)，题名和版本链接见[论文索引](../../../catalog.md)。表中的哈希仅展示前 12 位，验收比较完整的 SHA-256。逐篇检查了文件名、版本戳、日期、标题映射、来源 URL、哈希及页数。每篇的 pdfinfo 页数与清单一致，解析块覆盖从第 1 页到末页的全部物理页。

| arXiv 版本 | 版本日期 | 页数 | 块数 | PDF SHA-256 前缀 |
|---|---|---:|---:|---|
| 2106.09685v2 | 2021-10-16 | 26 | 696 | `e9a0d3128767` |
| 2305.14314v1 | 2023-05-23 | 26 | 411 | `33a4e757c19d` |
| 2101.00190v1 | 2021-01-01 | 15 | 429 | `56b91b52fc28` |
| 2104.08691v2 | 2021-09-02 | 15 | 316 | `393e99b5e9d5` |
| 2303.10512v2 | 2023-12-20 | 17 | 637 | `7afe399a4d0c` |
| 2005.11401v4 | 2021-04-12 | 19 | 290 | `23e3249e9a1e` |
| 2004.04906v3 | 2020-09-30 | 13 | 276 | `3e67fc1a9977` |
| 2002.08909v1 | 2020-02-10 | 12 | 213 | `0ec1a7ab3de5` |
| 2007.01282v2 | 2021-02-03 | 6 | 93 | `f1ee7e927c3f` |
| 1706.03762v7 | 2023-08-02 | 15 | 287 | `bdfaa68d8984` |
| 1810.04805v2 | 2019-05-24 | 16 | 473 | `5692a5514787` |
| 1907.11692v1 | 2019-07-26 | 13 | 218 | `76a3872d2447` |
| 1910.10683v4 | 2023-09-19 | 67 | 1081 | `ad07e47cedf4` |
| 2010.11929v2 | 2021-06-03 | 22 | 656 | `8ce7b83971a1` |
| 2012.12877v2 | 2021-01-15 | 22 | 376 | `a0fbdd27c115` |
| 2103.14030v2 | 2021-08-17 | 14 | 161 | `dfdc7631fe2a` |
| 2103.00020v1 | 2021-02-26 | 48 | 1867 | `6478b6e571a7` |
| 2210.03629v3 | 2023-03-10 | 33 | 462 | `f285b0971ae4` |
| 2201.11903v6 | 2023-01-10 | 43 | 615 | `7d9f878c23b4` |
| 2203.11171v4 | 2023-03-07 | 24 | 581 | `1a49ce0373af` |
| 2302.04761v1 | 2023-02-09 | 17 | 367 | `6d7483d94653` |
| 2303.11366v4 | 2023-10-10 | 19 | 256 | `6059b6f89fea` |
| 2305.10601v2 | 2023-12-03 | 14 | 259 | `79c5237e3f63` |
| 2205.11916v4 | 2023-01-29 | 42 | 655 | `43a3d73c77c7` |
| **合计** | **24 篇** | **558** | **11675** | **24/24 匹配** |

## 异常与处理

1. **脚本换行与运行环境。** 主工作区的 `download.sh` 为 CRLF，WSL 中的 Python 版本也低于项目要求。独立克隆采用 LF，下载与评分分开执行。WSL 启动时有本机配置警告，实际下载命令退出码为 0。
2. **交叉引用表警告。** 仅 `2010.11929v2` 抽取时出现 `xref num 708 not found but needed, try to reconstruct`。退出码为 0，22 页共 656 块，第 3 页渲染可读。该文未用作本批标准证据。
3. **语料快照校验。** 构建时的内存摘要匹配，首次加载却出现 `corpus snapshot mismatch`。Windows 写盘产生 24 个 CRLF，原始字节摘要为 `a7fcf22594d234fe83fe950f51e86b2645c456ae2dd305503e1fc224add2d322`。只还原 LF 后得到 `6170f36b4d2ab1713f2fbe97ac409acfc05a810bc3a2aad2582b661e6b4a54b0`，与主库原清单完全一致。忽略行尾差异，副本清单只改变了解析器版本字符串。
4. **表格与公式。** 对 A 批次 14 个标准证据块所在的 PDF 页面逐一渲染核对，另检查旧题及备选证据。Toolformer 的公式在抽取后上下标顺序有损，使用原页核实取最小值与阈值方向。全库的页码覆盖检查不等于对 558 页逐字校对。

干净副本中，框架测试 13/13 通过，完整测试 18/18 通过，首批参考答案回放 18/18 通过。复现条件和程序自测均有记录，课程 Agent 成绩另由组内正式实验提供。
