import unittest
from unittest.mock import patch

from catalogue import Search, normalize
from interpretation_provider import (
    PROPERTIES, ProposalError, ProviderConfig, project_operations, route_interpretation, validate_proposals,
)
from order_state import DraftState, Operation

class ProductIntentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.search = Search.load()

    def test_unidentified_products_keep_corrections_and_stable_ids(self):
        rows = self.search.interpret('Bghit 5 dyal dak gel CeraVe li khder, la dir ghi 3, w zid lia 7 lotion Cystiphane.')
        self.assertEqual([1,2],[row['mention_id'] for row in rows])
        self.assertEqual([3,7],[row['quantity'] for row in rows])
        self.assertEqual([],rows[0]['items'])
        self.assertEqual(['630'],[item['sku'] for item in rows[1]['items']])
        self.assertEqual('la dir ghi 3',rows[0]['edits'][0]['source'])
        row, = self.search.interpret('Bghit 10 dyal dak shampooing li nsit smito, la dir ghi 6.')
        self.assertEqual((6,[]),(row['quantity'],row['items']))

    def test_darija_send_me_prefix_preserves_quantity_and_product_weight(self):
        from conversation import turn
        from structured_order import StructuredOrders

        text = 'Salam 3afak sift li 6 dyal stick invisible isdin 10g'
        order = text + '\n12 savon mustela bébé 100g\n5 svr spirial spray 75ml'
        engine = StructuredOrders(self.search)
        self.addCleanup(engine.close)
        for value in (text, order):
            result = route_interpretation(self.search, value, ProviderConfig('deterministic'))
            draft = {'cart':{}, 'intentions':[]}
            turn(self.search, draft, value, structured=engine)
            for rows in (result['lines'], draft['intentions']):
                row = rows[0]
                self.assertEqual((row['original'], row['query'], row['quantity']),
                                 (text, 'stick invisible isdin 10g', 6))
                self.assertEqual(row.get('skus') or [item['sku'] for item in row['items']],
                                 ['116537'])
            self.assertEqual([row['quantity'] for row in draft['intentions']],
                             [6] if value == text else [6,12,5])
            self.assertEqual(draft['cart'], {})
        row, = self.search.interpret('Salam 3afak sift li stick invisible isdin 10g')
        self.assertIsNone(row['quantity'])

    def test_operations_keep_pending_conditions_and_invalidate_stale_candidates(self):
        state = DraftState(normalize)
        row = {'query':'Gel inconnu','quantity':2,'pending':'condition','items':[]}
        state.append(row)
        self.assertTrue(state.edit(Operation('increment','zid 3',3,target_id=1)))
        self.assertEqual((5,'condition'),(row['quantity'],row['pending']))
        self.assertTrue(state.edit(Operation('refine','le grand',target_id=1,detail='grand format')))
        self.assertEqual(([],0),(row['items'],row['total']))
        self.assertTrue(state.edit(Operation('set','annule',0,target_id=1)))
        self.assertEqual('cancelled',row['pending'])
        self.assertFalse(state.edit(Operation('set','remets 2',2,target_id=1)))

    def test_schema_version_and_pending_review(self):
        operations = [
            {**dict.fromkeys(PROPERTIES),'source_id':1,'action':'add','description':'Savon Novobac','quantity':2},
            {**dict.fromkeys(PROPERTIES),'source_id':2,'action':'exclude','target_id':1,'exclusions':'sans coffret'},
        ]
        with self.assertRaises(ProposalError):
            validate_proposals({'operations':operations},2)
        ordered = validate_proposals({'operations':operations},2,2)
        row, = project_operations(self.search,['2 savons Novobac','sans coffret'],ordered)
        self.assertEqual(('clarification',[],True),(row['pending'],row['items'],row['review_required']))

    def test_hybrid_disagreement_preserves_local_projection(self):
        operations = [{**dict.fromkeys(PROPERTIES),'source_id':1,'action':'add',
                       'description':'Savon Novobac','quantity':4}]
        with patch('interpretation_provider.OpenAIInterpreter.propose',return_value=(operations,{})):
            # The local recovery for the price note intentionally requests review.
            result = route_interpretation(self.search,'3 savon Novobac à 15 DH',
                                          ProviderConfig('hybrid'))
        self.assertEqual('local_disagreement',result['fallback'])
        self.assertEqual(3,result['lines'][0]['quantity'])
        self.assertEqual(4,result['alternative_lines'][0]['quantity'])

    def test_dimensions_label_recovers_candidate_without_preselection(self):
        result = self.search.find('Sediplast blanc perforé, dimensions 1 m × 10 cm')
        self.assertTrue(result['review_required'])
        self.assertIn('0453',{product['sku'] for product in result['items']})
        wrong = self.search.find('Sediplast blanc perforé, dimensions 1 m × 11 cm')
        self.assertNotIn('0453',{product['sku'] for product in wrong['items']})
