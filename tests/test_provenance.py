import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from scholarcheck.__main__ import unique
from scholarcheck.evaluation import score as score_idea
from scholarcheck.provenance import evaluate, score
from scholarcheck.real import BASE, load


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.db = SimpleNamespace(docs={'A', 'B'}, spans={'A:1', 'A:2', 'B:1'})
        self.task = dict(id='C1', type='provenance', limit=2, paragraphs={'x': 'one', 'y': 'two'})
        self.gold = dict(sources={'x': ['A', 'B'], 'y': []}, sets=[['A:1', 'B:1'], ['A:2', 'B:1']])

    def check(self, x, y, evidence):
        pred = dict(sources={'x': x, 'y': y}, evidence=evidence)
        return score(self.task, self.gold, pred, self.db)

    def test_alternative_evidence_and_order(self):
        row = self.check(['B', 'A'], [], ['B:1', 'A:2'])
        self.assertTrue(row['passed'])
        self.assertEqual(row['f1'], 1)
        self.assertEqual(row['false_positive_rate'], 0)

    def test_partial_and_empty(self):
        row = self.check(['A'], [], ['A:1'])
        self.assertEqual(row['precision'], 1)
        self.assertEqual(row['recall'], 0.5)
        self.assertAlmostEqual(row['f1'], 2 / 3)
        row = self.check([], [], [])
        self.assertFalse(row['passed'])
        self.assertEqual(row['f1'], 0)
        self.assertEqual(row['negatives'], 1)

    def test_two_wrong_papers_count_as_one_false_alarm(self):
        row = self.check(['A', 'B'], ['A', 'B'], ['A:1', 'B:1'])
        self.assertEqual(row['precision'], 0.5)
        self.assertEqual(row['recall'], 1)
        self.assertEqual(row['false_alarms'], 1)
        self.assertFalse(row['passed'])

    def test_all_negative_and_no_negative(self):
        self.gold = dict(sources={'x': [], 'y': []}, sets=[[]])
        self.assertTrue(self.check([], [], [])['passed'])
        wrong = self.check([], ['A'], ['A:1'])
        self.assertEqual(wrong['false_positive_rate'], 0.5)
        self.assertFalse(wrong['evidence_ok'])
        self.assertFalse(self.check([], [], ['A:1'])['passed'])
        self.gold = dict(sources={'x': ['A'], 'y': ['A']}, sets=[['A:1']])
        row = self.check(['A'], ['A'], ['A:1'])
        self.assertTrue(row['passed'])
        self.assertIsNone(row['false_positive_rate'])

    def test_evidence_is_required_for_strict_pass(self):
        for refs in ([], ['A:1']):
            row = self.check(['A', 'B'], [], refs)
            self.assertFalse(row['passed'])
            self.assertEqual(row['f1'], 1)
        self.assertFalse(self.check(['A'], [], ['A:1', 'B:1'])['evidence_ok'])
        self.gold['sets'] = [['A:1']]
        with self.assertRaises(ValueError):
            self.check([], [], [])

    def test_single_sentence_paragraphs_share_one_evidence_budget(self):
        self.task.update(limit=1, paragraphs={'x': 'First sentence.', 'y': 'Second sentence.'})
        self.gold = dict(sources={'x': ['A'], 'y': ['A']}, sets=[['A:1']])
        row = self.check(['A'], ['A'], ['A:1'])
        self.assertTrue(row['passed'])
        self.assertEqual(row['correct'], 2)
        self.assertIn('error', self.check(['A'], ['A'], ['A:1', 'A:2']))
        self.gold['sets'] = [['A:1', 'A:2']]
        with self.assertRaises(ValueError):
            self.check(['A'], ['A'], ['A:1'])

    def test_invalid_submissions(self):
        for sources, refs in [
            (['A', 'A'], []), (['Z'], []), ([{}], []), ('A', []),
            (['A'], ['A:0']), (['A'], ['A:1', 'A:1']), (['A', 'B'], ['A:1', 'A:2', 'B:1'])
        ]:
            with self.subTest(sources=sources, refs=refs):
                self.assertIn('error', self.check(sources, [], refs))
        for sources in ({'x': []}, {'x': [], 'y': [], 'z': []}):
            row = score(self.task, self.gold, dict(sources=sources, evidence=[]), self.db)
            self.assertIn('error', row)
        with self.assertRaises(ValueError):
            json.loads('{"C1": {}, "C1": {}}', object_pairs_hook=unique)

    def test_invalid_task_or_key_is_not_a_prediction_error(self):
        for limit in (-1, True, 2.5, None):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                score(dict(self.task, limit=limit), self.gold, None, self.db)
        for gold in ({}, dict(self.gold, sets=[]), dict(self.gold, sets=[['A:1', 'B:1'], []])):
            with self.subTest(gold=gold), self.assertRaises(ValueError):
                score(self.task, gold, None, self.db)

    def test_extra_paper_cannot_validate_its_own_evidence(self):
        self.gold = dict(sources={'x': ['A'], 'y': []}, sets=[['A:1']])
        row = self.check(['A'], ['B'], ['A:1', 'B:1'])
        self.assertFalse(row['evidence_ok'])
        self.assertEqual(row['false_alarms'], 1)
        self.assertTrue(self.check(['A'], [], ['A:1', 'A:2'])['passed'])

    def test_micro_average_and_missing_in_mixed_batch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = [self.task, dict(self.task, id='C2'), dict(id='D1', type='idea'),
                     dict(id='B1', type='integration')]
            keys = dict(C1=self.gold, C2=dict(sources={'x': ['A'], 'y': []}, sets=[['A:1']]),
                        D1={}, B1={'fields': {}})
            for file, data in [('tasks/public.json', tasks), ('gold/keys.json', keys)]:
                (root / file).parent.mkdir()
                (root / file).write_text(json.dumps(data), encoding='utf-8')
            pred = dict(C1=dict(sources=self.gold['sources'], evidence=self.gold['sets'][0]),
                        D1={}, B1=dict(fields={}, evidence=[]))
            result = evaluate(self.db, pred, root)
            self.assertEqual(set(result['results']), {'C1', 'C2'})
            self.assertEqual((result['total'], result['passed'], result['invalid']), (2, 1, 1))
            self.assertEqual(result['results']['C2']['error'], 'missing')
            self.assertAlmostEqual(result['recall'], 2 / 3)
            self.assertEqual(result['negatives'], 1)
            with self.assertRaises(ValueError):
                evaluate(self.db, {'unknown': {}}, root)


class MemberCBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        batch = BASE / 'batches/C'

        def read(name):
            return json.loads((batch / name).read_text(encoding='utf-8'), object_pairs_hook=unique)

        cls.tasks = {t['id']: t for t in read('tasks/public.json')}
        cls.keys = read('gold/keys.json')
        cls.good = read('examples/reference.json')
        cls.bad = read('examples/wrong.json')
        cls.reference = evaluate(cls.db, cls.good, batch)
        cls.wrong = evaluate(cls.db, cls.bad, batch)

    def test_batch_coverage_and_alternative_evidence(self):
        provenance = {f'C{i}' for i in range(104, 111)}
        self.assertEqual(set(self.reference['results']), provenance)
        for data in (self.tasks, self.keys, self.good, self.bad):
            self.assertEqual(set(data), provenance | {'D107'})
        for tid, task in self.tasks.items():
            key = self.keys[tid]
            scorer = score if tid in provenance else score_idea
            for group in key['sets']:
                with self.subTest(tid=tid, group=group):
                    pred = dict(self.good[tid], evidence=group)
                    self.assertTrue(scorer(task, key, pred, self.db)['passed'])
                    for ref in group:
                        incomplete = dict(pred, evidence=[r for r in group if r != ref])
                        self.assertFalse(scorer(task, key, incomplete, self.db)['passed'])

    def test_reference_pairs_and_negatives(self):
        report = self.reference
        self.assertEqual((report['passed'], report['invalid']), (7, 0))
        self.assertEqual((report['correct'], report['retrieved'], report['relevant']), (14, 14, 14))
        self.assertEqual((report['f1'], report['negatives'], report['false_positive_rate']), (1, 5, 0))
        self.assertTrue(report['results']['C108']['passed'])
        self.assertEqual(report['results']['C109']['correct'], 3)

    def test_missing_negative_task_is_not_an_explicit_empty_answer(self):
        partial = self.good.copy()
        del partial['C108']
        report = evaluate(self.db, partial, BASE / 'batches/C')
        self.assertEqual(report['results']['C108']['error'], 'missing')
        self.assertEqual((report['passed'], report['invalid'], report['negatives']), (6, 1, 3))
        self.assertEqual(report['f1'], 1)

    def test_alternative_block_must_support_the_claim(self):
        key = self.keys['C110']
        self.assertEqual(len(key['sets']), 2)
        # The first-page introduction's car example lacks the sampling rule.
        pred = dict(self.good['C110'], evidence=['2203.11171v4:p001b009', '2305.10601v2:p001b010'])
        row = score(self.tasks['C110'], key, pred, self.db)
        self.assertEqual(row['f1'], 1)
        self.assertFalse(row['evidence_ok'])
        self.assertFalse(row['passed'])

    def test_wrong_predictions_are_valid_but_fail(self):
        report = self.wrong
        self.assertEqual((report['passed'], report['invalid']), (0, 0))
        self.assertEqual((report['correct'], report['retrieved'], report['relevant']), (9, 16, 14))
        self.assertAlmostEqual(report['f1'], 0.6)
        self.assertEqual(report['false_positive_rate'], 4 / 5)
        rows = report['results']
        self.assertEqual(rows['C104']['f1'], 0.5)
        self.assertEqual(rows['C104']['false_positive_rate'], 1)
        self.assertEqual(rows['C105']['f1'], 1)
        self.assertFalse(rows['C105']['evidence_ok'])
        self.assertEqual(rows['C106']['recall'], 2 / 3)
        self.assertEqual(rows['C107']['false_alarms'], 1)
        self.assertEqual(rows['C108']['false_alarms'], 2)
        self.assertFalse(rows['C108']['evidence_ok'])
        for tid in ('C104', 'C109', 'C110'):
            self.assertTrue(rows[tid]['evidence_ok'])
            self.assertLess(rows[tid]['f1'], 1)

    def test_d107_uses_existing_idea_scorer(self):
        task, key = self.tasks['D107'], self.keys['D107']
        self.assertEqual(task['paper'], key['paper'])
        self.assertTrue(score_idea(task, key, self.good['D107'], self.db)['passed'])
        row = score_idea(task, key, self.bad['D107'], self.db)
        self.assertFalse(row['passed'])
        self.assertTrue(row['paper_ok'] and row['evidence_ok'])
        self.assertEqual(row['axis_accuracy'], 0.75)
        self.assertFalse(row['axes']['mechanism'])
