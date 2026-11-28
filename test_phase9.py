import unittest

from candidate_retrieval import attributes, catalogue_facts, learned_constraints_supported, validate


class EligibilityTests(unittest.TestCase):
    def test_attributes_keep_expressions_and_distinguish_quantity(self):
        attrs = list(attributes('huile lavante Uriage 100 cl sans teinte'))
        self.assertIn(('volume','1000ml','100 cl'), [(c.role,c.value,c.source) for c in attrs])
        self.assertTrue(any(c.excluded and c.value == 'teinte' for c in attrs))

    def test_contradictions_remain_ineligible(self):
        for query, name, role in (
            ('huile Uriage', 'HUILE BIODERMA 1000 ML', 'brand'),
            ('savon Novobac', 'LINGETTES NOVOBAC X 120 UNITES', 'category'),
            ('gel 473 ml', 'GEL 236 ML', 'volume'),
            ('gel 50 g', 'GEL 25 G', 'weight'),
            ('minoxidil 5%', 'MINOXIDIL 2%', 'concentration'),
            ('SPF50+', 'CREME SPF30', 'spf'),
            ('gel beige', 'GEL DORE', 'tint'),
            ('bande 3m x 7cm', 'BANDE 3 M X 5 CM', 'dimension'),
            ('aiguille 25G', 'AIGUILLE 23G', 'gauge'),
            ('masque boîte de 50', 'MASQUE X 10 UNITES', 'pack'),
            ('savon standard', 'SAVON PROMO', 'packaging'),
            ('gel sans coffret', 'COFFRET GEL', 'packaging'),
        ):
            with self.subTest(query=query):
                self.assertIn((role, 'CONTRADICTION'),
                              [(c.role,status) for c,status in validate(attributes(query),catalogue_facts(name))])

    def test_missing_catalogue_data_remains_unknown(self):
        decisions = validate(attributes('gel Uriage 500 ml sans coffret'), catalogue_facts('GEL URIAGE'))
        self.assertEqual({'category':'MATCH','brand':'MATCH','volume':'UNKNOWN','packaging':'UNKNOWN'},
                         {c.role:status for c,status in decisions})

    def test_alias_rules_cannot_replace_explicit_identity_or_variant(self):
        self.assertFalse(learned_constraints_supported('gel obscur Uriage', 'GEL BIODERMA'))
        self.assertFalse(learned_constraints_supported('gel obscur 500 ml', 'GEL 250 ML'))
        self.assertFalse(learned_constraints_supported('gel obscur en tube', 'GEL 500 ML'))
        self.assertTrue(learned_constraints_supported('gel obscur Uriage', 'GEL URIAGE 500 ML'))

    def test_review_only_catalogue_abbreviation_expansion_preserves_variant(self):
        from catalogue import Search
        index = Search.load()
        for phrase, expected in (
            ('Mustela lait de toilette bébé 200 ml', '1464'),
            ('Uriage première eau de soin senteur 50 ml', '110647'),
        ):
            with self.subTest(phrase=phrase):
                results = index.find(phrase)
                self.assertIn(expected, {item['sku'] for item in results['items']})
                self.assertTrue(results['review_required'])
        self.assertNotIn('110647', {i['sku'] for i in
                                   index.find('Uriage première eau de soin senteur 75 ml')['items']})

    def test_exact_mustela_title_with_catalogue_abbreviation_is_preselected(self):
        from catalogue import Search
        from conversation import turn
        index = Search.load()
        state = {'cart':{}}
        turn(index,state,'Mustela Hydra bébé visage 40ml - 3')
        row, = state['intentions']
        self.assertEqual(['21'],row['skus'])
        self.assertEqual(3,row['quantity'])
        self.assertFalse(row['review_required'])
        self.assertEqual({},state['cart'])
        self.assertFalse(index.exact_mustela_alias('Mustela Hydra bébé visage 75ml','21'))

    def test_compact_measure_dash_order_resolves_three_standalone_products(self):
        from catalogue import Search
        from conversation import turn
        index = Search.load()
        text = 'Mustela savon bébé 100g-15, Nuxe Very Rose eau micellaire 100ml-6, SVR Physiopure eau micellaire 200ml-10'
        first = text.split(', ')[0]
        state = {'cart':{},'intentions':[{'id':'previous-miss','query':first,'original':first,
                 'skus':[],'quantity':None,'pending':None,'original_miss':True}]}
        turn(index,state,text)
        self.assertEqual([(['108479'],15),(['112186'],6),(['1115'],10)],
                         [(row['skus'],row['quantity']) for row in state['intentions']])
        self.assertFalse(any(row['review_required'] for row in state['intentions']))
        self.assertEqual({},state['cart'])
