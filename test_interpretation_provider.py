from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from catalogue import Search
from enrichment_sample import create_schema, extract, review
from interpretation_provider import (
    PROPERTIES, ProposalError, ProviderConfig, route_interpretation, validate_proposals,
)

def operation(source_id=1, action='add', **fields):
    return {**dict.fromkeys(PROPERTIES), 'source_id':source_id, 'action':action, **fields}

class ProviderSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()
        cls.config = ProviderConfig('ai')

    def test_invalid_context_quantity_and_unaccounted_fragments(self):
        invalid = [
            [operation(description='Savon Novobac',quantity=True)],
            [operation(action='set',target_id=1,quantity=3)],
            [operation(description='2102',quantity=2)],
            [operation(description='Savon Novobac',quantity=10000)],
            [],
        ]
        for operations in invalid:
            with self.subTest(operations=operations), self.assertRaises(ProposalError):
                validate_proposals({'operations':operations},1)

    def test_failed_projection_reports_safe_stage_and_source_indexes(self):
        text = '2 Savon Novobac, finalement 3'
        plans = [
            operation(action='information',description='Savon Novobac'),
            operation(source_id=2,action='set',target_id=1,quantity=3),
        ]
        with patch('interpretation_provider.OpenAIInterpreter.propose',return_value=(plans,{})):
            result = route_interpretation(self.index,text,self.config)
        self.assertEqual('deterministic',result['route'])
        self.assertEqual({'stage':'operation_execution','code':'target_pending',
                          'source_id':2,'target_id':1},result['diagnostic'])
        self.assertEqual(3,result['lines'][0]['quantity'])

    def test_provider_failure_and_long_orders_keep_local_result(self):
        with patch('interpretation_provider.OpenAIInterpreter.propose',
                   side_effect=ProposalError('provider unavailable')) as propose:
            short = route_interpretation(self.index,'3 Savon Novobac',self.config)
            self.assertEqual(('deterministic','provider_failure'),(short['route'],short['fallback']))
            long = route_interpretation(self.index,'\n'.join(['3 Savon Novobac']*50),self.config)
            self.assertEqual('remote_batch_limit',long['fallback'])
            self.assertEqual(50,len(long['lines']))
            self.assertEqual(1,propose.call_count)

    def test_proposals_never_preselect_and_conflict_needs_review(self):
        text = '3 Savon Novobac'
        for quantity in (3,4):
            with self.subTest(quantity=quantity), patch('interpretation_provider.OpenAIInterpreter.propose',
                return_value=([operation(description='Savon Novobac',quantity=quantity)],{})):
                result = route_interpretation(self.index,text,self.config)
                line, = result['lines']
                self.assertTrue(line['review_required'])
                self.assertEqual('2102',line['items'][0]['sku'])
                self.assertEqual(quantity != 3,result['disagreement'])
                self.assertEqual('clarification' if quantity != 3 else None,line['pending'])

    def test_source_measurements_and_known_conditions_are_preserved(self):
        text = '2 seringues insuline BD 0,5 ml ila kayn'
        with patch('interpretation_provider.OpenAIInterpreter.propose', return_value=(
            [operation(description='Seringue BD insuline 1 ml',quantity=2)],{}
        )):
            line, = route_interpretation(self.index,text,self.config)['lines']
        self.assertEqual('condition',line['pending'])
        self.assertFalse(any(product['sku'] == '4581' for product in line['items']))

    def test_volumes_and_concentrations_remain_distinct(self):
        for query, forbidden in [('huile lavante Uriage 1 litre','108336'),
                                 ('Minoxidil Condor spray 5%','0312'),
                                 ('Minoxidil Condor spray 5%','312')]:
            with self.subTest(query=query,forbidden=forbidden):
                result = self.index.find(query)
                self.assertTrue(result['items'])
                self.assertNotIn(forbidden,{item['sku'] for item in result['items']})

class EnrichmentTests(unittest.TestCase):
    def test_cache_provenance_and_review_history(self):
        with TemporaryDirectory() as temporary, closing(sqlite3.connect(Path(temporary)/'cache.sqlite3')) as db:
            create_schema(db)
            sample = [('syringes',{'sku':'0001','name':'SERINGUE SELECT 2.5 CC'})]
            self.assertEqual((1,0),extract(db,sample,1))
            self.assertEqual((0,1),extract(db,sample,1))
            source_hash, = db.execute('SELECT source_hash FROM extraction').fetchone()
            review(db,'0001',source_hash,'approved','local reviewer')
            review(db,'0001',source_hash,'rejected','second reviewer')
            self.assertEqual(['approved','rejected'],[row[0] for row in db.execute(
                'SELECT decision FROM review ORDER BY id')])
