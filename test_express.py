import csv
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest

from catalogue import DB, Search, connect, import_source, normalize
import conversation
from server import Conflict, SimulatedOrders, save_workspace, validate_cart
from bulk_confirmation import reviewed_list, sign, verified_bulk

class CatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()
        with closing(connect()) as db:
            cls.rows = db.execute('SELECT sku,name FROM source_rows WHERE digest=('
                                  'SELECT digest FROM imports ORDER BY rowid DESC LIMIT 1)').fetchall()

    def test_round_trip(self):
        self.assertEqual(16161, len(self.rows))
        self.assertEqual(459, sum(row['sku'].startswith('0') for row in self.rows))
        for row in self.rows:
            sku = row['sku']
            if sku in {'SKU_TEST_1', 'SKU_TEST_1-2'}:
                self.assertEqual([], self.index.find(sku)['items'])
            else:
                match = self.index.find(sku)
                self.assertEqual('exact', match['status'])
                self.assertEqual((sku, row['name']), (match['items'][0]['sku'], match['items'][0]['name']))

    def test_search_examples(self):
        expected = {
            'shampooing phytokeratine':'106749', 'brosse à dents tepe bleu souple':'116001',
            'huile lavante uriage 1000 ml':'113651', 'seringue 2,5 ml medicare':'116696',
            'cystifane lotion':'630', 'seringue select 2.5':'108012',
        }
        for query, sku in expected.items():
            with self.subTest(query=query):
                self.assertEqual(sku, self.index.find(query)['items'][0]['sku'])
        needles = self.index.find('seringue 2.5 ml')
        self.assertEqual('ambiguous', needles['status'])
        self.assertTrue({'108012','108796','5921','116696','988'} <= {p['sku'] for p in needles['items']})
        duplicate = self.index.find('novophane shp energisant 200 ml')
        self.assertEqual('ambiguous', duplicate['status'])
        self.assertEqual({'112432','109902'}, {p['sku'] for p in duplicate['items'] if p['duplicate']})
        self.assertEqual([], self.index.find('zzzzqqqqvvvv')['items'])
        self.assertNotIn('108336', {p['sku'] for p in self.index.find('huile lavante uriage 1000 ml')['items']})

    def test_numeric_normalization(self):
        self.assertEqual(normalize('2,5 CC'), normalize('2.5 ML'))
        self.assertEqual(normalize('1L'), normalize('1000 ML'))
        for lhs, rhs in [('50 ML','500 ML'), ('SPF30','SPF50'), ('0,5%','5%'), ('21 G','22 G')]:
            self.assertNotEqual(normalize(lhs), normalize(rhs))

    def test_natural_order_in_darija_and_french(self):
        examples = [
            (
                'Salam, bghit 10 seringues Select 2,5 ml, 5 lotions Cystiphane, '
                'w zid lia 3 huiles lavantes Uriage 1 litre 3afak',
                [(10, '108012'), (5, '630'), (3, '113651')],
            ),
            (
                'Bonjour, je voudrais dix seringues Select 2,5 ml et cinq lotions Cystiphane',
                [(10, '108012'), (5, '630')],
            ),
            (
                'بغيت جوج Cystiphane lotion، و زيد ليا ٣ huile lavante Uriage 1L',
                [(2, '630'), (3, '113651')],
            ),
        ]
        for phrase, expected in examples:
            with self.subTest(phrase=phrase):
                lines = self.index.interpret(phrase)
                self.assertEqual(expected, [(line['quantity'], line['items'][0]['sku']) for line in lines])

    def test_natural_order_keeps_unresolved_requests_and_measurements(self):
        lines = self.index.interpret('Bghit seringues Select 2,5 ml; 3 produit xyzzy introuvable')
        self.assertEqual(2, len(lines))
        self.assertIsNone(lines[0]['quantity'])
        self.assertEqual('108012', lines[0]['items'][0]['sku'])
        self.assertEqual('3 produit xyzzy introuvable', lines[1]['original'])
        self.assertEqual(3, lines[1]['quantity'])
        self.assertEqual([], lines[1]['items'])
        self.assertIsNone(self.index.interpret('125 ml Cystiphane lotion')[0]['quantity'])
        self.assertEqual(1, len(self.index.interpret('Cystiphane lotion et 125 ml')))
        self.assertEqual(1, len(self.index.interpret('Cystiphane lotion ou 5 seringues Select')))
        with self.assertRaises(ValueError):
            self.index.interpret('; '.join(['2 x 630'] * 121))

    def test_catalogue_aliases_and_chi_in_mixed_order(self):
        lines = self.index.interpret(
            '3tini 5 cerave acne gel, 10 seringue bd 0,5 o 3 sabon novobac '
            'zid chi 2 vaseline baume a levre nature, o chi minoxidil 5%'
        )
        self.assertEqual([5, 10, 3, 2, None], [line['quantity'] for line in lines])
        expected = [
            {'113333'}, {'4579'}, {'2102'}, {'112222', '115692'},
            {'107753', '0132', '115314', '113620'},
        ]
        self.assertEqual(expected, [{product['sku'] for product in line['items']} for line in lines])
        self.assertEqual('ambiguous', lines[-1]['status'])

    def test_moroccan_order_phrase_variations(self):
        cases = [
            ('Salam 3afak 3tini jouj sabon novobac w zidli wa7ed huile lavante Uriage 1L',
             [(2, '2102'), (1, '113651')]),
            ('3tini 5 dyal Cystiphane lotion ou zid lia 2 sabon novobac',
             [(5, '630'), (2, '2102')]),
            ('3tini Cystiphane lotion x2, savon novobac : 3', [(2, '630'), (3, '2102')]),
            ('bghit 2 unités de savon novobac et 3 flacons de Cystiphane lotion',
             [(2, '2102'), (3, '630')]),
            ('بغيت جوج ديال صابون نوفوباك وزيد ليا ٣ Cystiphane lotion',
             [(2, '2102'), (3, '630')]),
            ('عطيني ٢ سيرينغ BD ٠٫٥ ml و ٣ savon novobac', [(2, '4579'), (3, '2102')]),
            ('3tini 2 sabon novobac,3 Cystiphane lotion', [(2, '2102'), (3, '630')]),
            ('3tini 2 Cystiphane lotion w zid 0,5 ml seringue BD', [(2, '630'), (None, '4579')]),
            ('Salam, 3tini 2x savon novobac + 3x Cystiphane lotion', [(2, '2102'), (3, '630')]),
            ('je voudrais 3 pièces de savon novobac et une lotion Cystiphane',
             [(3, '2102'), (1, '630')]),
            ('3afak zid lia sabon novobac w 2 Cystiphane lotion', [(None, '2102'), (2, '630')]),
            ('3tini 3 savon novobac. Zid lia 2 Cystiphane lotion.', [(3, '2102'), (2, '630')]),
        ]
        for phrase, expected in cases:
            with self.subTest(phrase=phrase):
                lines = self.index.interpret(phrase)
                self.assertEqual(expected, [
                    (line['quantity'], line['items'][0]['sku'] if line['items'] else None)
                    for line in lines
                ])

    def test_moroccan_order_leaves_uncertain_details_open(self):
        uncertain = self.index.interpret('bghit 2 sabon xyzzy w chi minoxidil ٥٪')
        self.assertEqual('none', uncertain[0]['status'])
        self.assertEqual(2, uncertain[0]['quantity'])
        self.assertEqual('ambiguous', uncertain[1]['status'])
        self.assertIsNone(uncertain[1]['quantity'])
        self.assertTrue(all('5%' in product['name'] for product in uncertain[1]['items']))
        alternative = self.index.interpret('bghit savon novobac wla Cystiphane lotion')
        self.assertEqual(1, len(alternative))
        self.assertEqual('none', alternative[0]['status'])

    def test_compound_quantities_and_scoped_edits(self):
        cases = [
            ('3tini wa7ed o 3chrin dyal savon novobac', 21, '2102'),
            ('Une demi-douzaine de lotions Cystiphane.', 6, '630'),
            ('5 savons Novobac, non 3', 3, '2102'),
            ('3 savons Novobac, zidhom 2', 5, '2102'),
        ]
        for phrase, quantity, sku in cases:
            with self.subTest(phrase=phrase):
                line, = self.index.interpret(phrase)
                self.assertEqual((quantity, sku, None), (line['quantity'],line['items'][0]['sku'],line['pending']))

    def test_pending_lines_are_distinct_from_actionable_purchases(self):
        ask, = self.index.interpret('Ch7al dyal sabon novobac ?')
        self.assertEqual(('information',None), (ask['pending'], ask['quantity']))
        condition, = self.index.interpret('2 savon Novobac ila kayn')
        self.assertEqual(('condition',2), (condition['pending'], condition['quantity']))
        removed, = self.index.interpret('5 savon Novobac, finalement zéro')
        self.assertEqual(('cancelled',0), (removed['pending'], removed['quantity']))
        dangerous, = self.index.interpret('1,5 savon Novobac')
        self.assertEqual('invalid_quantity',dangerous['pending'])

    def test_large_bulk_and_unresolved(self):
        skus = list(self.index.products)[:100]
        for count in (1,10,50,100):
            result = self.index.interpret('\n'.join(f'3 x {sku}' for sku in skus[:count]))
            self.assertEqual(skus[:count], [line['items'][0]['sku'] for line in result])
            self.assertTrue(all(line['quantity'] == 3 for line in result))
        lines = self.index.interpret('630\nzzzqqq : 4\n630 : 5\n-2 x 630')
        self.assertEqual([None,4,5,-2], [line['quantity'] for line in lines])
        self.assertEqual([], lines[1]['items'])

