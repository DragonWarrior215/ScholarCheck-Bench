"""Score paragraph-to-paper attribution separately from supporting evidence."""
import argparse
import json
from pathlib import Path

from .__main__ import unique
from .real import BASE, load
from .vendor.scifact import compute_f1, contains_evidence


def _pairs(sources, paragraphs, corpus):
    if not isinstance(sources, dict) or sources.keys() != paragraphs.keys():
        raise ValueError('expected one source list per paragraph')
    pairs = set()
    for paragraph, papers in sources.items():
        if (not isinstance(papers, list)
                or any(not isinstance(p, str) or p not in corpus.docs for p in papers)
                or len(papers) != len(set(papers))):
            raise ValueError('invalid or duplicate source')
        pairs.update((paragraph, p) for p in papers)
    return pairs


def _evidence(refs, limit, corpus):
    if (not isinstance(refs, list) or len(refs) > limit
            or any(not isinstance(r, str) or r not in corpus.spans for r in refs)
            or len(refs) != len(set(refs))):
        raise ValueError('invalid, duplicate or excessive evidence')
    return {ref.split(':')[0] for ref in refs}


def _metrics(correct, retrieved, relevant, false_alarms, negatives):
    counts = dict(correct=correct, retrieved=retrieved, relevant=relevant)
    return dict(**counts, **compute_f1(counts), false_alarms=false_alarms,
                negatives=negatives, false_positive_rate=false_alarms / negatives if negatives else None)


def score(task, gold, pred, corpus):
    """Validate the key first. Invalid answers get no pair credit."""
    paragraphs = task.get('paragraphs')
    if task.get('type') != 'provenance' or not isinstance(paragraphs, dict) or not paragraphs:
        raise ValueError('expected a provenance task with paragraphs')
    limit = task.get('limit')
    if type(limit) is not int or limit < 0:
        raise ValueError('expected a non-negative integer evidence limit')
    if not isinstance(gold, dict):
        raise ValueError('expected a provenance key')
    target = _pairs(gold.get('sources'), paragraphs, corpus)
    papers = {p for _, p in target}
    groups = gold.get('sets')
    if (not isinstance(groups, list) or not groups
            or any(_evidence(g, limit, corpus) != papers for g in groups)):
        raise ValueError('each gold evidence set must cover exactly the target papers')

    try:
        if not isinstance(pred, dict):
            raise ValueError('expected object')
        found = _pairs(pred.get('sources'), paragraphs, corpus)
        refs = pred.get('evidence')
        cited = _evidence(refs, limit, corpus)
    except ValueError as exc:
        return dict(passed=False, error=str(exc), evidence_ok=False,
                    **_metrics(0, 0, len(target), 0, 0))

    negative = paragraphs.keys() - {i for i, _ in target}
    alarms = negative & {i for i, _ in found}
    # An empty gold group is a subset of any submission, even a false alarm.
    predicted_papers = {p for _, p in found}
    evidence_ok = (papers == cited == predicted_papers
                   and contains_evidence(set(refs), [set(group) for group in groups]))
    return dict(passed=found == target and evidence_ok, evidence_ok=evidence_ok,
                **_metrics(len(target & found), len(found), len(target), len(alarms), len(negative)))


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)


def evaluate(corpus, predictions, root):
    """Score only provenance tasks in a team batch, pooling pair counts."""
    tasks = _read(root / 'tasks/public.json')
    keys = _read(root / 'gold/keys.json')
    ids = [task['id'] for task in tasks]
    if not ids or len(set(ids)) != len(ids) or set(ids) != set(keys):
        raise ValueError('invalid task manifest')
    if not isinstance(predictions, dict) or predictions.keys() - keys.keys():
        raise ValueError('expected predictions keyed by known task IDs')
    rows = {}
    for task in tasks:
        if task['type'] != 'provenance':
            continue
        tid = task['id']
        rows[tid] = score(task, keys[tid], predictions.get(tid), corpus)
        if tid not in predictions:
            rows[tid]['error'] = 'missing'

    if not rows:
        raise ValueError('no provenance tasks in batch')
    totals = {field: sum(row[field] for row in rows.values())
              for field in ('correct', 'retrieved', 'relevant', 'false_alarms', 'negatives')}
    return dict(total=len(rows), passed=sum(r['passed'] for r in rows.values()),
                invalid=sum('error' in r for r in rows.values()), results=rows, **_metrics(**totals))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--batch', type=Path, default=BASE / 'batches/C')
    args = parser.parse_args()
    try:
        report = evaluate(load(), _read(args.file), args.batch)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
