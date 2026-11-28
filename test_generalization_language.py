import unittest

from catalogue import Search, normalize
from dual_language import eligible
from generalization_language import GeneralizationInterpreter


class GeneralizationTests(unittest.TestCase):
    def setUp(self):
        names = ['SAVON ALPHA 100 GR','GEL BETA 500 ML','GEL BETA 250 ML',
                 'COMPRESSE GAUZE 5 X 10 CM','SERUM GAMMA 2% 50 ML']
        index = Search([{'sku':str(i),'name':n,'normalized':normalize(n)}
                        for i,n in enumerate(names,1)])
        self.engine = GeneralizationInterpreter(index)
        self.addCleanup(self.engine.close)

    def test_independent_lines_units_and_greeting(self):
        rows = self.engine.interpret('Bonjour, voici la liste :\nsavon alpha 100 gr - 5 pcs\n'
                                     'deux tubes gel beta 500 ml\n'
                                     'compresse gauze 5 x 10 cm : ٤ unités\n'
                                     'serum gamma 2% 50 ml × trois')
        self.assertEqual([r['quantity'] for r in rows],[5,2,4,3])
        self.assertTrue(all(map(eligible,rows)))

    def test_contradictory_volume_is_held(self):
        rows = self.engine.interpret('gel beta 500 ml sans 500 ml - 3 pcs')
        self.assertFalse(any(map(eligible,rows)))

    def test_clarification_updates_existing_intention(self):
        draft = self.engine.session()
        draft.submit('6 gel beta',0)
        with self.assertRaises(ValueError):
            draft.review(1)
        draft.submit('Le 500 ml, 6 unités.',1)
        self.assertEqual(len(draft.rows),1)
        self.assertEqual(draft.review(2),{'2':6})

    def test_two_uncertain_rows_do_not_permit_implicit_refinement(self):
        from copy import deepcopy
        draft = self.engine.session()
        draft.submit('6 gel beta',0)
        draft.rows.append(deepcopy(draft.rows[0]))
        self.assertFalse(draft.refine('Le 500 ml, 6 unités.'))

    def test_preamble_with_count_is_preserved(self):
        rows = self.engine.interpret('liste : 3 savon alpha 100 gr\n'
                                     'gel beta 500 ml - 5 pcs\n'
                                     'gel beta 250 ml - 2 pcs')
        self.assertTrue(any('savon' in row['query'] for row in rows))

    def test_repeated_sku_blocks_review(self):
        draft = self.engine.session()
        draft.submit('voici la liste :\nsavon alpha 100 gr - 5 pcs\n'
                     'savon alpha 100 gr - 2 pcs',0)
        with self.assertRaises(ValueError):
            draft.review(1)

    def test_qualifier_followup_preserves_other_resolved_product(self):
        draft = self.engine.session()
        draft.submit('6 gel beta',0)
        draft.submit('3 savon alpha 100 gr',1)
        draft.submit('Le 250 ml, 5 unités.',2)
        self.assertEqual(draft.review(3), {'3':5,'1':3})

    def test_unit_grammar_does_not_replace_pack_size_with_order_count(self):
        source = '3 x compresse gauze 5 x 10 cm'
        rows = self.engine.interpret(source)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['quantity'],3)
        self.assertEqual(rows[0]['items'][0]['sku'],'4')

    def test_shared_count_uses_existing_scope(self):
        rows = self.engine.interpret('trois de chaque : savon alpha 100 gr; gel beta 500 ml')
        self.assertEqual([r['quantity'] for r in rows],[3,3])

    def test_correction_retry_binds_only_the_explicit_volume(self):
        draft = self.engine.session()
        draft.submit('6 gel beta 250 ml et 8 gel beta 500 ml',0)
        draft.submit('N9es chi jouj',1)
        with self.assertRaises(ValueError):
            draft.review(2)
        draft.recover(2,'N9es 2 mn 500 ml, khlli 250 ml kif ma howa.')
        self.assertEqual(draft.review(3),{'3':6,'2':6})

    def test_delivery_note_does_not_become_an_intention(self):
        rows = self.engine.interpret('Livraison demain matin\n5 savon alpha 100 gr\n'
                                     'gel beta 500 ml - 2 pcs\nserum gamma 2% 50 ml : 4')
        self.assertEqual([r['quantity'] for r in rows],[5,2,4])

    def test_bare_en_number_is_not_a_new_explicit_quantity(self):
        from experimental_language import Span
        source = 'produit de soin trois en un'
        self.assertIsNone(self.engine.decoder.counted(source,Span(0,len(source))))

    def test_arabizi_letters_with_digits_do_not_bind_preamble_quantity(self):
        rows = self.engine.interpret('3afak voici la commande :\nsavon alpha 100 gr - 5 pcs\n'
                                     'gel beta 500 ml - 2 pcs')
        self.assertEqual([row['quantity'] for row in rows],[5,2])

    def test_embedded_replacement_suspends_previous_selection(self):
        draft = self.engine.session()
        draft.submit('6 gel beta 250 ml',0)
        draft.submit('Khlli daba, gel bdelha b 500 ml.',1)
        self.assertTrue(draft.recovery)
        self.assertFalse(eligible(draft.rows[0]))
        self.assertEqual(draft.rows[0]['quantity'],6)
        with self.assertRaises(ValueError):
            draft.review(2)
