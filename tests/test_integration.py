import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scholarcheck.corpus import Corpus
from scholarcheck.integration import _read, evaluate, score
from scholarcheck.real import BASE, load

PAPERS = [
    {'id': 'P01.v1', 'date': '2024-01-01', 'title': 'Paper One',
     'spans': {'p001b001': 'alpha value is 10 percent', 'p001b002': 'alt text ten percent'}},
    {'id': 'P02.v2', 'date': '2024-02-01', 'title': 'Paper Two',
     'spans': {'p002b001': 'beta uses 4 GB of memory'}},
]

TASK = {'id': 'T1', 'type': 'fields', 'prompt': 'x', 'limit': 2,
        'fields': ['f1', 'f2']}

GOLD = {'fields': {
    'f1': {'sources': ['P01.v1'], 'value': 10, 'unit': '%', 'tolerance': 0.5,
           'sets': [['P01.v1:p001b001'], ['P01.v1:p001b002']]},
    'f2': {'sources': [], 'value': None, 'unit': None, 'tolerance': 0,
           'sets': [[]]},
}}

REF = {'fields': {
    'f1': {'sources': ['P01.v1'], 'value': 10, 'unit': '%',
           'evidence': ['P01.v1:p001b001']},
    'f2': {'sources': [], 'value': None, 'unit': None, 'evidence': []},
}, 'evidence': ['P01.v1:p001b001']}


