from contextlib import closing
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from ai_usage import Limits, Ledger, UsageLimit, dashboard, estimated_microusd, token_usage
from catalogue import migrate, connect
from interpretation_provider import OpenAIInterpreter, ProviderConfig, ProposalError, PROPERTIES
from server import SimulatedOrders, save_workspace, validate_state

class AccountingTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/'test.sqlite3'
        migrate(self.path)
        self.limits = Limits(1_000_000,1_000_000,12,24_000,4_000)
        self.ledger = Ledger(self.limits,self.path)
        self.config = ProviderConfig('ai','gpt-6.2-sol','synthetic-test-key')

    def test_cost_includes_total_output_once(self):
        usage = token_usage({'input_tokens':1000,'output_tokens':100,
                            'input_tokens_details':{'cached_tokens':300,'cache_write_tokens':100},
                            'output_tokens_details':{'reasoning_tokens':70}})
        self.assertEqual(2480,estimated_microusd(self.config.model,usage))

    def test_reservation_is_shared_and_persists_unknown_usage(self):
        ledger = Ledger(replace(self.limits,daily=15_000),self.path)
        first,_ = ledger.start('scope','gpt-6.2-sol','low',b'a')
        second,_ = ledger.start('scope','gpt-6.2-sol','low',b'b')
        attempt = ledger.reserve(first,1,'gpt-6.2-sol',100,1000)
        ledger.settle(attempt,'gpt-6.2-sol','failed',100)
        with self.assertRaises(UsageLimit):
            ledger.reserve(second,1,'gpt-6.2-sol',100,1000)
        with self.assertRaises(UsageLimit):
            ledger.start('scope','gpt-6.2-sol','low',b'a')

    def test_experiment_budget_and_attempt_caps_persist_across_ledger_instances(self):
        first = Ledger(self.limits,self.path,experiment=('phase6-test:',1,500000))
        second = Ledger(self.limits,self.path,experiment=('phase6-test:',1,500000))
        one,_ = first.start('phase6-test:case','gpt-6.2-sol','low',b'first')
        two,_ = second.start('phase6-test:case','gpt-6.2-sol','low',b'second')
        first.reserve(one,1,'gpt-6.2-sol',100,1000)
        with self.assertRaises(UsageLimit):
            second.reserve(two,1,'gpt-6.2-sol',100,1000)
        limited = Ledger(self.limits,self.path,experiment=('phase6-test:',32,1))
        with self.assertRaises(UsageLimit):
            limited.reserve(two,1,'gpt-6.2-sol',100,1000)

    def test_retry_and_cache_do_not_duplicate_provider_calls(self):
        operation = {**dict.fromkeys(PROPERTIES),'source_id':1,'action':'add',
                     'description':'Savon Novobac','quantity':2}
        payload = {'status':'completed','usage':{'input_tokens':1000,'output_tokens':100},
                   'output':[{'type':'message','content':[{'type':'output_text',
                              'text':json.dumps({'operations':[operation]})}]}]}
        response = BytesIO(json.dumps(payload).encode())
        response.headers = {'x-request-id':'request-test'}
        error = HTTPError('https://api.openai.com/v1/responses',429,'rate-limited',{},BytesIO())
        with patch('interpretation_provider.urlopen',side_effect=[error,response]) as transport:
            provider = OpenAIInterpreter(self.config,'scope',self.ledger)
            _,usage = provider.propose(['2 Savon Novobac'])
            self.assertEqual(1,usage['retries'])
            _,again = provider.propose(['2 Savon Novobac'])
            self.assertTrue(again['cache_hit'])
            self.assertEqual(2,transport.call_count)
            request = json.loads(transport.call_args.args[0].data)
            self.assertEqual({'effort':'low'},request['reasoning'])
            self.assertEqual('gpt-6.2-sol',request['model'])
            self.assertFalse(request['store'])
        with closing(connect(self.path)) as db:
            self.assertEqual([('http_429',0),('completed',3000)],[tuple(row) for row in db.execute(
                'SELECT status,cost_microusd FROM ai_attempts ORDER BY attempt')])
            self.assertIn(b'gpt-6.2-sol',dashboard(db))

    def test_network_timeout_is_not_retried(self):
        with patch('interpretation_provider.urlopen',side_effect=TimeoutError) as transport:
            provider = OpenAIInterpreter(self.config,'scope',self.ledger)
            with self.assertRaises(ProposalError):
                provider.propose(['2 Savon Novobac'])
            self.assertEqual(1,transport.call_count)

    def test_simulated_order_cannot_attach_another_workspaces_session(self):
        with closing(connect(self.path)) as db, db:
            db.executemany('INSERT INTO workspaces(token) VALUES (?)',[('first',),('second',)])
        identifier,_ = self.ledger.start('first','gpt-6.2-sol','low',b'request')
        self.ledger.finish(identifier,'accepted',{})
        draft = {'cart':{'2102':2},'favorites':[],'lists':[],'bulk':'','ai_sessions':[identifier]}
        products = {'2102':{'sku':'2102','name':'Savon'}}
        with closing(connect(self.path)) as db, db:
            with self.assertRaises(ValueError):
                validate_state(draft,products,{'cart':{}},db,'second')
            state = validate_state(draft,products,{'cart':{}},db,'first')
            save_workspace(db,'first',0,state)
            result = SimulatedOrders.confirm(db,'first',1,products)
            row = db.execute('SELECT order_id,session_id FROM ai_confirmations').fetchone()
            self.assertEqual((result,identifier),tuple(row))
