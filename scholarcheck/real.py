"""CLI for the real-paper track. The public export never contains labels."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from .corpus import Corpus, ROOT
from .__main__ import unique

BASE = ROOT/'real'


def load():
    raw = (BASE/'papers.jsonl').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=json.loads((BASE/'manifest.json').read_text())['corpus_sha256']:
        raise ValueError('corpus snapshot mismatch')
    return Corpus([json.loads(line) for line in raw.splitlines()])


def locate(db, ref):
    pid, sid = ref.split(':')
    page = int(re.fullmatch(r'p(\d+)b\d+',sid)[1])
    pdf = BASE/'pdf'/(pid.split('v')[0]+'.pdf')
    return dict(evidence=ref,page=page,text=db.spans[ref],
                local=pdf.as_uri()+f'#page={page}',source=f'https://arxiv.org/pdf/{pid}#page={page}')


def export_bundle(path):
    path.parent.mkdir(exist_ok=True)
    with ZipFile(path,'w',ZIP_DEFLATED) as z:
        for name in ['FORMAT.md','tasks/public.json','papers.jsonl','manifest.json']:
            z.write(BASE/name,Path(name).name)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd',required=True)
    s = sub.add_parser('search')
    s.add_argument('query')
    s.add_argument('--paper')
    s.add_argument('-k',type=int,default=5)
    sub.add_parser('locate').add_argument('ref')
    sub.add_parser('evaluate').add_argument('file',type=Path)
    sub.add_parser('export')
    args = p.parse_args()
    db = load()
    if args.cmd=='evaluate':
        from .evaluation import evaluate
        out = evaluate(db,json.loads(args.file.read_text(),object_pairs_hook=unique),BASE)
    elif args.cmd=='locate':
        if args.ref not in db.spans:
            p.error('unknown evidence ID')
        out = locate(db,args.ref)
    elif args.cmd=='export':
        path = ROOT/'runs/real-agent.zip'
        export_bundle(path)
        out = str(path)
    elif args.paper:
        if args.paper not in db.docs:
            p.error('unknown paper')
        words = args.query.casefold().split()
        refs = [args.paper+':'+s for s,t in db.docs[args.paper]['spans'].items()
                if all(w in t.casefold() for w in words)]
        out = [locate(db,r) for r in refs[:args.k]]
    else:
        out = db.search(args.query,args.k)
    print(json.dumps(out,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
