import unittest

from catalogue import Search, normalize
from contextual_language import ContextInterpreter
from dual_language import eligible


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.engine = ContextInterpreter(Search([
            {'sku': sku, 'name': name, 'normalized': normalize(name)}
            for sku, name in [('001', 'GEL TEST 50 ML'), ('002', 'GEL TEST 100 ML'),
                              ('003', 'SAVON TEST 60 G'), ('004', 'GEL TEST 500 ML PROMO')]
        ]))

    def test_volume_substitution_preserves_quantity_and_intention(self):
        source = '4 GEL TEST 50 ML\nbeddel liya b 100 ml, nafs lquantité'
        row, = self.engine.interpret(source)
        self.assertTrue(eligible(row))
        self.assertEqual(row['items'][0]['sku'], '002')
        self.assertEqual(row['quantity'], 4)
        event, = row['operations']
        self.assertEqual(event['target_span'], [2, 16])
        self.assertEqual(source[slice(*row['product_span'])], '100 ml')

    def test_implicit_target_and_variant_conflicts_abstain(self):
        for change in ('beddel liya b 500 ml, nafs lquantité',
                       'remplace-le par GEL TEST 100 ML',
                       'remplace-le par GEL TEST 100 ML sans parfum, même quantité'):
            rows = self.engine.interpret('4 GEL TEST 50 ML\n'+change)
            self.assertEqual(rows[0]['quantity'], 4)
            self.assertFalse(any(map(eligible, rows)))
        rows = self.engine.interpret('4 GEL TEST 50 ML\n3 SAVON TEST 60 G\nMettez-en 6')
        self.assertEqual([r['quantity'] for r in rows], [4, 3, None])
        self.assertFalse(any(map(eligible, rows)))

    def test_named_edit_scopes_quantity_to_one_intention(self):
        source = '4 GEL TEST 50 ML\n3 SAVON TEST 60 G\nRajoutes-en 2 pour GEL TEST 50 ML'
        rows = self.engine.interpret(source)
        self.assertEqual([r['quantity'] for r in rows], [6, 3])
        event, = rows[0]['operations']
        self.assertEqual(source[slice(*event['quantity_span'])], '2')
        self.assertNotIn('operations', rows[1])

    def test_legacy_edit_reuses_exact_target_evidence(self):
        rows = self.engine.interpret('4 GEL TEST 50 ML\nGEL TEST 50 ML mets 8')
        row, = rows
        self.assertTrue(eligible(row))
        self.assertEqual(row['quantity'], 8)
        self.assertEqual(row['items'][0]['sku'], '001')

    def test_intrinsic_exclusion_requires_full_positive_title_and_unqualified_scope(self):
        title = 'GEL TEST 50 ML SANS PARFUM'
        engine = ContextInterpreter(Search([{'sku': '0001', 'name': title,
                                             'normalized': normalize(title)}]))
        self.assertTrue(eligible(engine.interpret('3 '+title)[0]))
        for source in ('3 GEL TEST SANS PARFUM', 'pas 3 '+title,
                       '3 '+title+', mais le 100 ml'):
            self.assertFalse(any(map(eligible, engine.interpret(source))))
