"""A 批次私有自检。用仓库评分器回放人工样例，不执行 Agent。"""
import argparse
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

BATCH = Path(__file__).resolve().parent
ROOT = BATCH.parents[2]
sys.path.insert(0, str(ROOT))

from scholarcheck.__main__ import unique
from scholarcheck.evaluation import LABELS, evaluate
from scholarcheck.real import BASE, load, locate


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def check_corpus(fix_crlf):
    manifest = read(BASE / "manifest.json")
    path = BASE / "papers.jsonl"
    digest = manifest["corpus_sha256"]
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        lf = raw.replace(b"\r\n", b"\n")
        check(sha256(lf).hexdigest() == digest, "语料内容不匹配，请检查版本与解析环境")
        check(fix_crlf, "仅换行符不匹配。加 --fix-crlf 可按已验证的 LF 格式恢复本地缓存")
        path.write_bytes(lf)
        print("已将本地 papers.jsonl 转为 LF，清单未变。")

    db = load()
    check([p["id"] for p in manifest["papers"]] == list(db.docs), "文献清单顺序或版本有误")
    for entry in manifest["papers"]:
        pid = entry["id"]
        doc = db.docs[pid]
        check(entry == {k: v for k, v in doc.items() if k != "spans"}, f"{pid} 元数据不符")
        check(entry["arxiv"] == pid and entry["url"] == "https://arxiv.org/abs/" + pid,
              f"{pid} 来源与版本不符")
        pdf = BASE / "pdf" / (pid.split("v")[0] + ".pdf")
        check(sha256(pdf.read_bytes()).hexdigest() == doc["sha256"], f"{pid} PDF 哈希不符")
        pages = {int(key[1:4]) for key in doc["spans"]}
        check(pages == set(range(1, doc["pages"] + 1)), f"{pid} 页码覆盖不完整")
    counts = (len(db.docs), sum(d["pages"] for d in db.docs.values()), len(db.spans))
    check(counts == (24, 558, 11675), f"文献快照数量变化 {counts}")
    return db, dict(papers=counts[0], pages=counts[1], blocks=counts[2], sha256=digest)


def check_batch(db):
    tasks = read(BATCH / "tasks/public.json")
    keys = read(BATCH / "gold/keys.json")
    good = read(BATCH / "examples/reference.json")
    bad = read(BATCH / "examples/wrong.json")
    ids = {f"{kind}{i}" for kind in "AE" for i in range(107, 111)}
    check(len(tasks) == 8 and {t["id"] for t in tasks} == ids, "公开题号有重复或缺漏")
    check(ids == keys.keys() == good.keys() == bad.keys(), "四份 JSON 题号不一致")
    check({keys[i]["label"] for i in ids if i.startswith("E")} == LABELS, "引用核查未覆盖三类")
    prompts = {t["prompt"] for t in tasks}
    check(len(prompts) == len(tasks), "A 批次题面重复")
    for old in read(BASE / "tasks/public.json"):
        if old["id"] in ids:
            check(old in tasks, f"主清单另有同名题 {old['id']}")
        else:
            check(old["prompt"] not in prompts, "与主清单题面重复")

    group_count = 0
    for task in tasks:
        tid = task["id"]
        key = keys[tid]
        retrieval = tid.startswith("A")
        expected = {"id", "type", "prompt", "limit", "k" if retrieval else "paper"}
        check(set(task) == expected and task["prompt"].strip(), f"{tid} 公开字段错误")
        check(type(task["limit"]) is int and task["limit"] in (1, 2), f"{tid} 证据上限不符")
        check(task["type"] == ("retrieval" if retrieval else "citation"), f"{tid} 题型错误")
        if retrieval:
            check(task["k"] == 3 and len(key["targets"]) == 1, f"{tid} 须有唯一首选")
        source = key["targets"][0] if retrieval else task["paper"]
        check(source in db.docs and key["rationale"].strip(), f"{tid} 缺少论文或理由")
        check(key["sets"] and good[tid]["evidence"] in key["sets"], f"{tid} 参考证据未列入标准")
        for group in key["sets"]:
            check(len(group) == len(set(group)) == task["limit"], f"{tid} 证据数量不符")
            for ref in group:
                check(ref.startswith(source + ":") and locate(db, ref)["text"].strip(),
                      f"{tid} 无效证据 {ref}")
            pred = dict(good[tid], evidence=group)
            row = evaluate(db, {tid: pred}, BATCH)["results"][tid]
            check(row["passed"], f"{tid} 合法证据组未通过 {group}")
            group_count += 1

    positive = evaluate(db, good, BATCH)
    negative = evaluate(db, bad, BATCH)
    check(positive["passed"] == 8 and negative["passed"] == 0, "正反例回放结果不符")
    for tid, row in negative["results"].items():
        check("error" not in row, f"{tid} 反例因格式错误被拒绝")
        if tid.startswith("A"):
            check(row["recall"] == 1 and row["rr"] == (0.5 if tid == "A110" else 1)
                  and not row["evidence_ok"], f"{tid} 排名或证据错误与预期不符")
        else:
            check(row["label_ok"] == (tid == "E108") and row["evidence_ok"] == (tid != "E108"),
                  f"{tid} 标签或证据错误与预期不符")
    return good, dict(positive=positive, negative=negative, evidence_groups=group_count)


