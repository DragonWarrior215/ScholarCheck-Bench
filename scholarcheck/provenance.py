"""Score paragraph-to-paper attribution separately from supporting evidence."""
import argparse
import json
from pathlib import Path

from .__main__ import unique
from .real import BASE, load
from .vendor.scifact import compute_f1, contains_evidence


def _identifier(value):
    return isinstance(value, str) and bool(value) and value == value.strip() and value.isprintable()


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


def _validate(task, gold, corpus):
    if not isinstance(task, dict) or task.get('type') != 'provenance':
        raise ValueError('expected a provenance task')
    if ('id' in task and not _identifier(task['id'])) or (
            'prompt' in task and (not isinstance(task['prompt'], str) or not task['prompt'].strip())):
        raise ValueError('invalid task ID or prompt')
    paragraphs = task.get('paragraphs')
    if (not isinstance(paragraphs, dict) or not paragraphs
            or any(not _identifier(pid) or not isinstance(body, str) or not body.strip()
                   for pid, body in paragraphs.items())):
        raise ValueError('expected non-empty paragraph IDs and texts')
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
    alternatives = [set(g) for g in groups]
    for i, group in enumerate(alternatives):
        if any(other <= group for j, other in enumerate(alternatives) if i != j):
            raise ValueError('duplicate or redundant gold evidence set')
    return target, papers, alternatives


def _metrics(correct, retrieved, relevant, false_alarms, negatives, total_negatives):
    counts = dict(correct=correct, retrieved=retrieved, relevant=relevant)
    # Keep the observed FPR distinct from failures caused by abstention.
    missed = total_negatives - negatives
    return dict(**counts, **compute_f1(counts), false_alarms=false_alarms,
                negatives=negatives, total_negatives=total_negatives,
                false_positive_rate=false_alarms / negatives if negatives else None,
                negative_coverage=negatives / total_negatives if total_negatives else None,
                negative_failure_rate=(false_alarms + missed) / total_negatives
                if total_negatives else None)


def _declared_pairs(pred, paragraphs):
    """Keep identifiable claims on invalid rows without awarding any credit."""
    sources = pred.get('sources') if isinstance(pred, dict) else None
    if not isinstance(sources, dict):
        return set()
    return {(pid, paper) for pid, papers in sources.items()
            if pid in paragraphs and isinstance(papers, list)
            for paper in papers if isinstance(paper, str) and paper.strip()}


def score(task, gold, pred, corpus):
    """Validate the key first. Invalid answers get no pair credit."""
    target, papers, groups = _validate(task, gold, corpus)
    paragraphs = task['paragraphs']
    negative = {pid for pid, sources in gold['sources'].items() if not sources}
    try:
        if not isinstance(pred, dict) or pred.keys() != {'sources', 'evidence'}:
            raise ValueError('expected exactly sources and evidence')
        found = _pairs(pred['sources'], paragraphs, corpus)
        refs = pred['evidence']
        cited = _evidence(refs, task['limit'], corpus)
    except ValueError as exc:
        # A broken citation must not erase existing false positives. Other
        # negatives on an invalid row remain unscored, never true negatives.
        declared = _declared_pairs(pred, paragraphs)
        alarms = len(negative & {pid for pid, _ in declared})
        return dict(passed=False, error=str(exc), evidence_ok=False,
                    **_metrics(0, len(declared), len(target), alarms, alarms, len(negative)))

    alarms = negative & {i for i, _ in found}
    predicted_papers = {p for _, p in found}
    # Even a real span from the right paper can be outside the requested scope.
    submitted = set(refs)
    evidence_ok = (papers == cited == predicted_papers
                   and submitted <= set().union(*groups)
                   and contains_evidence(submitted, groups))
    return dict(passed=found == target and evidence_ok, evidence_ok=evidence_ok,
                **_metrics(len(target & found), len(found), len(target), len(alarms),
                           len(negative), len(negative)))


def _reject_constant(_):
    raise ValueError('invalid JSON number')


def _read(path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique,
                          parse_constant=_reject_constant)
    except OSError as exc:
        raise ValueError('cannot read input or batch file') from exc
    except RecursionError as exc:
        raise ValueError('JSON nesting too deep') from exc


def evaluate(corpus, predictions, root):
    """Score only provenance tasks in a team batch, pooling pair counts."""
    tasks = _read(root / 'tasks/public.json')
    keys = _read(root / 'gold/keys.json')
    kinds = ('provenance', 'fields', 'integration', 'idea', 'retrieval', 'citation')
    if (not isinstance(tasks, list) or not tasks or not isinstance(keys, dict)
            or any(not isinstance(t, dict) or not _identifier(t.get('id'))
                   or t.get('type') not in kinds for t in tasks)):
        raise ValueError('invalid task manifest')
    ids = [task['id'] for task in tasks]
    if len(set(ids)) != len(ids) or set(ids) != set(keys):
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
              for field in ('correct', 'retrieved', 'relevant', 'false_alarms', 'negatives',
                            'total_negatives')}
    invalid = sum('error' in r for r in rows.values())
    return dict(total=len(rows), passed=sum(r['passed'] for r in rows.values()),
                invalid=invalid, valid_rate=(len(rows) - invalid) / len(rows),
                evidence_passed=sum(r['evidence_ok'] for r in rows.values()),
                results=rows, **_metrics(**totals))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--batch', type=Path, default=BASE / 'batches/C')
    args = parser.parse_args()
    try:
        report = evaluate(load(), _read(args.file), args.batch)
    except OSError:
        parser.error('cannot read corpus or manifest')
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
