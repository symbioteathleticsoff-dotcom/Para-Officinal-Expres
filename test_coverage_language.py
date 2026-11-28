import unittest

from catalogue import Search, normalize
from coverage_language import CoverageInterpreter
from dual_language import eligible
from transactional_language import ConversationDraft


class CoverageTests(unittest.TestCase):
    def setUp(self):
        titles = ('CREME TEST A 50 ML', 'CREME TEST A 100 ML', 'SAVON TEST B 60 G',
                  'HUILE TEST C 1 L', 'SAVON TEST D CITRON ET MIEL')
        self.engine = CoverageInterpreter(Search([
            {'sku': f'{i:03}', 'name': title, 'normalized': normalize(title)}
            for i, title in enumerate(titles, 1)]))

    def test_mixed_count_coordination_recovers_ambiguity_and_spans(self):
        source = 'Bonjour, 4 creme test a et savon test b 60 g : ٦'
        result = self.engine.interpret(source)
        self.assertEqual([row['quantity'] for row in result], [4, 6])
        self.assertEqual([source[slice(*row['quantity_span'])] for row in result], ['4', '٦'])
        self.assertFalse(eligible(result[0]))
        self.assertTrue(eligible(result[1]))

    def test_connector_in_title_and_filler_do_not_create_intentions(self):
        rows = self.engine.interpret('Salam\n3 savon test d citron et miel\nmerci')
        self.assertEqual(len(rows), 1)
        self.assertTrue(eligible(rows[0]))

    def test_missing_catalogue_reference_with_explicit_count_stays_pending(self):
        rows = self.engine.interpret('3 huile test c 1 l et creme totalement inconnue : 5')
        self.assertEqual([r['quantity'] for r in rows], [3, 5])
        self.assertEqual(rows[1]['total'], 0)
        self.assertEqual(rows[1]['pending'], 'clarification')

    def test_new_multilingual_operation_signals_block_review(self):
        for command in ('Je rectifie à six', 'بَدّل هادا', 'na9es chi jouj',
                        'n’en mets que trois puis annule le reste'):
            with self.subTest(command=command):
                draft = ConversationDraft(self.engine)
                draft.submit('4 savon test b 60 g', 0)
                draft.submit(command, 1)
                self.assertEqual(draft.rows[0]['quantity'], 4)
                with self.assertRaisesRegex(ValueError, 'correction'):
                    draft.review(2)
                draft.recover(2, 'Gardez-en 3')
                self.assertEqual(draft.review(3), {'003': 3})

    def test_explicit_addition_does_not_pause_an_existing_order(self):
        draft = ConversationDraft(self.engine)
        draft.submit('4 savon test b 60 g', 0)
        draft.submit('Je rajoute 3 huile test c 1 l', 1)
        self.assertEqual(draft.review(2), {'003': 4, '004': 3})
