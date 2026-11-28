import unittest

from catalogue import Search, normalize
from conversation import turn
from dual_language import eligible
from structured_order import structured_input


class StructuredOrderTests(unittest.TestCase):
    def setUp(self):
        titles = [
            ('0001', 'SAVON ALPHA 100 GR'), ('0002', 'GEL BETA 250 ML'),
            ('0003', 'GEL BETA 500 ML'), ('0004', 'SPRAY PH-PLUS 2,5 ML 2 %'),
            ('0005', 'COMPRESSES DELTA 10 X 20 CM PACK 12'),
            ('0006', 'CREME OMÉGA, MAINS SÈCHES 50 ML'),
            ('0007', 'SAVON B12-2'), ('0008', 'SAVON B12'),
            ('0009', 'LOTION GAMMA 30 ML'), ('0010', 'LOTION GAMMA 30 ML'),
        ]
        self.index = Search([{'sku':sku, 'name':name, 'normalized':normalize(name)}
                             for sku,name in titles])

    def test_mixed_separators_preserve_source_spans_and_quantities(self):
        source = ('SAVON ALPHA 100 GR-7, GEL BETA 250 ML x3; 5 × GEL BETA 500 ML\n'
                  'SPRAY PH-PLUS 2,5 ML 2 % : ٤; COMPRESSES DELTA 10 X 20 CM PACK 12 - 6\n'
                  'CREME OMÉGA, MAINS SÈCHES 50 ML × 2')
        rows = structured_input(self.index, source)
        self.assertEqual([row['quantity'] for row in rows], [7,3,5,4,6,2])
        self.assertEqual([row['items'][0]['sku'] for row in rows],
                         ['0001','0002','0003','0004','0005','0006'])
        for row in rows:
            self.assertTrue(eligible(row))
            for field, span in [('original', 'source_span'), ('query', 'product_span')]:
                start, end = row[span]
                self.assertEqual(row[field], source[start:end])

    def test_unresolved_entries_and_duplicate_titles_remain_selectable(self):
        rows = structured_input(self.index, 'GEL BETA - 2, LOTION GAMMA 30 ML : 3\n'
                                'SAVON B12-2\nSPRAY PH-PLUS 2,5 ML 2 % : 1,5; SAVON ALPHA 100 GR')
        self.assertEqual([row['quantity'] for row in rows], [2,3,None,None,None])
        self.assertTrue(all(not eligible(row) for row in rows))
        self.assertEqual(rows[1]['pending'], None)
        self.assertEqual({item['sku'] for item in rows[1]['items']}, {'0009','0010'})
        self.assertEqual(rows[2]['query'], 'SAVON B12-2')

    def test_known_product_without_count_before_a_comma_is_retained(self):
        rows = structured_input(self.index, 'SAVON ALPHA 100 GR, GEL BETA 500 ML : 7')
        self.assertEqual([(row['query'], row['quantity']) for row in rows],
                         [('SAVON ALPHA 100 GR',None), ('GEL BETA 500 ML',7)])

    def test_commands_and_dimensions_fall_through(self):
        for message in ('remplace GEL BETA par GEL BETA 500 ML : 2',
                        'GEL BETA 500 ML : 2, retire GEL BETA 250 ML - 3',
                        'Vous avez GEL BETA 250 ML : 2', '10 x 20 cm',
                        'bghit 2 gel beta'):
            with self.subTest(message=message):
                self.assertIsNone(structured_input(self.index, message))

    def test_whole_catalogue_title_is_never_consumed_as_a_count(self):
        row, = structured_input(self.index, 'SAVON B12-2')
        self.assertEqual(row['query'], 'SAVON B12-2')
        self.assertIsNone(row['quantity'])

    def test_conflicting_and_negative_counts_cannot_be_preselected(self):
        rows = structured_input(self.index, '2 x GEL BETA 250 ML - 3; SAVON B12 x-2; GEL BETA 500 ML : 2')
        self.assertEqual([row['quantity'] for row in rows], [None,None,2])

    def test_chat_stages_each_source_reference_without_adding_to_cart(self):
        source = 'GEL BETA 500 ML : ٣, GEL BETA 500 ML : 7'
        state = {'cart':{}, 'intentions':[]}
        original, _, event = turn(self.index, state, source, structured=structured_input)
        self.assertEqual(original, source)
        self.assertEqual(event['route'], 'structured')
        self.assertEqual(state['cart'], {})
        self.assertEqual([row['quantity'] for row in state['intentions']], [3,7])
        self.assertTrue(state['intentions'][1]['review_required'])
