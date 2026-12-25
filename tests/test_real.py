import json
import unittest
from hashlib import sha256
from scholarcheck.real import BASE, load, locate
from scholarcheck.evaluation import evaluate


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        cls.answers = json.loads((BASE/'examples/reference.json').read_text())
        cls.tasks = json.loads((BASE/'tasks/public.json').read_text())
        cls.keys = json.loads((BASE/'gold/keys.json').read_text())

    def test_sources(self):
        self.assertEqual(len(self.db.docs),24)
        for pid,d in self.db.docs.items():
            path = BASE/'pdf'/(pid.split('v')[0]+'.pdf')
            self.assertEqual(sha256(path.read_bytes()).hexdigest(),d['sha256'])
            self.assertEqual({int(k[1:4]) for k in d['spans']},set(range(1,d['pages']+1)))

    def test_references(self):
        report = evaluate(self.db,self.answers,BASE)
        self.assertEqual(report['passed'],len(self.tasks))
        for tid,g in self.keys.items():
            if tid.startswith(('B','C')):
                continue
            for group in g['sets']:
                for ref in group:
                    self.assertTrue(locate(self.db,ref)['text'])
                pred = dict(self.answers[tid],evidence=group)
                self.assertEqual(evaluate(self.db,{tid:pred},BASE)['passed'],1)

    def test_wrong_evidence_and_missing(self):
        for tid,answer in self.answers.items():
            wrong = 'unknown:p001b001'
            result = evaluate(self.db,{tid:dict(answer,evidence=[wrong])},BASE)
            self.assertEqual(result['passed'],0)
            self.assertEqual(result['total'],len(self.tasks))

    def test_wrong_conclusion(self):
        for tid,answer in self.answers.items():
            bad = dict(answer)
            if tid.startswith('E'):
                bad['label'] = 'support' if bad['label']!='support' else 'contradict'
            elif tid.startswith('D'):
                bad['axes'] = dict(answer['axes'],mechanism='match' if answer['axes']['mechanism']!='match' else 'differ')
            elif tid.startswith('B'):
                bad['fields'] = {}
            elif tid.startswith('C'):
                bad['sources'] = {}
            else:
                bad['ranked'] = []
            self.assertEqual(evaluate(self.db,{tid:bad},BASE)['passed'],0)

    def test_search(self):
        hits = self.db.search('paged optimizers quantized finetuning',3)
        self.assertIn('2305.14314v1',[h['paper'] for h in hits])
