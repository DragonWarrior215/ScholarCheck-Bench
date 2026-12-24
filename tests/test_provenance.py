import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from scholarcheck.__main__ import unique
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
        self.assertEqual(self.check([], ['A'], ['A:1'])['false_positive_rate'], 0.5)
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


class PilotTests(unittest.TestCase):
    def test_c104(self):
        db = load()
        batch = BASE / 'batches/C'
        def result(name):
            raw = (batch / 'examples' / name).read_text(encoding='utf-8')
            return evaluate(db, json.loads(raw, object_pairs_hook=unique), batch)['results']['C104']

        self.assertTrue(result('reference.json')['passed'])
        wrong = result('wrong.json')
        self.assertFalse(wrong['passed'])
        self.assertTrue(wrong['evidence_ok'])
        self.assertEqual(wrong['f1'], 0.5)
        self.assertEqual(wrong['false_positive_rate'], 1)
