"""Release checks for the public 50-task snapshot and private scoring."""
import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scholarcheck.__main__ import unique
from scholarcheck.evaluation import evaluate
from scholarcheck.real import BASE, export_bundle, load


def read(path):
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        cls.tasks = read(BASE/'tasks/public.json')
        cls.good = read(BASE/'examples/reference.json')
        cls.keys = read(BASE/'gold/keys.json')

    def test_manifest(self):
        expected = {f'{p}{i}' for p, n in zip('ABCDE', [10,5,10,15,10])
                    for i in range(101,101+n)}
        self.assertEqual(expected, set(self.good))
        self.assertEqual(expected, set(self.keys))
        self.assertEqual(expected, {t['id'] for t in self.tasks})
        report = evaluate(self.db, self.good, BASE)
        self.assertEqual(report['total'], 50)
        self.assertEqual(report['passed'], 50)
        self.assertEqual({k:v['passed'] for k,v in report['by_type'].items()},
                         dict(retrieval=10,fields=5,provenance=10,idea=15,citation=10))
        self.assertEqual(Counter(t['type'] for t in self.tasks),
                         {k:v['total'] for k,v in report['by_type'].items()})

    def test_batches_and_counterexamples(self):
        master = {t['id']:t for t in self.tasks}
        wrong = {}
        for b in 'ABCD':
            root = BASE/'batches'/b
            batch = read(root/'examples/reference.json')
            bad = read(root/'examples/wrong.json')
            self.assertEqual(set(batch),set(bad))
            self.assertEqual(evaluate(self.db,batch,root)['passed'],8)
            self.assertFalse(wrong.keys() & bad.keys())
            wrong.update(bad)
            for task in read(root/'tasks/public.json'):
                self.assertEqual(master[task['id']],task)
            self.assertEqual(batch,{i:self.good[i] for i in batch})
            self.assertEqual(read(root/'gold/keys.json'),{i:self.keys[i] for i in batch})
        report = evaluate(self.db,wrong,BASE)
        self.assertEqual(len(wrong),32)
        self.assertEqual(report['passed'],0)
        self.assertEqual(sum(v['missing'] for v in report['by_type'].values()),18)
        for tid in wrong:
            self.assertNotIn('error',report['results'][tid])

    def test_alternate_evidence_and_budget(self):
        ans = deepcopy(self.good['A101'])
        ans['evidence'] = ['2002.08909v1:p008b016']
        self.assertEqual(evaluate(self.db,{'A101':ans},BASE)['passed'],1)
        ans['evidence'].append('2002.08909v1:p004b011')
        self.assertEqual(evaluate(self.db,{'A101':ans},BASE)['passed'],0)

    def test_missing_null_and_tolerance(self):
        for key in ['unit','value']:
            bad = deepcopy(self.good['B101'])
            del bad['fields']['qlora_gpt3_param_ratio'][key]
            self.assertEqual(evaluate(self.db,{'B101':bad},BASE)['passed'],0)
        for value,expected in [(10.7,1),(10.701,0)]:
            pred = deepcopy(self.good['B101'])
            pred['fields']['lora_throughput_gain']['value'] = value
            self.assertEqual(evaluate(self.db,{'B101':pred},BASE)['passed'],expected)
        for number in (float('nan'),float('inf'),10**400):
            bad = deepcopy(self.good['B101'])
            bad['fields']['lora_throughput_gain']['value'] = number
            self.assertEqual(evaluate(self.db,{'B101':bad},BASE)['passed'],0)

    def test_export(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'public.zip'
            export_bundle(path)
            with ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(sorted(archive.namelist()),
                                 ['FORMAT.md','manifest.json','papers.jsonl','public.json'])
                self.assertEqual(json.loads(archive.read('public.json')), self.tasks)
                for t in self.tasks:
                    self.assertLessEqual(set(t),{'id','prompt','type','k','paper','fields','paragraphs','limit'})
                    self.assertIn(t['type'],archive.read('FORMAT.md').decode())
                self.assertEqual(archive.read('papers.jsonl'),(BASE/'papers.jsonl').read_bytes())

    def test_zero_answers(self):
        report = evaluate(self.db,{},BASE)
        self.assertEqual(report['passed'],0)
        self.assertEqual(sum(v['missing'] for v in report['by_type'].values()),50)
        with self.assertRaises(ValueError):
            evaluate(self.db,{'A999':{}},BASE)
