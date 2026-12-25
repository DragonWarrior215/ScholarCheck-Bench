"""Sequential Pi baseline with immutable inputs and per-attempt checkpoints."""
import argparse
import asyncio
import csv
import fcntl
import hashlib
import json
import os
import re
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .__main__ import unique
from .corpus import ROOT
from .evaluation import evaluate
from .real import BASE, load

RUNNER = ROOT/'runner'


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def save(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(encode(obj)+'\n', encoding='utf8')
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)


def snapshot(config, mode):
    sources = [BASE/p for p in ('manifest.json','FORMAT.md','tasks/public.json','gold/keys.json')]
    sources += [RUNNER/'pi.mjs',RUNNER/'package-lock.json',*sorted((ROOT/'scholarcheck').rglob('*.py'))]
    return dict(config=config,mode=mode,node=subprocess.check_output(['node','-v'],text=True).strip(),
                hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})


def tool(db, event):
    args = event['args']
    paper = args.get('paper')
    if event['name']=='evidence':
        return {'ref':args['ref'],'text':db.spans.get(args['ref'],'Unknown evidence ID')}
    if paper is not None and paper not in db.docs:
        return {'error':'unknown paper ID'}
    if event['name']=='page':
        page = args['page']
        start = max(1,args.get('block',1))
        prefix = f'{paper}:p{page:03}b'
        result = {}
        for i in range(start,start+6):
            ref = prefix+f'{i:03}'
            if ref not in db.spans:
                break
            result[ref]=db.spans[ref]
        next_id=start+len(result)
        return {'blocks':result,'next_block':next_id if prefix+f'{next_id:03}' in db.spans else None}
    if event['name']!='search':
        return {'error':'unknown tool'}
    offset = max(0,args.get('offset',0))
    return db.search(args['query'][:300],6,paper=paper,offset=offset,passages=True)


def prompt_for(task, db, config):
    catalog = [[i,d['title'],d['pages']] for i,d in db.docs.items()]
    return '\n'.join([(BASE/'FORMAT.md').read_text(encoding='utf8'),
        '本轮只答下面这一题。文献目录为版本 ID、标题和总页数。用 search 检索英文词，offset 按块计。'
        f"最多 {config['max_turns']} 次模型调用、{config['max_tools']} 次工具调用，最后一轮只能作答。",
        encode(catalog),encode(task)])


async def attempt(db, request, trace):
    offline = request['offline']
    env = {'PATH':os.environ['PATH']}
    if not offline:
        env['DEEPSEEK_API_KEY'] = os.environ['DEEPSEEK_API_KEY']
    proc = await asyncio.create_subprocess_exec('node',str(RUNNER/'pi.mjs'),cwd=RUNNER,env=env,
        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,limit=4*1024*1024)
    def reply(obj):
        proc.stdin.write((encode(obj)+'\n').encode())
    def log(event):
        trace.write(encode(dict(at=now(),**event))+'\n')
        trace.flush()

    async def loop():
        log(dict(event='start',**request))
        reply(request)
        while line := await proc.stdout.readline():
            e=json.loads(line)
            log(e)
            if e['event']=='tool':
                result=tool(db,e)
                log(dict(event='result',call=e['call'],result=result))
                reply(result)
            if e['event']=='end':
                return e
        return dict(error='worker_exit')

    try:
        return await asyncio.wait_for(loop(),request['config']['timeout_seconds'])
    except asyncio.TimeoutError:
        return dict(error='timeout')
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.wait()


def parse_answer(text, tid):
    text = re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$','',text.strip())
    data = json.loads(text,object_pairs_hook=unique)
    encode(data)
    if not isinstance(data,dict) or set(data)!={tid} or not isinstance(data[tid],dict):
        raise ValueError('invalid answer envelope')
    return data[tid]


async def run_task(db, task, folder, config, offline):
    tid=task['id']
    directory=folder/tid
    directory.mkdir(exist_ok=True)
    request=dict(id=tid,config=config,offline=offline,prompt=prompt_for(task,db,config))
    for retry in range(config['retries']+1):
        file=directory/f'{time.time_ns()}.jsonl'
        started=time.monotonic()
        with file.open('x',encoding='utf8') as trace:
            try:
                event=await attempt(db,request,trace)
            except asyncio.CancelledError:
                trace.write(encode(dict(event='finished',at=now(),status='interrupted',
                                        seconds=round(time.monotonic()-started,3)))+'\n')
                raise
            state=event.get('error','answered')
            row=dict(id=tid,status=state,http=event.get('status'),trace=file.name)
            if state=='answered':
                try:
                    row['answer']=parse_answer(event['text'],tid)
                except ValueError:
                    row['status']='bad_format'
            trace.write(encode(dict(event='finished',at=now(),status=row['status'],
                                    seconds=round(time.monotonic()-started,3)))+'\n')
        if state not in ('provider','timeout','worker_exit') or row['http'] in (400,401,402,403,404,422):
            break
        if retry<config['retries']:
            await asyncio.sleep(2**(retry+1))
    save(directory/'outcome.json',row)
    return row


