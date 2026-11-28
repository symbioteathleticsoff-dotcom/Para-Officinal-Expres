import unittest

from accuracy_resolution import AccuracyInterpreter
from catalogue import Search, normalize
from dual_language import eligible


class AccuracyResolutionTests(unittest.TestCase):
    def setUp(self):
        products = [('001', 'SAVON MARQUE BB 100 GR'), ('002', 'PROMO MARQUE SAVON BB 100 GR + SAC'),
                    ('003', 'GEL URIAGE 500 ML'), ('004', 'GEL URIAGE 1 L'),
                    ('005', 'BAUME TEST 30 ML'), ('006', 'BAUME TEST 30 ML'),
                    ('007', 'GEL TEST SANS PARFUM 200 ML')]
        self.engine = AccuracyInterpreter(Search([
            {'sku':sku,'name':name,'normalized':normalize(name)} for sku,name in products]))
        self.addCleanup(self.engine.close)

    def test_normalized_title_requires_numeric_evidence_and_preserves_counts(self):
        row, = self.engine.interpret('4 sabon marque bb 100g')
        self.assertTrue(eligible(row))
        self.assertEqual(row['quantity'], 4)
        self.assertEqual(row['items'][0]['sku'], '001')
        self.assertFalse(eligible(self.engine.interpret('4 sabon marque bb')[0]))

    def test_duplicate_title_stays_pending(self):
        row, = self.engine.interpret('3 baume test 30ml')
        self.assertFalse(eligible(row))
        self.assertEqual({x['sku'] for x in row['items']}, {'005','006'})

    def test_count_field_binds_without_treating_volume_as_count(self):
        row, = self.engine.interpret('gel uriage 1 l, quantité : six')
        self.assertTrue(eligible(row))
        self.assertEqual((row['quantity'], row['items'][0]['sku']), (6, '004'))

    def test_review_only_retrieval_retains_quantity_and_excludes_wrong_volume(self):
        row = self.engine.fallback({'query':'gl uriage 500 ml','items':[], 'quantity':3,
                                    'intention_kind':'product','product_span':[2,18]})
        self.assertEqual(row['quantity'], 3)
        self.assertEqual([item['sku'] for item in row['items']], ['003'])
        self.assertTrue(row['review_required'])
        self.assertFalse(eligible(row))

    def test_unrelated_correction_does_not_edit_a_resolved_intention(self):
        rows = self.engine.interpret('4 gel uriage 500 ml\nbaume inconnu dir ghi 2')
        self.assertEqual(rows[0]['quantity'], 4)
        self.assertTrue(any(row.get('pending') == 'clarification' for row in rows[1:]))

    def test_exact_title_connector_preserves_one_product(self):
        index = Search([
            {'sku':sku,'name':name,'normalized':normalize(name)}
            for sku,name in [('0001','MARQUE LAIT APAISANT CORPS ET JAMBES 290 ML'),
                             ('0002','MARQUE LAIT APAISANT CORPS 250 ML')]])
        engine = AccuracyInterpreter(index)
        self.addCleanup(engine.close)
        row, = engine.interpret('9 MARQUE LAIT APAISANT CORPS ET JAMBES 290 ML')
        self.assertEqual((row['items'][0]['sku'], row['quantity']), ('0001',9))
