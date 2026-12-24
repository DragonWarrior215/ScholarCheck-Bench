"""Freeze arXiv PDFs into page-local evidence blocks, without network access."""
import hashlib
import json
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path
from .corpus import ROOT

BASE = ROOT/'real'


def extract(file, title):
    raw = subprocess.check_output(['pdftotext','-enc','UTF-8',str(file),'-']).decode()
    pages = raw.rstrip('\f').split('\f')
    stamp = re.search(r'arXiv:\s*([0-9.]+v\d+)\s*\[[^]]+\]\s*(\d+ \w+ \d{4})', pages[0])
    if not stamp or stamp[1].split('v')[0]!=file.stem:
        raise ValueError(f'Check version stamp: {file}')
    pid = stamp[1]
    spans = {}
    for page, body in enumerate(pages,1):
        blocks = []
        for para in re.split(r'\n\s*\n',body):
            text = unicodedata.normalize('NFKC',' '.join(para.split()))
            if not text:
                continue
            while len(text)>1800:
                cut = text.rfind(' ',900,1800)
                if cut<0:
                    cut = 1800
                blocks.append(text[:cut])
                text = text[cut:].strip()
            blocks.append(text)
        for i, text in enumerate(blocks,1):
            spans[f'p{page:03}b{i:03}'] = text
    return dict(id=pid, arxiv=pid, title=title, date=datetime.strptime(stamp[2],'%d %b %Y').date().isoformat(),
                pages=len(pages), url='https://arxiv.org/abs/'+pid,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(), spans=spans)


def build():
    ids = (BASE/'ids.txt').read_text().splitlines()
    titles = (BASE/'titles.txt').read_text().splitlines()
    docs = [extract(BASE/'pdf'/f'{i}.pdf',title) for i,title in zip(ids,titles,strict=True)]
    if len({d['id'] for d in docs})!=len(ids):
        raise ValueError('duplicate ID')
    data = ''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in docs)
    manifest = dict(parser=subprocess.run(['pdftotext','-v'],capture_output=True,text=True).stderr.splitlines()[0],
                    corpus_sha256=hashlib.sha256(data.encode()).hexdigest(),
                    papers=[{k:v for k,v in d.items() if k!='spans'} for d in docs])
    lock = BASE/'manifest.json'
    if lock.exists() and json.loads(lock.read_text())['corpus_sha256']!=manifest['corpus_sha256']:
        raise ValueError('Snapshot changed. Review evidence IDs before creating a new dataset version.')
    lock.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    (BASE/'papers.jsonl').write_text(data)
    lines = ['# 论文索引','', '日期为 PDF 版本日期。页码从文件第一页起算。','']
    for d in docs:
        lines.append(f"- [{d['id']}](pdf/{d['id'].split('v')[0]}.pdf) · {d['title']} · {d['date']} · {d['pages']} 页 · [来源]({d['url']})")
    (BASE/'catalog.md').write_text('\n'.join(lines)+'\n')
    print(len(docs),sum(d['pages'] for d in docs),sum(len(d['spans']) for d in docs))


if __name__=='__main__':
    build()