def clone(value):
    return json.loads(json.dumps(value))


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Corpus(PAPERS)

    def test_reference(self):
        result = score(TASK, GOLD, REF, self.db)
        self.assertTrue(result['passed'])
        self.assertTrue(result['evidence_ok'])
        self.assertEqual(result['correct'], 2)

    def test_alternative_evidence(self):
        pred = clone(REF)
        pred['fields']['f1']['evidence'] = ['P01.v1:p001b002']
        pred['evidence'] = ['P01.v1:p001b002']
        self.assertTrue(score(TASK, GOLD, pred, self.db)['passed'])

    def test_tolerance_boundary(self):
        pred = clone(REF)
        pred['fields']['f1']['value'] = 10.4
        self.assertTrue(score(TASK, GOLD, pred, self.db)['passed'])
        pred['fields']['f1']['value'] = 10.6
        self.assertFalse(score(TASK, GOLD, pred, self.db)['passed'])

    def test_wrong_unit(self):
        pred = clone(REF)
        pred['fields']['f1']['unit'] = '倍'
        result = score(TASK, GOLD, pred, self.db)
        self.assertFalse(result['passed'])
        self.assertFalse(result['fields']['f1']['unit_ok'])

    def test_missing_one_paper(self):
        gold = clone(GOLD)
        gold['fields']['f1'] = {'sources': ['P01.v1', 'P02.v2'], 'value': 10,
                                'unit': '%', 'tolerance': 0.5,
                                'sets': [['P01.v1:p001b001', 'P02.v2:p002b001']]}
        pred = clone(REF)
        result = score(TASK, gold, pred, self.db)
        self.assertFalse(result['passed'])
        self.assertFalse(result['fields']['f1']['sources_ok'])

    def test_cross_paper_joint(self):
        gold = clone(GOLD)
        gold['fields']['f1'] = {'sources': ['P01.v1', 'P02.v2'], 'value': 14,
                                'unit': '%', 'tolerance': 0.5,
                                'sets': [['P01.v1:p001b001', 'P02.v2:p002b001']]}
        pred = clone(REF)
        pred['fields']['f1'] = {'sources': ['P01.v1', 'P02.v2'], 'value': 14.2,
                                'unit': '%',
                                'evidence': ['P01.v1:p001b001', 'P02.v2:p002b001']}
        pred['evidence'] = ['P01.v1:p001b001', 'P02.v2:p002b001']
        self.assertTrue(score(TASK, gold, pred, self.db)['passed'])

    def test_negative_false_alarm(self):
        pred = clone(REF)
        pred['fields']['f2'] = {'sources': ['P01.v1'], 'value': 10, 'unit': '%',
                                'evidence': ['P01.v1:p001b001']}
        result = score(TASK, GOLD, pred, self.db)
        self.assertFalse(result['passed'])
        self.assertEqual(result['false_alarms'], 1)

    def test_evidence_reuse_and_union(self):
        task = dict(TASK, fields=['f1', 'f2', 'f3'])
        gold = clone(GOLD)
        gold['fields']['f3'] = {'sources': ['P01.v1'], 'value': 10, 'unit': '%',
                                'tolerance': 0.5, 'sets': [['P01.v1:p001b001']]}
        pred = clone(REF)
        pred['fields']['f3'] = {'sources': ['P01.v1'], 'value': 10, 'unit': '%',
                                'evidence': ['P01.v1:p001b001']}
        self.assertTrue(score(task, gold, pred, self.db)['passed'])

    def test_top_evidence_must_equal_union(self):
        pred = clone(REF)
        pred['evidence'] = ['P01.v1:p001b001', 'P02.v2:p002b001']
        result = score(TASK, GOLD, pred, self.db)
        self.assertFalse(result['passed'])
        self.assertFalse(result['evidence_ok'])

    def test_orphan_field_evidence_invalid(self):
        pred = clone(REF)
        pred['fields']['f1']['evidence'] = ['P02.v2:p002b001']
        result = score(TASK, GOLD, pred, self.db)
        self.assertFalse(result['passed'])
        self.assertIn('error', result)

    def test_missing_or_extra_field(self):
        pred = clone(REF)
        del pred['fields']['f2']
        self.assertIn('error', score(TASK, GOLD, pred, self.db))
        pred = clone(REF)
        pred['fields']['f9'] = pred['fields']['f2']
        self.assertIn('error', score(TASK, GOLD, pred, self.db))

    def test_excess_evidence_invalid(self):
        pred = clone(REF)
        pred['fields']['f1']['evidence'] = ['P01.v1:p001b001', 'P01.v1:p001b002']
        pred['evidence'] = ['P01.v1:p001b001', 'P01.v1:p001b002']
        self.assertIn('error', score(dict(TASK, limit=1), GOLD, pred, self.db))

    def test_mismatched_gold_evidence(self):
        gold = clone(GOLD)
        gold['fields']['f1']['sets'] = [['P02.v2:p002b001']]
        with self.assertRaises(ValueError):
            score(TASK, gold, REF, self.db)

    def test_evaluate_batch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'tasks').mkdir()
            (root / 'gold').mkdir()
            (root / 'tasks/public.json').write_text(json.dumps([TASK]), encoding='utf-8')
            (root / 'gold/keys.json').write_text(json.dumps({'T1': GOLD}), encoding='utf-8')
            report = evaluate(self.db, {'T1': REF}, root)
            self.assertEqual(report['passed'], 1)
            missing = evaluate(self.db, {}, root)
            self.assertEqual(missing['invalid'], 1)
            self.assertEqual(missing['passed'], 0)


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        cls.root = BASE / 'batches/B'
        cls.reference = _read(cls.root / 'examples/reference.json')
        cls.wrong = _read(cls.root / 'examples/wrong.json')
        cls.tasks = _read(cls.root / 'tasks/public.json')
        cls.keys = _read(cls.root / 'gold/keys.json')

    def test_reference_passes(self):
        report = evaluate(self.db, self.reference, self.root)
        self.assertEqual(report['passed'], report['total'])
        self.assertEqual(report['invalid'], 0)

    def test_wrong_fails_without_invalid(self):
        report = evaluate(self.db, self.wrong, self.root)
        self.assertEqual(report['passed'], 0)
        self.assertEqual(report['invalid'], 0)
        row = report['results']['B101']
        self.assertFalse(row['fields']['lora_param_budget']['unit_ok'])
        self.assertFalse(row['fields']['lora_throughput_gain']['value_ok'])
        self.assertTrue(row['fields']['qlora_dq_bits']['evidence_ok'])
        self.assertEqual(row['false_alarms'], 1)
        row2 = report['results']['B102']
        self.assertFalse(row2['fields']['dpr_nq_em_k10']['value_ok'])
        self.assertFalse(row2['fields']['dpr_realm_docs_ratio']['sources_ok'])
        self.assertTrue(row2['fields']['rag_nq_oob_accuracy']['value_ok'])
        self.assertEqual(row2['false_alarms'], 1)
        row3 = report['results']['B103']
        self.assertFalse(row3['fields']['sc_gsm8k_gain']['unit_ok'])
        self.assertFalse(row3['fields']['zscot_gsm8k_gain']['value_ok'])
        self.assertTrue(row3['fields']['tot_game24_gain']['value_ok'])
        self.assertEqual(row3['false_alarms'], 1)
        row4 = report['results']['B104']
        self.assertFalse(row4['fields']['react_webshop_gain']['unit_ok'])
        self.assertFalse(row4['fields']['react_reflexion_gain_sum']['value_ok'])
        self.assertTrue(row4['fields']['reflexion_humaneval_pass1']['value_ok'])
        self.assertEqual(row4['false_alarms'], 1)
        row5 = report['results']['B105']
        self.assertFalse(row5['fields']['prefix_xsum_01_gap']['value_ok'])
        self.assertFalse(row5['fields']['adalora_rte_gain']['unit_ok'])
        self.assertTrue(row5['fields']['prefix_xsum_full_rouge']['value_ok'])
        self.assertEqual(row5['false_alarms'], 1)

    def test_gold_evidence_exists(self):
        ids = {task['id'] for task in self.tasks}
        self.assertEqual(ids, set(self.keys))
        for task in self.tasks:
            if task['type'] != 'fields':
                continue
            gold = self.keys[task['id']]
            self.assertEqual(set(gold['fields']), set(task['fields']))
            for field in gold['fields'].values():
                for group in field['sets']:
                    for ref in group:
                        self.assertIn(ref, self.db.spans)
