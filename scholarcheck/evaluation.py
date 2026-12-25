"""Private evaluation. Never expose this module or gold/ to the tested agent."""
import json
from .corpus import ROOT
from .__main__ import unique
from .vendor.litsearch import calculate_recall
from .vendor.scifact import contains_evidence, compute_f1

AXES = {'problem','mechanism','insight','domain'}
VALUES = {'match','partial','differ','insufficient'}
LABELS = {'support','contradict','insufficient'}


def score(task, gold, pred, corpus):
    if not isinstance(pred, dict):
        raise ValueError('expected object')
    refs = pred.get('evidence')
    if (not isinstance(refs,list) or len(refs)>task['limit']
            or any(not isinstance(r,str) or r not in corpus.spans for r in refs)
            or len(set(refs)) != len(refs)):
        raise ValueError('invalid, duplicate or excessive evidence')
    ev = contains_evidence(set(refs), [set(group) for group in gold['sets']])
    out = {'evidence_ok':ev}
    kind = task['type']
    if kind == 'retrieval':
        ranked = pred.get('ranked')
        if not isinstance(ranked,list) or any(not isinstance(p,str) or p not in corpus.docs for p in ranked):
            raise ValueError('invalid ranked papers')
        if len(set(ranked)) != len(ranked) or len(ranked)>task['k']:
            raise ValueError('duplicate or excessive papers')
        targets = list(dict.fromkeys(gold['targets']))
        recall = calculate_recall(ranked,targets)
        rr = next((1/i for i,p in enumerate(ranked,1) if p in targets),0)
        out.update(recall=recall,rr=rr)
        correct = recall == 1 and rr == 1
        source = ranked[0] if ranked else None
    elif kind == 'idea':
        axes = pred.get('axes')
        if not isinstance(axes,dict) or set(axes)!=AXES or not all(
                isinstance(v,str) and v in VALUES for v in axes.values()):
            raise ValueError('invalid comparison axes')
        source = pred.get('paper')
        if not isinstance(source,str) or source not in corpus.docs:
            raise ValueError('unknown comparison paper')
        matches = {a:axes[a]==gold['axes'][a] for a in sorted(AXES)}
        out.update(paper_ok=source==gold['paper'],axes=matches,axis_accuracy=sum(matches.values())/4)
        correct = out['paper_ok'] and all(matches.values())
    elif kind == 'citation':
        label = pred.get('label')
        if not isinstance(label,str) or label not in LABELS:
            raise ValueError('invalid citation label')
        source = task['paper']
        correct = label == gold['label']
        out.update(label=label,label_ok=correct)
    else:
        raise ValueError('unknown task type')
    out['evidence_ok'] = ev and all(r.split(':')[0]==source for r in refs)
    out['passed'] = correct and out['evidence_ok']
    return out


def evaluate(corpus, predictions, root=ROOT):
    from . import integration, provenance
    tasks = json.loads((root/'tasks/public.json').read_text(encoding='utf8'), object_pairs_hook=unique)
    keys = json.loads((root/'gold/keys.json').read_text(encoding='utf8'), object_pairs_hook=unique)
    ids = [t['id'] for t in tasks]
    if len(set(ids))!=len(ids) or set(ids)!=set(keys) or not ids:
        raise ValueError('invalid task manifest')
    if not isinstance(predictions,dict) or set(predictions)-set(ids):
        raise ValueError('expected predictions keyed by known task IDs')
    kinds = {task['type'] for task in tasks}
    specialized = {'fields': integration, 'provenance': provenance}
    if kinds - {'retrieval', 'idea', 'citation'} - specialized.keys():
        raise ValueError('unknown task type')
    rows = {}
    breakdown = {}
    for kind, module in specialized.items():
        if kind in kinds:
            report = module.evaluate(corpus, predictions, root)
            rows.update(report.pop('results'))
            breakdown[kind] = report
    for task in tasks:
        if task['type'] in specialized:
            continue
        tid = task['id']
        gold = keys[tid]
        if not gold['sets'] or any(not g or len(g)>task['limit'] or
                not set(g)<=corpus.spans.keys() for g in gold['sets']):
            raise ValueError(f'Invalid gold evidence: {tid}')
        if tid not in predictions:
            rows[tid] = dict(passed=False,error='missing')
            continue
        try:
            rows[tid] = score(task,gold,predictions[tid],corpus)
        except ValueError as exc:
            rows[tid] = dict(passed=False,error=str(exc))
    def mean(kind, field):
        values = [rows[t['id']].get(field,0) for t in tasks if t['type']==kind]
        return sum(values)/len(values) if values else None
    citations = [t['id'] for t in tasks if t['type']=='citation']
    stats = {}
    for label in sorted(LABELS):
        true = {i for i in citations if keys[i]['label']==label}
        found = {i for i in citations if rows[i].get('label')==label}
        stats[label] = compute_f1(dict(correct=len(true & found),retrieved=len(found),relevant=len(true)))
    if set(rows) != set(ids):
        raise ValueError('incomplete scoring coverage')
    for kind in sorted(kinds):
        group = [rows[t['id']] for t in tasks if t['type']==kind]
        stats_by_type = breakdown.setdefault(kind, {})
        stats_by_type.update(total=len(group), passed=sum(r['passed'] for r in group),
                             missing=sum(r.get('error')=='missing' for r in group))
    return dict(total=len(rows),by_type=breakdown,passed=sum(r['passed'] for r in rows.values()),
                recall_at_k=mean('retrieval','recall'),mrr=mean('retrieval','rr'),
                idea_axis_accuracy=mean('idea','axis_accuracy'),
                citation_macro_f1=sum(v['f1'] for v in stats.values())/len(LABELS) if citations else None,
                results=rows)
