import unittest

from catalogue import Search
from conversation import turn, change_draft
from interpretation_provider import PROPERTIES, project_operations


class AccuracyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()

    def test_approximate_counts_keep_products_but_wait_for_confirmation(self):
        for text, sku in [
            ('Bghit entre jouj et khmsa savon Novobac', '2102'),
            ('Environ ٩ seringues BD 0,5 ml', '4579'),
            ('Une dizaine de lotion Cystiphane', '630'),
        ]:
            with self.subTest(text=text):
                row, = self.index.interpret(text)
                self.assertIsNone(row['quantity'])
                self.assertEqual(sku, row['items'][0]['sku'])

    def test_shared_count_and_named_count_do_not_replace_dimensions(self):
        rows = self.index.interpret('Bghit ٣ de chaque : seringues BD noss ml, savon Novobac')
        self.assertEqual([(3, '4579'), (3, '2102')],
                         [(row['quantity'], row['items'][0]['sku']) for row in rows])
        rows = self.index.interpret('Bghit ٣ de chaque : seringues BD noss ml, 7 savon Novobac')
        self.assertEqual([None, 7], [row['quantity'] for row in rows])
        row, = self.index.interpret('Seringues BD noss ml dir lia rb3a menha')
        self.assertEqual((4, '4579'), (row['quantity'], row['items'][0]['sku']))

    def test_source_brand_is_enforced_for_provider_rewrites(self):
        proposal = dict.fromkeys(PROPERTIES)
        proposal.update(source_id=1, action='add', description='huile lavante 1000 ml', quantity=3)
        row, = project_operations(self.index, ['3 huiles lavantes Uriage 1L'], [proposal])
        self.assertTrue(row['review_required'])
        self.assertEqual(['113651'], [item['sku'] for item in row['items']])
        proposal['description'] = 'huile lavante Bioderma 1000 ml'
        row, = project_operations(self.index, ['3 huiles lavantes Uriage 1L'], [proposal])
        self.assertEqual([], row['items'])

    def test_multiturn_operations_and_confirmation(self):
        state = {'cart': {}}
        turn(self.index, state, 'Salam bghit 10 savon Novobac w 5 lotion Cystiphane.')
        ids = [row['id'] for row in state['intentions']]
        _, _, event = turn(self.index, state, 'La Novobac dir ghi 8.')
        self.assertEqual(ids[0], event['operations'][0]['target'])
        turn(self.index, state, 'Zid lia jouj Cystiphane.')
        _, _, event = turn(self.index, state, 'Ajoute-moi 2')
        self.assertNotIn('operations', event)
        self.assertEqual([8, 7], [row['quantity'] for row in state['intentions']])
        self.assertEqual({}, state['cart'])
        _, _, event = turn(self.index, state, 'Safi.')
        self.assertEqual('review', event['action'])
        change_draft(state, {'action':'add', 'choices':[
            {'id':row['id'], 'sku':row['skus'][0], 'quantity':row['quantity']}
            for row in state['intentions']]}, self.index)
        self.assertEqual({'2102':8, '630':7}, state['cart'])

    def test_unknown_brand_only_quantity_and_pending_reference(self):
        state = {'cart': {}}
        turn(self.index, state, 'Bghit 5 CeraVe')
        original, = state['intentions']
        self.assertGreater(original['total'], 1)
        self.assertEqual({}, state['cart'])
        turn(self.index, state, 'Dir ghi tlata')
        self.assertEqual(3, original['quantity'])
        self.assertEqual({}, state['cart'])

    def test_contextual_format_preserves_quantity_and_identity(self):
        for choice in ('1 litre', '100 cl', '1000 ml'):
            with self.subTest(choice=choice):
                state = {'cart': {}}
                turn(self.index, state, 'Bghit 3 huile lavante Uriage')
                row, = state['intentions']
                turn(self.index, state, choice)
                self.assertEqual(['113651'], row['skus'])
                self.assertTrue(row['review_required'])
                self.assertEqual(3, row['quantity'])
                self.assertEqual({}, state['cart'])

    def test_approximate_followup_does_not_change_existing_quantity(self):
        state = {'cart': {}}
        turn(self.index, state, 'Bghit 7 savon Novobac')
        row, = state['intentions']
        turn(self.index, state, 'Dir ghi une centaine')
        self.assertEqual(7, row['quantity'])
        self.assertEqual({}, state['cart'])
