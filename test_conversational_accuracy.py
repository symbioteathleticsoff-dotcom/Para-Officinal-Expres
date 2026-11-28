import unittest

from catalogue import Search, normalize
from conversation import change_draft, pending, turn
from conversational_accuracy import ConversationalAccuracy
from dual_language import eligible


class ConversationAccuracyTests(unittest.TestCase):
    def test_undo_restores_a_chat_correction_and_a_manual_removal(self):
        name = 'SAVON NOVOBAC (COMED)'
        index = Search([{'sku':'01','name':name,'normalized':normalize(name)}])
        state = {'cart':{'01':20}}
        turn(index, state, 'nqess 15 dyal savon novobac')
        self.assertEqual(state['cart'], {'01':5})
        change_draft(state, {'action':'undo'}, index)
        self.assertEqual(state['cart'], {'01':20})
        with self.assertRaises(ValueError):
            change_draft(state, {'action':'undo'}, index)
        line = {'id':'line','query':'savon novobac','skus':['01'],'quantity':7,
                'total':1,'pending':None,'selected_sku':'01'}
        state['intentions'] = [line]
        change_draft(state, {'action':'remove','choices':[{'id':'line'}]}, index)
        change_draft(state, {'action':'undo'}, index)
        self.assertEqual(state['intentions'], [line])

    def test_add_back_restores_previous_quantity_once_from_chat_history(self):
        name = 'SAVON NOVOBAC (COMED)'
        index = Search([{'sku': '01', 'name': name, 'normalized': normalize(name)}])
        state = {'cart': {'01': 7}}
        _, _, removal = turn(index, state, 'retire savon novobac')
        self.assertEqual(state['cart'], {})
        history = [('remove', removal)]
        _, reply, restored = turn(index, state, 'add back savon novobac', history=lambda: history)
        self.assertIn('rétablie', reply)
        self.assertEqual(state['cart'], {'01': 7})
        history.insert(0, ('restore', restored))
        turn(index, state, 'add back savon novobac', history=lambda: history)
        self.assertEqual(state['cart'], {'01': 7})
        state['cart'].clear()
        turn(index, state, 'add back savon novobac', history=lambda: history)
        self.assertEqual(state['cart'], {})

    def test_finalement_removes_the_requested_line_only(self):
        titles = [('01', 'CYSTIPHANE BIORGA LOTION ANTI CHUTE 125 ML'),
                  ('02', 'CYSTIPHANE SHAMPOOING ANTI CHUTE')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in titles])
        for wording in ('Finalement retire cystiphane lotion', 'Finalement, retire cystiphane lotion'):
            state = {'cart': {'01': 8, '02': 4}}
            _, reply, _ = turn(index, state, wording)
            self.assertEqual(reply, 'Brouillon mis à jour.')
            self.assertEqual(state['cart'], {'02': 4})
            self.assertEqual(pending(state), [])

    def test_darija_decrement_applies_only_to_the_named_existing_product(self):
        index = Search([{'sku': '01', 'name': 'SAVON NOVOBAC (COMED)',
                         'normalized': normalize('SAVON NOVOBAC (COMED)')}])
        for spelling in ('nqess', 'n9ess', 'nqes'):
            state = {'cart': {'01': 20}}
            turn(index, state, f'{spelling} 15 dyal savon novobac')
            self.assertEqual(state['cart'], {'01': 5})
            self.assertEqual(pending(state), [])
        state = {'cart': {'01': 10}}
        turn(index, state, 'nqess 15 dyal savon novobac')
        self.assertEqual(state['cart'], {'01': 10})
        self.assertEqual(pending(state), [])

    def test_darija_format_replacement_preserves_brand_and_quantity(self):
        titles = [('01', 'HUILE LAVANTE 500 ML URIAGE'),
                  ('02', 'HUILE LAVANTE 1L URIAGE'),
                  ('03', 'HUILE LAVANTE 1L AUTRE'),
                  ('04', 'HUILE LAVANTE 500 ML AUTRE')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in titles])
        message = 'Bdel lia huile lavante 500ml b 1L, khli nafs quantité'
        state = {'cart': {'01': 7}}
        turn(index, state, message)
        row, = pending(state)
        self.assertEqual((row['skus'], row['quantity'], row['replaces']), (['02'], 7, '01'))
        self.assertEqual(state['cart'], {'01': 7})
        ambiguous = {'cart': {'01': 7, '04': 3}}
        _, reply, _ = turn(index, ambiguous, message)
        self.assertIn('Quelle référence', reply)
        self.assertEqual(pending(ambiguous), [])

    def setUp(self):
        titles = [('0001','SAVON ALPHA BB 100 GR'),('0002','GEL BETA 250 ML'),
                  ('0003','GEL BETA 500 ML'),('0004','MOUSSE DELTA SANS RINÇAGE 80 ML'),
                  ('0005','DENTIFRICE ALPHA WHITE IS BLACK'),('0006','DENTIFRICE ALPHA BLACK IS WHITE')]
        self.engine = ConversationalAccuracy(Search([
            {'sku':sku,'name':title,'normalized':normalize(title)} for sku,title in titles]))
        self.addCleanup(self.engine.close)

    def test_unique_full_title_can_reorder_verified_words(self):
        row, = self.engine.interpret('5 savon bébé alpha 100 g')
        self.assertTrue(eligible(row))
        self.assertEqual((row['quantity'],row['items'][0]['sku']),(5,'0001'))

    def test_intrinsic_exact_title_with_source_count_can_resolve_list_residual(self):
        source = 'voici la liste :\nsavon alpha bb 100 gr - 2 pcs\ngEL BETA 250 ML : 4 unités\nMOUSSE DELTA SANS RINÇAGE 80 ML : 6 unités'
        rows = self.engine.interpret(source)
        self.assertEqual([row['quantity'] for row in rows],[2,4,6])
        self.assertTrue(all(map(eligible,rows)))

    def test_contradictory_exclusion_not_elided(self):
        rows = self.engine.interpret('voici la liste :\nsavon alpha bb 100 gr - 2 pcs\n'
                                     'gel beta 250 ml : 4 unités\nMOUSSE DELTA SANS RINÇAGE 80 ML sans 80 ml : 6 unités')
        self.assertFalse(eligible(rows[-1]))

    def test_remove_and_set_with_unique_targets(self):
        draft = self.engine.session()
        draft.submit('8 savon alpha bb 100 gr et 5 gel beta 250 ml',0)
        draft.submit('7yed savon alpha',1)
        draft.submit('Pour gel beta, mets 3 au total.',2)
        self.assertEqual(draft.review(3),{'0002':3})

    def test_stale_old_count_blocks_and_retry_keeps_identity(self):
        draft = self.engine.session()
        draft.submit('5 gel beta 250 ml',0)
        draft.submit('Finalement 2 gel beta, pas 4.',1)
        with self.assertRaises(ValueError):
            draft.review(2)
        self.assertEqual(draft.rows[0]['quantity'],5)
        draft.recover(2,'Finalement 2 gel beta, pas 5.')
        self.assertEqual(draft.review(3),{'0002':2})

    def test_two_formats_with_same_description_do_not_edit(self):
        draft = self.engine.session()
        draft.submit('3 gel beta 250 ml et 4 gel beta 500 ml',0)
        draft.submit('Ajoutez encore deux gel beta.',1)
        self.assertEqual([row['quantity'] for row in draft.rows[:2]],[3,4])
        with self.assertRaises(ValueError):
            draft.review(2)

    def test_scoped_variant_swap_retains_ordered_count(self):
        draft = self.engine.session()
        draft.submit('7 gel beta 250 ml et 3 savon alpha bb 100 gr',0)
        draft.submit('Savon khliha kif ma hiya, gel 250 bdelha b 500ml, nafs l3adad.',1)
        self.assertEqual(draft.review(2),{'0003':7,'0001':3})

    def test_conjunction_in_shared_counts_preserves_both_bounds(self):
        rows = self.engine.interpret('Jouj de chaque : savon alpha bb 100 gr et gel beta 250 ml')
        self.assertEqual([row['quantity'] for row in rows],[2,2])
        self.assertTrue(all(map(eligible,rows)))

    def test_restock_lead_and_closing_keep_the_count_spans(self):
        source = 'Je fais le réassort : 5 savon alpha bb 100 gr, safi.'
        row, = self.engine.interpret(source)
        self.assertEqual((row['quantity'],source[slice(*row['quantity_span'])]),(5,'5'))

    def test_manual_lookup_does_not_change_another_product_or_quantity(self):
        draft = self.engine.session()
        draft.submit('5 gel beta 250 ml\n3 crrm totalement introuvable',0)
        unknown = draft.rows[-1]
        span = unknown['product_span']
        result = draft.search_pending(span,'savon alpha bb 100 gr',1)
        self.assertEqual([row['sku'] for row in result],['0001'])
        with self.assertRaises(ValueError):
            draft.review(2)
        draft.choose(span,'0001',3,2)
        self.assertEqual(draft.review(3),{'0002':5,'0001':3})
