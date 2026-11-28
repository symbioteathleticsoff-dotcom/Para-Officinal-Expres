import unittest

from catalogue import Search, normalize
from experimental_language import Decoder


class ExperimentalDecoderTests(unittest.TestCase):
    def setUp(self):
        self.index = Search([{'sku':sku,'name':name,'normalized':normalize(name)}
                             for sku,name in [('0042','EXEMPLE SAVON 150 G'),('0002','EXEMPLE LAIT 200 ML'),
                                              ('610','EXEMPLE GEL 500 ML'),('611','EXEMPLE GEL 250 ML')]])

    def both(self):
        return [Decoder(self.index,mode) for mode in ('line','lattice')]

    def test_leading_zeros_and_arabic_quantity_source_offsets(self):
        for decoder in self.both():
            first, second = decoder.interpret('٢ x 0042\n3 exemple lait 200 ml')
            self.assertEqual((first['items'][0]['sku'],first['quantity']),('0042',2))
            self.assertEqual(first['quantity_span'],[0,1])
            self.assertEqual((second['query'],second['quantity']),('exemple lait 200 ml',3))

    def test_counts_are_not_measurements_and_ambiguity_stays_open(self):
        for decoder in self.both():
            rows = decoder.interpret('4 exemple gel; exemple lait 200 ml')
            self.assertEqual(2,rows[0]['total'])
            self.assertEqual(4,rows[0]['quantity'])
            self.assertIsNone(rows[1]['quantity'])
            self.assertIsNone(decoder.interpret('99999 exemple lait 200 ml')[0]['quantity'])

    def test_shared_quantity_missing_product_and_repeat_are_represented(self):
        for decoder in self.both():
            rows = decoder.interpret('3 de chaque : exemple savon 150 g; inconnue sans fiche; exemple savon 150 g')
            self.assertEqual(3,len(rows))
            self.assertEqual([3,3,3],[row['quantity'] for row in rows])
            self.assertFalse(rows[1]['items'])
            self.assertTrue(rows[2]['review_required'])

    def test_named_correction_and_unresolved_cancel(self):
        for decoder in self.both():
            rows = decoder.interpret('4 exemple savon 150 g\n5 exemple lait 200 ml\nexemple savon 150 g dir ghi deux')
            self.assertEqual([2,5],[row['quantity'] for row in rows])
            self.assertEqual(rows[0]['operations'][0]['target_span'],rows[0]['product_span'])
            rows = decoder.interpret('2 exemple lait 200 ml\nannule tout')
            self.assertTrue(rows[0]['review_required'])

    def test_information_cannot_select_second_product(self):
        for decoder in self.both():
            rows = decoder.interpret('Vous avez 2 exemple savon 150 g et 4 exemple lait 200 ml ?')
            self.assertTrue(all(row['pending']=='information' and row['quantity'] is None for row in rows))