class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file = Path(self.temp.name) / 'source.csv'
        self.path = Path(self.temp.name) / 'db.sqlite3'
        with self.file.open('w',newline='') as stream:
            csv.writer(stream).writerows([('SKU','Name'),('0001','Original Name  '),('SKU_TEST_1','Test')])
        self.assertTrue(import_source(self.file,self.path))
        self.products = Search.load(self.path).products

    def test_idempotent_import_and_invalid_rows(self):
        self.assertFalse(import_source(self.file,self.path))
        self.file.write_text('SKU,Name\n1,\n')
        with self.assertRaises(ValueError):
            import_source(self.file,self.path)
        self.assertEqual('Original Name  ', Search.load(self.path).products['0001']['name'])

    def test_revision_and_idempotent_confirmation(self):
        with closing(connect(self.path)) as db, db:
            db.executemany('INSERT INTO workspaces(token) VALUES (?)',[('one',),('two',)])
            save_workspace(db,'one',0,{'cart':{'0001':3}})
            with self.assertRaises(Conflict):
                save_workspace(db,'one',0,{'cart':{}})
            with self.assertRaises(Conflict):
                SimulatedOrders.confirm(db,'two',1,self.products)
            identifier = SimulatedOrders.confirm(db,'one',1,self.products)
            self.assertEqual(identifier,SimulatedOrders.confirm(db,'one',1,self.products))
            self.assertEqual(1,db.execute('SELECT count(*) FROM simulated_orders').fetchone()[0])
            lines = db.execute('SELECT lines FROM simulated_orders').fetchone()[0]
            self.assertEqual(3,json.loads(lines)[0]['quantity'])

    def test_pending_replacement_blocks_explicit_keep(self):
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO workspaces(token) VALUES ('one')")
            state = {'cart': {'0001': 3}}
            conversation.turn(Search.load(self.path), state,
                              'Remplace Original Name par référence totalement introuvable')
            self.assertEqual(state['intentions'][0]['replaces'], '0001')
            self.assertEqual(state['intentions'][0]['total'], 0)
            save_workspace(db, 'one', 0, state)
            with self.assertRaises(ValueError):
                SimulatedOrders.confirm(db, 'one', 1, self.products, 'keep', conversational=True)
            self.assertEqual(db.execute('SELECT count(*) FROM simulated_orders').fetchone()[0], 0)
            state['intentions'].clear()
            save_workspace(db, 'one', 1, state)
            self.assertTrue(SimulatedOrders.confirm(db, 'one', 2, self.products, conversational=True))

    def test_single_confirmation_moves_selected_intentions_into_one_order(self):
        index = Search.load(self.path)
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO workspaces(token) VALUES ('one')")
            state = {'cart': {}, 'intentions': [
                {'id': 'selected', 'query': 'Original Name', 'skus': ['0001'],
                 'total': 1, 'quantity': None, 'pending': None},
                {'id': 'unresolved', 'query': 'Unknown', 'skus': [],
                 'total': 0, 'quantity': None, 'pending': None},
            ]}
            save_workspace(db, 'one', 0, state)
            choices = [{'id': 'selected', 'sku': '0001', 'quantity': 1}]
            with self.assertRaises(ValueError):
                SimulatedOrders.confirm(db, 'one', 1, self.products, 'keep', True,
                                        [{**choices[0], 'quantity': 0}], index)
            order = SimulatedOrders.confirm(db, 'one', 1, self.products, 'keep', True, choices, index)
            self.assertEqual(order, SimulatedOrders.confirm(
                db, 'one', 1, self.products, 'keep', True, choices, index))
            stored = json.loads(db.execute("SELECT state FROM workspaces WHERE token='one'").fetchone()[0])
            self.assertEqual([row['id'] for row in stored['intentions']], ['unresolved'])
            self.assertEqual(stored['cart'], {})

    def test_manual_reference_selection_is_saved_without_adding_to_cart(self):
        index = Search.load(self.path)
        state = {'cart': {}, 'intentions': [{'id': 'line', 'query': 'Original Name',
                 'skus': ['0001'], 'total': 1, 'pending': None}]}
        def select(sku):
            conversation.change_draft(state, {'action':'select',
                                              'choices':[{'id':'line', 'sku':sku}]}, index)
        with self.assertRaises(ValueError):
            select('missing')
        select('0001')
        self.assertEqual(state['intentions'][0]['selected_sku'], '0001')
        self.assertEqual(state['cart'], {})
        select(None)
        self.assertIsNone(state['intentions'][0]['selected_sku'])

    def test_invalid_quantity_and_missing_sku(self):
        for cart in ({'0001':True}, {'0001':0}, {'0001':1.5}, {'0001':10000}, {'1':1}, {'SKU_TEST_1':1}):
            with self.assertRaises(ValueError):
                validate_cart(cart,self.products)

