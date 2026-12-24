import json
import unittest
from scholarcheck.corpus import ROOT, Corpus, load
from scholarcheck.baseline import solve, compare, verify
from scholarcheck.evaluation import evaluate
from scholarcheck.vendor.scifact import contains_evidence


class Framework(unittest.TestCase):
    def setUp(self):
        self.db = load()
        self.answers = json.loads((ROOT/'examples/reference.json').read_text())

    def test_reference(self):
        self.assertEqual(evaluate(self.db,self.answers)['passed'],6)

    def test_public_rules(self):
        tasks = json.loads((ROOT/'tasks/public.json').read_text())
        outputs = {t['id']:solve(t,self.db) for t in tasks}
        self.assertEqual(outputs['A01']['ranked'][0],'P01.v1')
        self.assertEqual(evaluate(self.db,outputs)['passed'],len(tasks))

    def test_duplicate_passage(self):
        self.assertEqual({r['paper'] for r in self.db.search('两个小矩阵')},{'P01.v1','P03.v1'})

    def test_date(self):
        self.assertEqual(list(load('2024-02-01').docs),['P01.v1'])

    def test_alias_collision(self):
        db = Corpus([dict(id=str(i),title='Same',date='2024-01-01',doi=f'10.1/{i}',
                          spans={'S1':'hello'}) for i in range(2)])
        self.assertEqual(db.aliases['title','same'],['0','1'])

    def test_wrong_source(self):
        self.answers['D01']['evidence'][1]='P03.v1:S2'
        self.assertEqual(evaluate(self.db,self.answers)['passed'],5)

    def test_duplicate_rank(self):
        self.answers['A01']['ranked']=['P01.v1']*2
        self.assertEqual(evaluate(self.db,self.answers)['mrr'],0)

    def test_missing(self):
        self.assertEqual(evaluate(self.db,{})['passed'],0)

    def test_alternative(self):
        self.assertTrue(contains_evidence({'a','c'},[{'a','b'},{'c'}]))

    def test_partial(self):
        result=compare({'mechanism':'low_rank|sparse'},self.db.docs['P01.v1'])
        self.assertEqual(result['axes']['mechanism'],'partial')

    def test_zero_denominator(self):
        result=verify(dict(metric='x',mode='relative',value=1),
                      dict(id='a',metrics={'x':dict(before=0,after=2,refs=['T'])}))
        self.assertEqual(result['label'],'insufficient')

    def test_invalid_evidence(self):
        for refs in [[],['P01.v1:T1'],['unknown'],['P01.v1:T1']*3]:
            self.answers['E01']['evidence']=refs
            self.assertFalse(evaluate(self.db,self.answers)['results']['E01']['passed'])

    def test_wrong_unit(self):
        self.answers['E01']['label']='support'
        self.assertLess(evaluate(self.db,self.answers)['citation_macro_f1'],1)
