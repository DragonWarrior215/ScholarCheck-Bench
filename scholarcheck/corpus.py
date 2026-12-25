"""Local versioned corpus and passage-level BM25."""
import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path
from .vendor.researchstudio import norm_arxiv, norm_doi, title_norm

ROOT = Path(__file__).resolve().parents[1]


def tokens(text):
    words = re.findall(r'[a-z0-9]+|[\u4e00-\u9fff]+', text.lower())
    return [term for word in words for term in (
        [word[i:i+2] for i in range(len(word)-1)] if not word.isascii() and len(word)>1 else [word])]


class Corpus:
    def __init__(self, papers, cutoff=None):
        self.docs, self.spans, self.aliases = {}, {}, {}
        self.df = Counter()
        self.rows = []
        for p in papers:
            published = date.fromisoformat(p['date'])
            if cutoff and published > date.fromisoformat(cutoff):
                continue
            pid = p['id']
            if not re.fullmatch(r'[\w.-]+', pid) or pid in self.docs or not p['spans']:
                raise ValueError(f'Invalid or duplicate document {pid}')
            self.docs[pid] = p
            for key, fn in [('doi', norm_doi), ('arxiv', norm_arxiv), ('title', title_norm)]:
                value = fn(p.get(key))
                if value:
                    self.aliases.setdefault((key,value), []).append(pid)
            for sid, text in p['spans'].items():
                ref = f'{pid}:{sid}'
                self.spans[ref] = text
                counts = Counter(tokens(p['title']+' '+text))
                self.rows.append((pid,ref,counts,sum(counts.values())))
                self.df.update(counts.keys())
        self.avg = sum(row[3] for row in self.rows) / max(1,len(self.rows)) or 1

    def search(self, query, k=5, *, paper=None, offset=0, passages=False):
        if k < 1:
            raise ValueError('k must be positive')
        best = {}
        terms = set_terms(query)
        for pid, ref, counts, length in self.rows:
            if paper and pid != paper:
                continue
            key = ref if passages else pid
            score = 0
            for t in terms:
                f = counts[t]
                idf = math.log((len(self.rows)+1)/(self.df[t]+.5))
                score += idf * f * 2.2 / (f + 1.2*(.25+.75*length/self.avg))
            if score > best.get(key, {}).get('score', 0):
                best[key] = dict(paper=pid, title=self.docs[pid]['title'], evidence=ref,
                                 text=self.spans[ref], score=score)
        return sorted(best.values(), key=lambda x:(-x['score'],x['paper']))[offset:offset+k]


def set_terms(query):
    return sorted(set(tokens(query)))


def load(cutoff=None):
    lines = (ROOT/'corpus/papers.jsonl').read_text(encoding='utf8').splitlines()
    return Corpus([json.loads(line) for line in lines if line.strip()], cutoff)
