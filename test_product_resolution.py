import unittest

from catalogue import Search, normalize
from product_resolution import ProductResolver


class ProductResolutionTests(unittest.TestCase):
    def resolver(self, *names):
        return ProductResolver(Search([
            {'sku': f'{i:05}', 'name': name, 'normalized': normalize(name)}
            for i, name in enumerate(names, 1)
        ]))

    def row(self, resolver, query, **overrides):
        return {'query': query, 'quantity': 7, 'quantity_span': [0, 1],
                'product_span': [2, 2 + len(query)], 'pending': None,
                'total': len(resolver.index.products),
                'items': list(resolver.index.products.values()), **overrides}

    def test_exact_title_preserves_identity_and_count(self):
        resolver = self.resolver('NUXE HUILE 50 ML', 'NUXE HUILE 50 ML PROMO', 'NUXE HUILE 100 ML')
        row = self.row(resolver, 'nuxe huile 50ml')
        result, = resolver.resolve([row])
        self.assertEqual([item['sku'] for item in result['items']], ['00001'])
        self.assertEqual(result['quantity'], 7)
        self.assertEqual(result['quantity_span'], [0, 1])
        self.assertEqual(row['total'], 3)
        self.assertEqual(resolver.resolve([row], 'discriminated'), [row])

    def test_duplicate_and_reordered_titles_stay_pending(self):
        for rival in ('NUXE HUILE 50 ML', 'HUILE NUXE 50 ML'):
            resolver = self.resolver('NUXE HUILE 50 ML', rival)
            row = self.row(resolver, 'nuxe huile 50 ml')
            self.assertEqual(resolver.resolve([row]), [row])

    def test_approximate_volume_pack_and_operation_stay_pending(self):
        resolver = self.resolver('NUXE HUILE 50 ML', 'NUXE HUILE 100 ML')
        for query in ('nux huile 50ml', 'nuxe huile 75ml', 'nuxe huile 50ml x2',
                      'nuxe huile 50ml sans nuxe'):
            row = self.row(resolver, query)
            self.assertEqual(resolver.resolve([row]), [row])
        for overrides in ({'operations': ['set']}, {'review_required': True},
                          {'quantity_span': None}, {'quantity': 10000}, {'pending': 'condition'}):
            row = self.row(resolver, 'nuxe huile 50ml', **overrides)
            self.assertEqual(resolver.resolve([row]), [row])

    def test_variant_policy_requires_all_rivals_to_be_disproved(self):
        resolver = self.resolver('NUXE HUILE 50 ML', 'NUXE HUILE 100 ML')
        row = self.row(resolver, 'nuxe huile 50 ml')
        self.assertEqual(resolver.resolve([row], 'discriminated')[0]['total'], 1)
        incomplete = {**row, 'total': 3}
        self.assertEqual(resolver.resolve([incomplete], 'discriminated'), [incomplete])

    def test_detached_contradiction_preserves_previous_review(self):
        resolver = self.resolver('NUXE HUILE 50 ML', 'NUXE HUILE 100 ML')
        first = self.row(resolver, 'nuxe huile 50 ml')
        second = self.row(resolver, 'mais le flacon 100 ml', quantity=None)
        self.assertEqual(resolver.resolve([first, second]), [first, second])
