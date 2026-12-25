import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scholarcheck.real import load
from scholarcheck.run import RUNNER, parse_answer, read, run_task, tool


class PiRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load()
        cls.config = read(RUNNER/'config.json')
        cls.task = {'id':'A101','prompt':'offline check'}

    def test_scope(self):
        pid = '2002.08909v1'
        hits = tool(self.db,dict(name='search', args=dict(query='stale',paper=pid)))
        self.assertTrue(hits)
        self.assertTrue(all(h['paper']==pid for h in hits))
        ref = pid+':p004b011'
        block = tool(self.db,dict(name='evidence',args={'ref':ref}))
        page = tool(self.db,dict(name='page',args=dict(paper=pid,page=4,block=11)))
        self.assertEqual(block['text'],page['blocks'][ref])

    def test_answer_envelope(self):
        self.assertEqual(parse_answer('{"A101":{}}','A101'),{})
        for raw in ['{"A101":{},"A101":{}}','{"A102":{}}','{"A101":{"x":NaN}}','[]']:
            with self.assertRaises(ValueError):
                parse_answer(raw,'A101')

    def test_retry_policy(self):
        for status,n in [(401,1),(429,2)]:
            with self.subTest(status=status), tempfile.TemporaryDirectory() as d:
                with patch('scholarcheck.run.attempt',return_value=dict(error='provider',status=status)) as call, \
                     patch('scholarcheck.run.asyncio.sleep'):
                    asyncio.run(run_task(self.db,self.task,Path(d),self.config,True))
                    self.assertEqual(call.await_count,n)

    @unittest.skipUnless((RUNNER/'node_modules/@earendil-works/pi-agent-core').exists(),'npm ci --prefix runner first')
    def test_sdk_and_trace(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            config=dict(self.config,max_turns=2)
            with patch.dict('os.environ',DEEPSEEK_API_KEY='test-secret-do-not-record'):
                row=asyncio.run(run_task(self.db,self.task,folder,config,True))
            self.assertEqual(row['status'],'answered')
            trace=(folder/'A101'/row['trace']).read_text()
            self.assertNotIn('test-secret-do-not-record',trace)
            records=[json.loads(line) for line in trace.splitlines()]
            for item in records:
                if item['event']=='request':
                    self.assertEqual(item['thinking'],'disabled')
                    self.assertNotIn('effort',item)
            budget=[item for item in records if item['event']=='budget']
            self.assertEqual([item['final'] for item in budget],[False,True])
            self.assertFalse(budget[-1]['tools_available'])
            self.assertEqual(budget[-1]['format'],'json_object')
            events=[item['event'] for item in records]
            self.assertEqual(events.count('request'),2)
            self.assertEqual(events.count('result'),1)
            self.assertEqual(events.count('response'),2)

    @unittest.skipUnless((RUNNER/'node_modules/@earendil-works/pi-agent-core').exists(),'npm ci --prefix runner first')
    def test_low_payload(self):
        config=json.loads((RUNNER/'low.json').read_text())
        self.assertEqual(config, dict(json.loads((RUNNER/'config.json').read_text()),thinking='low'))
        with tempfile.TemporaryDirectory() as d:
            row=asyncio.run(run_task(self.db,self.task,Path(d),dict(config,max_turns=2),True))
            self.assertEqual(row['status'],'answered')
            records=[json.loads(line) for line in (Path(d)/'A101'/row['trace']).read_text().splitlines()]
            self.assertEqual([(r['thinking'],r['effort']) for r in records if r['event']=='request'],
                             [('enabled','low')]*2)
            self.assertFalse(any('reasoning_content' in r or 'request_id' in r and r['event']=='request' for r in records))
