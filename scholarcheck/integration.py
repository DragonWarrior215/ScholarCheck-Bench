"""Score multi-paper integration fields: sources, value, unit, tolerance and evidence."""
import argparse
import math
from decimal import Decimal
import json
from pathlib import Path

from .__main__ import unique
from .real import BASE, load
from .vendor.scifact import compute_f1, contains_evidence


def _number(value):
    return ((type(value) is int and value.bit_length() <= 1023) or
            (type(value) is float and math.isfinite(value)))


def _sources(value, corpus):
    if (not isinstance(value, list)
            or any(not isinstance(p, str) or p not in corpus.docs for p in value)
            or len(value) != len(set(value))):
        raise ValueError('invalid or duplicate source')
    return set(value)


def _evidence(refs, limit, corpus):
    if (not isinstance(refs, list) or len(refs) > limit
            or any(not isinstance(r, str) or r not in corpus.spans for r in refs)
            or len(refs) != len(set(refs))):
        raise ValueError('invalid, duplicate or excessive evidence')
    return set(refs)


def _gold_field(raw, limit, corpus):
    if not isinstance(raw, dict):
        raise ValueError('invalid gold field')
    sources = _sources(raw.get('sources'), corpus)
    unit = raw.get('unit')
    if not (unit is None or isinstance(unit, str)):
        raise ValueError('invalid gold unit')
    value = raw.get('value')
    tolerance = raw.get('tolerance', 0)
    if value is None:
        if unit is not None or sources or not _number(tolerance):
            raise ValueError('negative field must have empty sources and null unit')
    elif not _number(value) or not _number(tolerance) or tolerance < 0:
        raise ValueError('invalid gold value or tolerance')
    groups = raw.get('sets')
    if not isinstance(groups, list) or not groups:
        raise ValueError('invalid gold evidence sets')
    parsed = []
    for group in groups:
        if (not isinstance(group, list) or len(group) > limit
                or len(group) != len(set(group))):
            raise ValueError('invalid gold evidence set')
        if any(ref not in corpus.spans for ref in group):
            raise ValueError('unknown gold evidence')
        if {ref.split(':')[0] for ref in group} != sources:
            raise ValueError('gold evidence must cover exactly the field sources')
        parsed.append(set(group))
    return dict(sources=sources, value=value, unit=unit,
                tolerance=tolerance, sets=parsed)


def _metrics(correct, retrieved, relevant, false_alarms, negatives):
    counts = dict(correct=correct, retrieved=retrieved, relevant=relevant)
    return dict(**counts, **compute_f1(counts), false_alarms=false_alarms,
                negatives=negatives,
                false_positive_rate=false_alarms / negatives if negatives else None)


def score(task, gold, pred, corpus):
    """Validate the key first. Invalid answers get no field credit."""
    names = task.get('fields')
    if task.get('type') != 'fields' or not isinstance(names, list) or not names:
        raise ValueError('expected a fields task with field names')
    if len(set(names)) != len(names):
        raise ValueError('duplicate field name')
    limit = task['limit']
    if not isinstance(gold, dict) or set(gold.get('fields', {})) != set(names):
        raise ValueError('gold fields must match task fields')
    targets = {name: _gold_field(gold['fields'][name], limit, corpus) for name in names}

    try:
        if not isinstance(pred, dict):
            raise ValueError('expected object')
        raw_fields = pred.get('fields')
        if not isinstance(raw_fields, dict) or set(raw_fields) != set(names):
            raise ValueError('expected one answer per task field')
        refs = _evidence(pred.get('evidence'), limit, corpus)
        parsed = {}
        for name in names:
            raw = raw_fields[name]
            if not isinstance(raw, dict) or not {'unit','value','sources','evidence'} <= raw.keys():
                raise ValueError(f'invalid field {name}')
            sources = _sources(raw.get('sources'), corpus)
            unit = raw.get('unit')
            if not (unit is None or isinstance(unit, str)):
                raise ValueError(f'invalid unit in {name}')
            value = raw.get('value')
            if value is not None and not _number(value):
                raise ValueError(f'invalid value in {name}')
            ev = _evidence(raw.get('evidence'), limit, corpus)
            if {ref.split(':')[0] for ref in ev} != sources:
                raise ValueError(f'field evidence must come from its sources: {name}')
            parsed[name] = dict(sources=sources, unit=unit, value=value, evidence=ev)
    except ValueError as exc:
        return dict(passed=False, error=str(exc), evidence_ok=False, fields={},
                    **_metrics(0, 0, len(names), 0, 0))

    details, false_alarms, negatives = {}, 0, 0
    for name in names:
        target, answer = targets[name], parsed[name]
        sources_ok = answer['sources'] == target['sources']
        unit_ok = answer['unit'] == target['unit']
        if target['value'] is None:
            value_ok = answer['value'] is None
        else:
            value_ok = answer['value'] is not None and (
                abs(Decimal(str(answer['value'])) - Decimal(str(target['value'])))
                <= Decimal(str(target['tolerance'])))
        evidence_ok = contains_evidence(answer['evidence'], target['sets'])
        details[name] = dict(sources_ok=sources_ok, unit_ok=unit_ok,
                             value_ok=value_ok, evidence_ok=evidence_ok)
        if not target['sources']:
            negatives += 1
            false_alarms += bool(answer['sources'])

    union = set().union(*(answer['evidence'] for answer in parsed.values()))
    evidence_ok = refs == union
    correct = sum(all(flags.values()) for flags in details.values())
    return dict(passed=evidence_ok and correct == len(names), evidence_ok=evidence_ok,
                fields=details,
                **_metrics(correct, len(names), len(names), false_alarms, negatives))


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)


def evaluate(corpus, predictions, root):
    """Score only fields tasks in a team batch, pooling field counts."""
    tasks = _read(root / 'tasks/public.json')
    keys = _read(root / 'gold/keys.json')
    ids = [task['id'] for task in tasks]
    if not ids or len(set(ids)) != len(ids) or set(ids) != set(keys):
        raise ValueError('invalid task manifest')
    if not isinstance(predictions, dict) or predictions.keys() - keys.keys():
        raise ValueError('expected predictions keyed by known task IDs')
    rows = {}
    for task in tasks:
        if task['type'] != 'fields':
            continue
        tid = task['id']
        rows[tid] = score(task, keys[tid], predictions.get(tid), corpus)
        if tid not in predictions:
            rows[tid]['error'] = 'missing'
    if not rows:
        raise ValueError('no fields tasks in batch')
    totals = {field: sum(row[field] for row in rows.values())
              for field in ('correct', 'retrieved', 'relevant', 'false_alarms', 'negatives')}
    return dict(total=len(rows), passed=sum(row['passed'] for row in rows.values()),
                invalid=sum('error' in row for row in rows.values()),
                results=rows, **_metrics(**totals))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--batch', type=Path, default=BASE / 'batches/B')
    args = parser.parse_args()
    try:
        report = evaluate(load(), _read(args.file), args.batch)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
