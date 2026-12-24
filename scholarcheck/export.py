"""Export an agent-only zip with no private keys or baseline annotations."""
import json
from zipfile import ZipFile, ZIP_DEFLATED
from .corpus import ROOT, load


def public(obj, fields):
    return {k:obj[k] for k in fields if k in obj}


if __name__ == '__main__':
    tasks = json.loads((ROOT/'tasks/public.json').read_text())
    docs = load().docs.values()
    with ZipFile(ROOT/'runs/agent.zip','w',ZIP_DEFLATED) as archive:
        archive.write(ROOT/'FORMAT.md','FORMAT.md')
        archive.writestr('tasks.json',json.dumps([public(t,['id','type','prompt','paper','k','limit'])
                                                  for t in tasks],ensure_ascii=False,indent=2))
        archive.writestr('papers.jsonl',''.join(json.dumps(public(d,['id','title','date','spans']),
                                                           ensure_ascii=False)+'\n' for d in docs))