def summarize(db,folder,tasks,mode):
    rows=[]
    answers={}
    for task in tasks:
        tid=task['id']
        d=folder/tid
        files=sorted(d.glob('*.jsonl'))
        state=read(d/'outcome.json') if (d/'outcome.json').exists() else {}
        if files and files[-1].name!=state.get('trace'):
            state={'status':'interrupted'}
        if 'answer' in state:
            answers[tid]=state['answer']
        counts=Counter()
        models=set()
        for file in files:
            for line in file.read_text(encoding='utf8').splitlines():
                try:
                    e=json.loads(line)
                except ValueError:
                    continue  # partial last event after hard termination
                if e['event']=='assistant':
                    models.add(e['model'])
                    for k in ('input','output','cacheRead','cacheWrite','totalTokens'):
                        counts[k]+=e['usage'].get(k,0)
                if e['event']=='finished':
                    counts['seconds']+=e['seconds']
                if e['event'] in ('request','tool','tool_error'):
                    counts[e['event']]+=1
        rows.append(dict(id=tid,type=task['type'],http=state.get('http'),status=state.get('status','pending'),
            attempts=len(files),model='|'.join(sorted(models)),**{k:counts[k] for k in
            ('request','tool','tool_error','seconds','input','output','cacheRead','cacheWrite','totalTokens')}))
    report=evaluate(db,answers,BASE)
    for row in rows:
        result=report['results'][row['id']]
        row['passed']=result['passed']
        row['error']=result.get('error','')
        row['evidence_ok']=result.get('evidence_ok',False)
    summary=dict(mode=mode,states=dict(Counter(r['status'] for r in rows)),
        passed=report['passed'],total=len(rows),by_type=report['by_type'],
        pass_rate=report['passed']/len(rows),
        model_metrics=mode=='live',
        metrics={k:report[k] for k in ('mrr','recall_at_k','idea_axis_accuracy','citation_macro_f1')},
        returned_models=sorted({r['model'] for r in rows if r['model']}),
        mean_seconds_per_attempt=sum(r['seconds'] for r in rows)/max(1,sum(r['attempts'] for r in rows)),
        **{k:round(sum(r[k] for r in rows),3) for k in ('attempts','request','tool','tool_error','seconds','input','output','cacheRead','cacheWrite','totalTokens')})
    save(folder/'answers.json',answers)
    save(folder/'report.json',report)
    save(folder/'summary.json',summary)
    with (folder/'tasks.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(encode({k:v for k,v in summary.items() if k not in ('by_type','metrics')}))
    return rows


async def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['offline','live','report'])
    p.add_argument('run_id')
    p.add_argument('--ids',nargs='+')
    p.add_argument('--config',type=Path,default=RUNNER/'config.json')
    p.add_argument('--retry-errors',action='store_true')
    args=p.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]+',args.run_id):
        p.error('use a simple run ID')
    folder=ROOT/'runs'/args.run_id
    lock=folder/'run.json'
    tasks=read(BASE/'tasks/public.json')
    if set(args.ids or [])-{t['id'] for t in tasks}:
        p.error('unknown task ID')
    db=load()
    folder.mkdir(exist_ok=True,parents=True)
    guard=(folder/'.lock').open('a')
    try:
        fcntl.flock(guard,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        p.error('run ID already in use')
    if args.mode=='report':
        if not lock.exists():
            p.error('run does not exist')
        previous=read(lock)
        if snapshot(previous['config'],previous['mode'])['hashes']!=previous['hashes']:
            p.error('source snapshot changed; use original checkout')
        summarize(db,folder,tasks,previous['mode'])
        return
    if args.mode=='live' and not os.getenv('DEEPSEEK_API_KEY','').strip():
        p.error('DEEPSEEK_API_KEY is required for live mode')
    config=read(args.config)
    if config.get('thinking') != 'off':
        p.error('This project is configured for thinking=off')
    defaults=read(RUNNER/'config.json')
    if (set(config)!=set(defaults) or config['base_url']!='https://api.deepseek.com'
        or config['model']!='deepseek-flash' or config['target']!='DeepSeek-V4.1-Flash-1214'
        or not 0<=config['temperature']<=2
        or any(type(config[k]) is not int or config[k]<1 for k in
               ('timeout_seconds','max_turns','max_tools','max_tokens'))
        or type(config['retries']) is not int or not 0<=config['retries']<=5):
        p.error('invalid runner configuration')
    for name,version in read(RUNNER/'package.json')['dependencies'].items():
        package=RUNNER/'node_modules'/name/'package.json'
        if not package.exists() or read(package)['version']!=version:
            p.error('install locked dependencies with npm ci --prefix runner --ignore-scripts')
    current=snapshot(config,args.mode)
    if lock.exists():
        saved=read(lock)
        if any(saved[k]!=v for k,v in current.items()):
            p.error('mode, configuration, code or data changed; choose a new run ID')
    else:
        save(lock,dict(started=now(),**current))
    try:
        for task in tasks:
            tid=task['id']
            if args.ids and tid not in args.ids:
                continue
            checkpoint=folder/tid/'outcome.json'
            if checkpoint.exists():
                old=read(checkpoint)
                latest=max(checkpoint.parent.glob('*.jsonl'),default=None)
                if latest is not None and old['trace']==latest.name and (
                    not args.retry_errors or old['status'] not in ('provider','timeout','worker_exit')):
                    continue
            row=await run_task(db,task,folder,config,args.mode=='offline')
            print(tid,row['status'],row['http'] or '',flush=True)
            if row['status'] in ('provider','worker_exit','timeout'):
                raise SystemExit('provider or worker error; inspect trace before --retry-errors')
    finally:
        summarize(db,folder,tasks,args.mode)


if __name__=='__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        raise SystemExit('Interrupted; rerun with the same ID to resume.')
