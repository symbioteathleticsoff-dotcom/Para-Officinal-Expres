import unittest

from catalogue import Search, normalize
from dual_language import compare, DarijaDecoder, darija_interpret
from experimental_language import Decoder


class DualLanguageTests(unittest.TestCase):
    def setUp(self):
        self.index = Search([{'sku':sku,'name':name,'normalized':normalize(name)}
                             for sku,name in [('0042','EXEMPLE SAVON 150 G'),('0002','EXEMPLE LAIT 200 ML'),
                                              ('610','EXEMPLE GEL 500 ML'),('611','EXEMPLE GEL 250 ML'),('131','EXEMPLE BANDE 5 X 9')]])
        self.lattice = Decoder(self.index,'lattice')

    def test_preexisting_ambiguous_result_is_not_promoted_by_merging(self):
        source = '3 exemple gel'
        old = self.index.interpret(source)
        new = self.lattice.interpret(source)
        got,reason = compare(source,old,new,'intention')
        self.assertEqual(got,old)
        self.assertEqual(2,got[0]['total'])

    def test_conflicting_quantity_keeps_existing_engine(self):
        source = '3 exemple savon 150 g'
        old = self.index.interpret(source)
        new = self.lattice.interpret(source)
        old[0]['quantity'] = 4
        for mode in ('whole','intention'):
            got,reason = compare(source,old,new,mode)
            self.assertEqual(reason,'v1_grounded_conflict')
            self.assertEqual(got,old)

    def test_quantity_alias_preserves_source_offsets_and_leading_zero_sku(self):
        source = 'temnya exemple savon 150 g\n3echra exemple lait 200 ml'
        rows = darija_interpret(DarijaDecoder(self.index,'lattice'),source)
        self.assertEqual([8,10],[row['quantity'] for row in rows])
        self.assertEqual(['0042','0002'],[row['items'][0]['sku'] for row in rows])
        self.assertEqual(['temnya','3echra'],[source[slice(*row['quantity_span'])] for row in rows])
        self.assertEqual([source.splitlines()[0],source.splitlines()[1]],[row['original'] for row in rows])

    def test_named_arabic_correction_requires_unique_target(self):
        decoder = DarijaDecoder(self.index,'lattice')
        result = decoder.interpret('4 exemple savon 150 g\n3 exemple lait 200 ml\nexemple savon 150 g خلي فيه جوج')
        self.assertEqual([2,3],[row['quantity'] for row in result])
        self.assertEqual('darija_named_set',result[0]['operations'][0]['verb'])
        highly_ambiguous = decoder.interpret(
            '4 exemple savon 150 g\n5 exemple savon 150 g\nexemple savon 150 g خلي فيه جوج')
        self.assertTrue(all(row.get('review_required') for row in highly_ambiguous[:2]))
        self.assertTrue(all(not row.get('operations') for row in highly_ambiguous))

    def test_exact_dimension_title_binds_only_the_explicit_prefix(self):
        decoder = DarijaDecoder(self.index,'lattice')
        source = '4 exemple bande 5 x 9'
        row, = decoder.interpret(source)
        self.assertEqual((row['items'][0]['sku'],row['quantity']),('131',4))
        self.assertEqual(source[slice(*row['quantity_span'])],'4')
        unmatched = decoder.interpret('4 exemple bande 7 x 9')
        self.assertFalse(any(row.get('binding_evidence') for row in unmatched))

    def test_row_fall_back_preserves_bound_variant_and_notes(self):
        source = '4 exemple savon 150 g, sans autre variant'
        old = self.index.interpret(source)
        self.assertEqual((old,'v1_context'),compare(source,old,self.lattice.interpret(source),'whole'))