def check_boundaries(db, good):
    # 每个测试只扰动一个字段，尽量区分内容错误和协议错误。
    a107_evidence = good["A107"]["evidence"]
    a108_evidence = good["A108"]["evidence"]
    cases = [
        ("目标排第二", "A107", dict(ranked=["2012.12877v2", "2103.14030v2"]), dict(rr=0.5)),
        ("同篇错段", "A108", dict(evidence=["2302.04761v1:p003b018"]), dict(evidence_ok=False)),
        ("错引他文", "E109", dict(evidence=a108_evidence), dict(label_ok=True, evidence_ok=False)),
        ("错标签", "E108", dict(label="contradict"), dict(label_ok=False, evidence_ok=True)),
        ("缺一段", "A107", dict(evidence=a107_evidence[:1]), dict(evidence_ok=False)),
        ("重复证据", "A107", dict(evidence=a107_evidence[:1] * 2), dict(error="invalid, duplicate or excessive evidence")),
        ("超限证据", "A108", dict(evidence=a108_evidence + ["2302.04761v1:p003b018"]),
         dict(error="invalid, duplicate or excessive evidence")),
        ("漏答", "E110", None, dict(error="missing")),
    ]
    results = {}
    for name, tid, changes, expected in cases:
        predictions = {} if changes is None else {tid: dict(good[tid], **changes)}
        row = evaluate(db, predictions, BATCH)["results"][tid]
        check(not row["passed"] and expected.items() <= row.items(), f"{tid} {name} 未按预期拒绝")
        results[name] = row
    return results


def search_diagnostic(db):
    """用手工英文检索词检查直接引用第一条命中的效果，不作为验收阈值。"""
    queries = {
        "A107": "window masking batch padding attention",
        "A108": "API call response filtering loss",
        "A109": "reasoning paths sampling probabilities majority vote",
        "A110": "episodic memory trajectory reasoning context",
    }
    predictions = {}
    for tid, query in queries.items():
        hits = db.search(query, k=3)
        predictions[tid] = dict(ranked=[h["paper"] for h in hits],
                                evidence=[h["evidence"] for h in hits[:1]])
    rows = evaluate(db, predictions, BATCH)["results"]
    return {tid: dict(query=query, prediction=predictions[tid], result=rows[tid])
            for tid, query in queries.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fix-crlf", action="store_true", help="仅在 LF 版本哈希匹配时恢复本地缓存")
    parser.add_argument("--report", action="store_true", help="保存私有报告到 runs/A-verification.json")
    args = parser.parse_args()
    db, corpus = check_corpus(args.fix_crlf)
    good, batch = check_batch(db)
    cases = check_boundaries(db, good)
    search = search_diagnostic(db)
    print(f"文献 {corpus['papers']} 篇，{corpus['pages']} 页，{corpus['blocks']} 块")
    pos, neg = batch["positive"], batch["negative"]
    print(f"正例通过 {pos['passed']}/{pos['total']}，反例按预期拒绝 {neg['total'] - neg['passed']}/{neg['total']}，"
          f"合法证据组 {batch['evidence_groups']}，边界检查 {len(cases)} 项通过")
    first = sum(item["result"]["rr"] == 1 for item in search.values())
    passed = sum(item["result"]["passed"] for item in search.values())
    print(f"BM25 手工查询诊断（非 Agent） 首篇正确 {first}/4，直接引用首块通过 {passed}/4")
    if args.report:
        out = ROOT / "runs" / "A-verification.json"
        out.parent.mkdir(exist_ok=True)
        report = dict(kind="A_fixture_replay", corpus=corpus, batch=batch, boundaries=cases,
                      bm25_diagnostic=search)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"已保存私有自检报告 {out.relative_to(ROOT)}")


if __name__ == "__main__":
    # 仓库的 load 和 evaluate 使用系统默认编码，中文 Windows 需显式开启 UTF-8。
    if os.name == "nt" and not sys.flags.utf8_mode:
        raise SystemExit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv]))
    try:
        main()
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(f"验收失败 {exc}")
