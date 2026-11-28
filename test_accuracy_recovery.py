import unittest

from catalogue import Search, normalize


class ExplicitRepeatTests(unittest.TestCase):
    def setUp(self):
        products = [('0011','SERUM FICTIF APAISANT 30 ML'),
                    ('0012','CREME FICTIVE APAISANTE 40 ML'),
                    ('0013','CREME FICTIVE APAISANTE 50 ML')]
        self.index = Search([{'sku':sku,'name':name,'normalized':normalize(name)}
                             for sku,name in products])

    def test_repeat_uses_fresh_amount_and_preserves_explicit_volume(self):
        query = 'Mets 7 serum fictif apaisant 30 ml puis encore quatre du même produit.'
        line, = self.index.interpret(query)
        self.assertEqual(('0011',11), (line['items'][0]['sku'],line['quantity']))
        self.assertEqual(query,line['original'])
        self.assertNotIn('edits',line)
        self.assertEqual(11,self.index.interpret(line['original'])[0]['quantity'])
        self.assertEqual((7,11), (line['repeat_evidence']['before'],line['repeat_evidence']['after']))

    def test_repeat_cannot_guess_a_variant_or_exceed_maximum(self):
        for query in ('2 creme fictive apaisante puis encore 3 du même produit',
                      '9998 serum fictif apaisant 30 ml puis encore 2 du même produit',
                      '2 serum fictif apaisant 30 ml puis encore 3 du même produit si dispo',
                      '2 serum fictif apaisant 30 ml puis encore 3 du même produit\n4 creme fictive 50 ml'):
            with self.subTest(query=query):
                rows = self.index.interpret(query)
                self.assertFalse(any(row.get('repeat_evidence') for row in rows))
                self.assertFalse(any(row['quantity'] is not None and row['quantity']>9999 for row in rows))
