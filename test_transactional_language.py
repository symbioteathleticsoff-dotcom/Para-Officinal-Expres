import unittest

from catalogue import Search, normalize
from transactional_language import ConversationDraft, TransactionalInterpreter


class TransactionTests(unittest.TestCase):
    def setUp(self):
        catalogue = [('001', 'CREME TEST 50 ML'), ('002', 'CREME TEST 100 ML'),
                     ('003', 'SAVON TEST 60 G')]
        engine = TransactionalInterpreter(Search([
            {'sku': sku, 'name': name, 'normalized': normalize(name)} for sku, name in catalogue]))
        self.order = ConversationDraft(engine)

    def send(self, *texts):
        for text in texts:
            self.order.submit(text, self.order.revision)

    def test_repeated_set_increase_and_decrease(self):
        self.send('5 CREME TEST 50 ML', 'Reviens à deux pour CREME TEST 50 ML',
                  'Zidhom 4', 'Na9si 1')
        self.assertEqual(self.order.review(self.order.revision), {'001': 5})
        self.assertEqual([e['after'] for e in self.order.rows[0]['operations']], [2, 6, 5])

    def test_ambiguous_scope_blocks_confirmation_until_explicit_retry(self):
        self.send('5 CREME TEST 50 ML', '3 SAVON TEST 60 G', 'Reviens à deux')
        before = self.order.revision
        self.assertEqual([r['quantity'] for r in self.order.rows], [5, 3, None])
        with self.assertRaisesRegex(ValueError, 'correction'):
            self.order.review(before)
        with self.assertRaises(ValueError):
            self.order.recover(before, '')
        self.assertEqual(self.order.revision, before)
        self.order.recover(before, 'Reviens à deux pour SAVON TEST 60 G')
        self.assertEqual(self.order.review(before+1), {'001': 5, '003': 2})
        with self.assertRaises(ValueError):
            self.order.review(before)

    def test_negation_and_contradictory_count_never_commit(self):
        self.send('5 CREME TEST 50 ML', 'Gardez-en 9 mais pas neuf')
        self.assertEqual(self.order.rows[0]['quantity'], 5)
        with self.assertRaises(ValueError):
            self.order.review(self.order.revision)
        self.order.recover(self.order.revision)
        self.send('Ne mets pas deux')
        with self.assertRaises(ValueError):
            self.order.review(self.order.revision)

    def test_cancel_and_replace_keep_intention_identity(self):
        self.send('5 CREME TEST 50 ML', '3 SAVON TEST 60 G',
                  'Annule SAVON TEST 60 G', 'Remplace-le par 100 ml, même quantité')
        self.assertEqual(self.order.review(self.order.revision), {'002': 5})
        self.assertEqual(len(self.order.rows), 2)
        self.assertEqual(self.order.rows[0]['intention_span'], [2, 18])

    def test_explicit_catalogue_choice_and_quantity(self):
        self.send('creme test')
        self.order.choose(self.order.rows[0]['product_span'], '002', 3, 1)
        self.send('Gardez-en 4')
        self.assertEqual(self.order.review(self.order.revision), {'002': 4})

    def test_unknown_named_target_does_not_modify_unrelated_products(self):
        self.send('5 CREME TEST 50 ML', 'Reviens à deux pour savon inconnu')
        self.assertEqual(self.order.rows[0]['quantity'], 5)
        self.assertEqual(self.order.rows[-1]['contextual_operation']['candidate_targets'], [])
        with self.assertRaises(ValueError):
            self.order.review(self.order.revision)

    def test_inline_pending_keeps_initial_reference_during_retry(self):
        self.send('5 CREME TEST 50 ML, reviens à quantité inconnue')
        self.assertEqual(self.order.rows[0]['quantity'], 5)
        with self.assertRaises(ValueError):
            self.order.review(self.order.revision)
        self.order.recover(self.order.revision, 'Reviens à trois')
        self.assertEqual(self.order.review(self.order.revision), {'001': 3})
