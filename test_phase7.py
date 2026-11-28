import unittest
from catalogue import Search
from interpretation_provider import PROPERTIES, ProposalError, validate_proposals
from resolution_assist import candidate_packet, verify_archived_hint
from server import validate_state

class ResolutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()

    def test_source_corruption_repair_and_dimensions_need_review(self):
        self.assertEqual('117332',self.index.find('Arnixx gel arnica 30 ml')['items'][0]['sku'])
        line, = self.index.interpret('Sediplast blanc perforé 1m sur 10 cm 2')
        self.assertEqual((2,'0453',True),(line['quantity'],line['items'][0]['sku'],line['review_required']))
        line, = self.index.interpret('Sediplast blanc perforé 1m sur 11 cm 2')
        self.assertNotIn('0453',{item['sku'] for item in line['items']})

    def test_ambiguity_cannot_acquire_an_external_sku(self):
        local = self.index.interpret('2 minoxidil 5%')
        packet = candidate_packet(local,0)
        self.assertIsNone(verify_archived_hint(packet,'0312',2))
        self.assertIsNone(verify_archived_hint(packet,'0132',3))
        self.assertTrue(verify_archived_hint(packet,'0132',2)['review_required'])

    def test_validator_identifies_distinct_rejection_rules(self):
        add = {**dict.fromkeys(PROPERTIES),'source_id':1,'action':'add','description':'Savon','quantity':1}
        for edit, rule in [
            ({**add,'source_id':2,'target_id':1},'add_has_target'),
            ({**add,'source_id':2,'action':'set','target_id':1,'quantity':None},'missing_count'),
            ({**add,'source_id':2,'action':'set'},'missing_target'),
        ]:
            with self.subTest(rule=rule), self.assertRaises(ProposalError) as raised:
                validate_proposals({'operations':[add,edit]},2)
            self.assertEqual(rule,raised.exception.diagnostic['rule'])

    def test_draft_notes_do_not_allow_invalid_cart_items(self):
        body = {'cart':{},'favorites':[],'lists':[],'bulk':'gel inconnu',
                'bulk_notes':[{'source':'gel inconnu','paused':True,'quantity':3}]}
        result = validate_state(body,self.index.products,{'cart':{}})
        self.assertEqual(3,result['bulk_notes'][0]['quantity'])
        body['cart'] = {'unresolved':3}
        with self.assertRaises(ValueError):
            validate_state(body,self.index.products,{'cart':{}})

class ReviewTests(unittest.TestCase):
    def test_decisions_are_append_only_and_catalogue_validated(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import resolution_review as review
        with TemporaryDirectory() as directory:
            queue = Path(directory)/'queue.jsonl'
            queue.write_text(json.dumps({'id':'T001','input':'Test original'})+'\n')
            with patch.object(review,'QUEUE',queue), patch.object(review,'STORE',Path(directory)/'review.sqlite3'):
                body = {'case':'T001','reviewer':'Test','meaning':'Test interpretation',
                        'notes':'Test notes','candidates':['0132'],'quantity':2,'decision':'ambiguous'}
                products = {'0132':{'sku':'0132','name':'Test product'}}
                review.record_review(body,products)
                review.record_review({**body,'decision':'quantity_unclear','quantity':None},products)
                with self.assertRaises(ValueError):
                    review.record_review({**body,'candidates':['132']},products)
                with self.assertRaises(ValueError):
                    review.record_review({**body,'aliases':['autre nom'],
                                          'clarification_required':False},products)
                result = review.load_review('T001')
                self.assertEqual('Test original',result['case']['input'])
                self.assertEqual(['ambiguous','quantity_unclear'],[entry['decision'] for entry in result['events']])
                verified = review.record_review({**body,'decision':'approve',
                    'aliases':['autre nom'],'identifying_attributes':'Format vérifié',
                    'clarification_required':False},products)
                self.assertEqual(['autre nom'],verified['events'][-1]['assessment']['aliases'])
