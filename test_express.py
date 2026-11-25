import csv
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest

from catalogue import DB, Search, connect, import_source, normalize
from server import Conflict, SimulatedOrders, save_workspace, validate_cart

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

    def test_invalid_quantity_and_missing_sku(self):
        for cart in ({'0001':True}, {'0001':0}, {'0001':1.5}, {'0001':10000}, {'1':1}, {'SKU_TEST_1':1}):
            with self.assertRaises(ValueError):
                validate_cart(cart,self.products)

if __name__ == '__main__':
    unittest.main()
