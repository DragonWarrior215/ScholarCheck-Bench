"""Transparent rule baseline for structured public inputs. No gold access."""
import json
from math import isclose
from .corpus import ROOT, load


def compare(idea, paper):
    axes = {}
    for axis, wanted in idea.items():
        actual = paper['features'].get(axis)
        if not actual or not wanted:
            label = 'insufficient'
        elif wanted == actual:
            label = 'match'
        elif set(wanted.split('|')) & set(actual.split('|')):
            label = 'partial'
        else:
            label = 'differ'
        axes[axis] = label
    return dict(paper=paper['id'],axes=axes,
                evidence=[paper['id']+':'+s for s in paper['method_refs']])


def verify(claim, paper):
    metric = paper.get('metrics',{}).get(claim['metric'])
    label = 'insufficient'
    refs = [paper['reported_metrics_ref']] if 'reported_metrics_ref' in paper else []
    if metric:
        refs = metric['refs']
        before, after = metric.get('before'), metric['after']
        mode = claim['mode']
        if mode == 'value':
            result = after
        elif before is not None and mode == 'points':
            result = after-before
        elif before and mode == 'relative':
            result = 100*(after-before)/before
        else:
            result = None
        if result is not None:
            label = 'support' if isclose(result,claim['value'],abs_tol=1e-8) else 'contradict'
    return dict(label=label,evidence=[paper['id']+':'+s for s in refs])


def solve(task, db):
    if task['type']=='citation':
        return verify(task['claim'],db.docs[task['paper']])
    hits = db.search(task['query'],task.get('k',5))
    if task['type']=='retrieval':
        return dict(ranked=[h['paper'] for h in hits], evidence=[h['evidence'] for h in hits[:1]])
    if 'paper' in task:
        candidates = [task['paper']]
    else:
        candidates = [h['paper'] for h in hits]
    if not candidates:
        return {}
    comparisons = [compare(task['features'],db.docs[p]) for p in candidates]
    return max(comparisons,key=lambda x:sum({'match':2,'partial':1}.get(v,0)
                                            for v in x['axes'].values()))


if __name__=='__main__':
    db = load()
    tasks = json.loads((ROOT/'tasks/public.json').read_text())
    print(json.dumps({t['id']:solve(t,db) for t in tasks},indent=2,ensure_ascii=False))