if __name__ == '__main__':
    unittest.main()
class BulkConfirmationTests(unittest.TestCase):
    def test_receipt_rejects_unreviewed_skus_duplicate_lines_and_wrong_scope(self):
        secret = b'test key'
        text = 'Novobac - 5\nUriage'
        rows = [{'original':'Novobac - 5','items':[{'sku':'01'}]},
                {'original':'Uriage','items':[]}]
        receipt = reviewed_list(secret, 'scope', text, rows, None)
        state = {'bulk':text}
        valid = {'line':0,'sku':'01','quantity':5}
        notes = [{'source':'Uriage','quantity':None,'paused':False}]
        payload = {'receipt':receipt,'choices':[valid],'notes':notes}
        products = {'01':{}, '02':{}}
        additions, remaining, _, _, _ = verified_bulk(secret,'scope',state,payload,products)
        self.assertEqual((dict(additions),remaining), ({'01':5},'Uriage'))
        for submitted in ({**payload,'choices':[valid, valid]},
                          {**payload,'choices':[{**valid,'sku':'02'}]},
                          {**payload,'notes':[]}):
            with self.assertRaises(ValueError):
                verified_bulk(secret,'scope',state,submitted,products)
        with self.assertRaises(ValueError):
            verified_bulk(secret,'other',state,payload,products)
        manual = {**valid,'sku':'02','manual_proof':sign(secret,['manual','scope','02'])}
        result = verified_bulk(secret,'scope',state,{**payload,'choices':[manual]},products)
        self.assertEqual(dict(result[0]), {'02':5})
