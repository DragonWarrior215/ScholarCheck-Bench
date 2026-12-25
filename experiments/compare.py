"""Verify two frozen experiments and emit per-task paired results as CSV."""
import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent

def load(path):
    return json.loads(path.read_text(encoding='utf8'))

def check(condition, context):
    if not condition:
        raise ValueError(context)

def collect(mode, ids):
    folder = BASE / f'baseline-{mode}-01'
    meta = load(folder/'run.json')
    check(meta['mode']=='live' and meta['config']['thinking']==mode, mode)
    with (folder/'tasks.csv').open(encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    check(len(rows)==len(ids) and {r['id'] for r in rows}==ids, mode)
    results = {}
    for row in rows:
        tid = row['id']
        files = list((folder/tid).glob('*.jsonl'))
        check(len(files)==int(row['attempts']), tid)
        requests = 0
        for path in files:
            events = [json.loads(line) for line in path.read_text().splitlines()]
            check(events[0]['id']==tid and events[-1]['event']=='finished', tid)
            for e in events:
                if e['event']=='request':
                    requests += 1
                    setting = ('enabled','low') if mode=='low' else ('disabled',None)
                    check((e['thinking'],e.get('effort'))==setting, tid)
                if e['event']=='http':
                    check(e['status']==200, tid)
        check(requests==int(row['request']) and requests>0, tid)
        results[tid] = row
    return meta, results

def main():
    ids = {t['id'] for t in load(ROOT/'real/tasks/public.json')}
    a, off = collect('off', ids)
    b, low = collect('low', ids)
    check(dict(a['config'],thinking='low')==b['config'], 'config')
    check(a['node']==b['node'], 'node')
    for name, digest in a['hashes'].items():
        if name not in ('runner/pi.mjs','scholarcheck/run.py'):
            check(b['hashes'][name]==digest, name)
    fields = ['passed','request','tool','totalTokens','seconds','error']
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['id','type','outcome']+[mode+'_'+f for mode in ('off','low') for f in fields])
    for tid in sorted(ids):
        x,y = off[tid],low[tid]
        label = {(True,True):'both',(False,False):'neither',(True,False):'off_only',(False,True):'low_only'}
        writer.writerow([tid,x['type'],label[x['passed']=='True',y['passed']=='True']]+
                        [row[f] for row in (x,y) for f in fields])

if __name__=='__main__':
    main()
