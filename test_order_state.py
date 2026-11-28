import json
from pathlib import Path
import unittest

from catalogue import Search, normalize
from order_state import DraftState, Operation

class OperationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.search = Search.load()

    def test_named_edits_target_stable_mentions(self):
        for greeting in ('', 'Salam, ', 'Bonjour, '):
            with self.subTest(greeting=greeting):
                rows = self.search.interpret(greeting +
                    'Bghit 12 savon Novobac, zid 5 Cystiphane lotion, '
                    'la Novobac dir ghi 8, w Cystiphane zid 2.')
                self.assertEqual([(1,8),(2,7)], [(row['mention_id'],row['quantity']) for row in rows])
                self.assertEqual([1,2], [row['edits'][0]['target_id'] for row in rows])

    def test_ambiguous_edit_and_underflow_preserve_quantities(self):
        state = DraftState(normalize)
        for quantity, query in [(2,'CeraVe gel 236 ml'), (3,'CeraVe gel 473 ml')]:
            state.append({'quantity':quantity,'query':query,'pending':None,'items':[{}]})
        self.assertFalse(state.edit(Operation('set','CeraVe, mets-en cinq',5,'CeraVe')))
        self.assertEqual([2,3], [row['quantity'] for row in state.rows])
        self.assertTrue(all(row['pending']=='clarification' for row in state.rows))
        state.rows[0]['pending'] = None
        self.assertFalse(state.edit(Operation('decrement','retire 5 du 236 ml',5,'236 ml')))
        self.assertEqual(2,state.rows[0]['quantity'])

    def test_quantity_regressions(self):
        for phrase, expected in [
            ('Bghit 100 savon Novobac, non 10, pardon, 12 finalement',12),
            ('3 savon Novobac + 4 savon Novobac - 2 savon Novobac',5),
        ]:
            with self.subTest(phrase=phrase):
                row, = self.search.interpret(phrase)
                self.assertEqual(('2102',expected,None),(row['items'][0]['sku'],row['quantity'],row['pending']))

    def test_product_name_only_orders_preserve_positions(self):
        fixtures = Path('tests/fixtures/natural-language.jsonl')
        fixture = next(row for row in map(json.loads,fixtures.read_text().splitlines()) if row['id'] == 'H098')
        mentions = fixture['input'].splitlines()[1:101]
        for count in (1,5,10,20,50,100):
            with self.subTest(count=count):
                rows = self.search.interpret('\n'.join(mentions[:count]))
                self.assertEqual(list(range(1,count+1)),[row['mention_id'] for row in rows])
                self.assertEqual(sum(item['quantity'] for item in fixture['expected_items'][:count]),
                                 sum(row['quantity'] or 0 for row in rows))
