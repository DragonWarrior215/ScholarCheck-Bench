import io
import json
import runpy
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from scholarcheck.__main__ import unique
from scholarcheck.evaluation import score as score_idea
from scholarcheck.provenance import _read, evaluate, main, score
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
        self.assertFalse(self.check(['A'], [], ['A:1', 'A:2'])['passed'])
        self.gold['sets'].append(['A:2'])
        self.assertTrue(self.check(['A'], [], ['A:1', 'A:2'])['passed'])

    def test_partial_alternatives_cannot_be_combined(self):
        self.db.spans.add('B:2')
        self.gold['sets'][1] = ['A:2', 'B:2']
        row = self.check(['A', 'B'], [], ['A:1', 'B:2'])
        self.assertFalse(row['evidence_ok'])
        self.assertEqual(row['f1'], 1)

    def test_invalid_answers_do_not_hide_missing_negatives(self):
        answer = dict(sources=self.gold['sources'], evidence=self.gold['sets'][0])
        for pred in [None, 0, [], {}, dict(answer, limit=100), dict(answer, evidence=None),
                     dict(answer, evidence=[{}]), dict(answer, sources={'x': [], 'y': None})]:
            with self.subTest(pred=pred):
                row = score(self.task, self.gold, pred, self.db)
                self.assertIn('error', row)
                self.assertFalse(row['passed'] or row['evidence_ok'])
                self.assertEqual((row['correct'], row['relevant']), (0, 2))
                expected = 2 if isinstance(pred, dict) and pred.get('sources') == answer['sources'] else 0
                self.assertEqual(row['retrieved'], expected)
                self.assertIsNone(row['false_positive_rate'])
                self.assertEqual(row['negative_coverage'], 0)
                self.assertEqual(row['negative_failure_rate'], 1)
        self.task['limit'] = 0
        self.gold = dict(sources={'x': [], 'y': []}, sets=[[]])
        self.assertTrue(self.check([], [], [])['passed'])
        self.assertEqual(self.check([], ['A'], [])['negative_failure_rate'], 0.5)

    def test_invalid_row_preserves_declared_pairs_and_alarms_once(self):
        for y in (['B', 'A'], ['B', 'A', 'A'], ['B', 'A', {}], ['B', 'unknown']):
            row = self.check(['A'], y, ['bad'])
            self.assertIn('error', row)
            self.assertEqual((row['correct'], row['retrieved'], row['relevant']), (0, 3, 2))
            self.assertEqual((row['false_alarms'], row['negatives']), (1, 1))
            self.assertEqual(row['negative_failure_rate'], 1)

    def test_exhaustive_small_corpus(self):
        def subsets(items):
            return [list(c) for n in range(len(items) + 1) for c in combinations(sorted(items), n)]

        choices = subsets(self.db.docs)
        for x, y, refs in product(choices, choices, subsets(self.db.spans)):
            row = self.check(x, y, refs)
            valid = len(refs) <= 2
            support = (valid and 'B:1' in refs and len(refs) == 2
                       and set(x + y) == self.db.docs)
            self.assertEqual(row['passed'], support and len(x) == 2 and not y)
            self.assertEqual(row['evidence_ok'], support)
            self.assertEqual(row['false_alarms'], int(bool(y)))
            self.assertEqual(row['retrieved'], len(x) + len(y))
            self.assertAlmostEqual(row['f1'], 2 * len(x) * valid / (2 + len(x) + len(y)))
            self.assertEqual(row['negative_failure_rate'], int(bool(y) or not valid))

    def test_invalid_metadata_and_redundant_groups(self):
        for paragraphs in [None, {}, [], {'': 'x'}, {'x': ' '}, {'x': []}, {1: 'text'}]:
            with self.subTest(paragraphs=paragraphs), self.assertRaises(ValueError):
                score(dict(self.task, paragraphs=paragraphs), self.gold, {}, self.db)
        for task in [None, [], {}, dict(self.task, type='idea'), dict(self.task, id=''),
                     dict(self.task, prompt=[]), dict(self.task, prompt='  ')]:
            with self.assertRaises(ValueError):
                score(task, self.gold, {}, self.db)
        with self.assertRaises(ValueError):
            score(self.task, None, {}, self.db)
        for groups in [[['A:1'], ['A:1', 'A:2']], [['A:1', 'A:2'], ['A:2', 'A:1']],
                       [['A:1', 'A:1']], [['B:1']], [[{}]], [None], 'A:1']:
            gold = dict(sources={'x': ['A'], 'y': []}, sets=groups)
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                score(self.task, gold, None, self.db)

    def test_malformed_manifest_is_never_silently_skipped(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'tasks').mkdir()
            (root / 'gold').mkdir()
            for tasks, keys in [
                ([], {}), ({}, {}), ([None], {}), ([{}], {}), ([self.task], []),
                ([self.task], {}), ([self.task, self.task], {'C1': self.gold}),
                ([dict(self.task, id=[])], {}), ([dict(self.task, id=' ')], {' ': {}}),
                ([dict(self.task, type='idea')], {'C1': {}}),
                ([self.task, dict(id='other', type='provenencee')], {'C1': self.gold, 'other': {}}),
            ]:
                (root / 'tasks/public.json').write_text(json.dumps(tasks), encoding='utf-8')
                (root / 'gold/keys.json').write_text(json.dumps(keys), encoding='utf-8')
                with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                    evaluate(self.db, {}, root)

    def test_file_errors_and_strict_json(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'input.json'
            stderr = io.StringIO()
            with patch.object(sys, 'argv', ['provenance', str(path)]), redirect_stderr(stderr), \
                    patch('scholarcheck.provenance.load', return_value=self.db), \
                    self.assertRaises(SystemExit) as caught:
                main()
            self.assertEqual(caught.exception.code, 2)
            self.assertNotIn(str(path), stderr.getvalue())
            for raw in [b'{"x":{"p":[],"p":[]}}', b'NaN', b'Infinity', b'-Infinity',
                        b'\xff', b'{', b'[' * 5000]:
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    _read(path)
            path.write_text('{}', encoding='utf-8-sig')
            self.assertEqual(_read(path), {})
            with patch('json.loads', side_effect=RecursionError), self.assertRaises(ValueError):
                _read(path)

    def test_cli_handles_load_errors_without_tracebacks(self):
        for error in (OSError('private details'), ValueError('corpus snapshot mismatch')):
            stderr = io.StringIO()
            with patch.object(sys, 'argv', ['provenance', 'answers.json']), redirect_stderr(stderr), \
                    patch('scholarcheck.provenance.load', side_effect=error), \
                    self.assertRaises(SystemExit) as caught:
                main()
            self.assertEqual(caught.exception.code, 2)
            self.assertNotIn('private details', stderr.getvalue())
            self.assertNotIn('Traceback', stderr.getvalue())

    def test_micro_average_and_missing_in_mixed_batch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = [self.task, dict(self.task, id='C2'), dict(id='D1', type='idea'),
                     dict(id='B1', type='fields'), dict(id='B2', type='integration')]
            keys = dict(C1=self.gold, C2=dict(sources={'x': ['A'], 'y': []}, sets=[['A:1']]),
                        D1={}, B1={'fields': {}}, B2={})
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
            self.assertEqual(result['total_negatives'], 2)
            self.assertEqual(result['negative_coverage'], 0.5)
            self.assertEqual(result['negative_failure_rate'], 0.5)
            self.assertEqual(result['valid_rate'], 0.5)
            self.assertEqual(result['evidence_passed'], 1)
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

    def test_public_schema_and_private_alignment(self):
        main = _read(BASE / 'gold/keys.json')
        # A merged manifest may already contain our own batch.
        used = {r for tid, key in main.items() if tid not in self.tasks
                for group in key.get('sets', []) for r in group}
        paragraphs = set()
        for tid, task in self.tasks.items():
            with self.subTest(tid=tid):
                idea = tid == 'D107'
                key = self.keys[tid]
                self.assertEqual(task['type'], 'idea' if idea else 'provenance')
                self.assertEqual(set(task), {'id', 'type', 'limit', 'prompt',
                                             'paper' if idea else 'paragraphs'})
                self.assertTrue(task['prompt'].strip() and key['rationale'].strip())
                self.assertEqual(task['limit'], 2 if idea else 3)
                self.assertIn(self.good[tid]['evidence'], key['sets'])
                for example in (self.good[tid], self.bad[tid]):
                    expected = {'paper', 'axes', 'evidence'} if idea else {'sources', 'evidence'}
                    self.assertEqual(set(example), expected)
                refs = {r for group in key['sets'] for r in group}
                # A107 asks for the batching method + COCO gains; D107 compares
                # the same implementation with an industrial time-series idea.
                shared = {'2103.14030v2:p005b021'} if idea and 'A107' in main else set()
                self.assertEqual(used & refs, shared)
                if shared:
                    self.assertTrue(shared <= set(main['A107']['sets'][0]))
                    self.assertNotEqual(main['A107']['sets'], key['sets'])
                used.update(refs)
                for ref in refs:
                    self.assertTrue(self.db.spans[ref].strip())
                if not idea:
                    values = task['paragraphs']
                    self.assertEqual(list(values), [f'p{i+1}' for i in range(len(values))])
                    for body in values.values():
                        self.assertNotIn(body, paragraphs)
                        paragraphs.add(body)
                        self.assertNotRegex(body, r'[A-Za-z0-9]|工单|排班|租户|夜班|工作日')

    def test_evidence_scope_and_claim_anchors(self):
        # Check the snapshot independently of the reference predictions.
        anchors = {
            'C104': [(1, 'quantization constants'), (1, 'prompt ensembling')],
            'C105': [(4, 'IsNext'), (4, 'aggregate sequence representation')],
            'C106': [(4, 'disambiguation pages'), (4, 'document encoder (and index) fixed'),
                     (4, '250 word pieces')],
            'C107': [(4, 'symmetric cross entropy'), (4, 'only a linear projection')],
            'C108': [],
            'C109': [(4, 'pre-defined heuristic'), (4, 'interrupt the decoding'),
                     (4, 'sparse reward signal')],
            'C110': [(8, 'varying T'), (16, 'varying T'), (4, 'Vote across states')],
            'D107': [(5, 'cyclic-shifting'), (5, 'semantic segmentation')],
        }
        for tid, checks in anchors.items():
            refs = {r for group in self.keys[tid]['sets'] for r in group}
            matched = set()
            for page, phrase in checks:
                hits = {r for r in refs if f':p{page:03}b' in r and phrase in self.db.spans[r]}
                self.assertEqual(len(hits), 1, (tid, phrase))
                matched.update(hits)
            self.assertEqual(matched, refs)

    def test_all_negative_paragraphs_and_misplaced_sources(self):
        for tid, row in self.reference['results'].items():
            task, key = self.tasks[tid], self.keys[tid]
            self.assertEqual(row['false_alarms'], 0)
            for pid, papers in key['sources'].items():
                with self.subTest(tid=tid, pid=pid):
                    replacements = [] if papers else list(self.db.docs)
                    sources = dict(key['sources'], **{pid: replacements})
                    pred = dict(self.good[tid], sources=sources)
                    changed = score(task, key, pred, self.db)
                    self.assertNotIn('error', changed)
                    self.assertFalse(changed['passed'])
                    self.assertEqual(changed['false_alarms'], int(not papers))
                    self.assertEqual(changed['correct'], row['correct'] - len(papers))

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
        self.assertEqual(report['negative_coverage'], 3 / 5)
        self.assertEqual(report['negative_failure_rate'], 2 / 5)

    def test_corrupting_negative_evidence_cannot_improve_scores(self):
        batch = BASE / 'batches/C'
        answers = dict(self.good, C108=self.bad['C108'])
        before = evaluate(self.db, answers, batch)
        answers['C108'] = dict(answers['C108'], evidence=['unknown'])
        after = evaluate(self.db, answers, batch)
        self.assertEqual(after['invalid'], 1)
        for field in ('retrieved', 'precision', 'f1', 'false_alarms', 'false_positive_rate',
                      'negative_failure_rate'):
            self.assertEqual(after[field], before[field])

    def test_cli_and_complete_abstention(self):
        batch = BASE / 'batches/C'
        stdout = io.StringIO()
        args = ['provenance', str(batch / 'examples/reference.json'), '--batch', str(batch)]
        with patch.object(sys, 'argv', args), redirect_stdout(stdout), \
                patch('scholarcheck.real.load', return_value=self.db), patch.dict(sys.modules):
            sys.modules.pop('scholarcheck.provenance')
            runpy.run_module('scholarcheck.provenance', run_name='__main__')
        self.assertEqual(json.loads(stdout.getvalue()), self.reference)
        report = evaluate(self.db, {}, batch)
        self.assertEqual((report['invalid'], report['passed'], report['relevant']), (7, 0, 14))
        self.assertEqual((report['negative_coverage'], report['negative_failure_rate']), (0, 1))
        self.assertIsNone(report['false_positive_rate'])

    def test_alternative_block_must_support_the_claim(self):
        key = self.keys['C110']
        self.assertEqual(len(key['sets']), 2)
        # Same papers, but only defaults, a generic caption or out-of-scope abstracts.
        for refs in [
            ['2203.11171v4:p004b008', '2305.10601v2:p004b001'],
            ['2203.11171v4:p008b018', '2305.10601v2:p004b001'],
            ['2203.11171v4:p001b006', '2305.10601v2:p001b010'],
            [*key['sets'][0], '2203.11171v4:p001b006'],
        ]:
            pred = dict(self.good['C110'], evidence=refs)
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
