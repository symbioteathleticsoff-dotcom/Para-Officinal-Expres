from itertools import permutations
import unittest

from catalogue import Search, normalize
from conversation import change_draft, turn
from dual_language import eligible
from structured_order import StructuredOrders, structured_input
from product_identification import identify, refresh_saved_candidates, restrict_explicit_brand


class ProductIdentificationTests(unittest.TestCase):
    def test_comma_list_keeps_two_missing_quantities_and_selects_standalone_soap(self):
        products = [('01', 'CYSTIPHANE BIORGA LOTION ANTI CHUTE 125 ML'),
                    ('02', 'HUILE LAVANTE 500 ML URIAGE'),
                    ('03', 'MUSTELA SAVON BB 100 GR'),
                    ('04', 'PROMO MUSTELA SAVON BB 100 GR + LINGETTES')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        rows = structured_input(index, 'Cystiphane lotion, Uriage huile lavante 500ml, Mustela savon 100g - 5')
        self.assertEqual([([item['sku'] for item in row['items']], row['quantity']) for row in rows],
                         [(['01'], None), (['02'], None), (['03'], 5)])
        self.assertTrue(eligible(rows[2]))

    def test_cerave_permutations_are_review_evidence_not_sku_choices(self):
        index = Search.load()
        spellings = {''.join(chars) for chars in permutations('cerave')}
        self.assertEqual(len(spellings), 360)
        for spelling in sorted(spellings - {'cerave'}):
            with self.subTest(spelling=spelling):
                bare = {**index.find(spelling, limit=8, allow_sku=False),
                        'query':spelling, 'quantity':6, 'intention_kind':'product'}
                identify(index, bare)
                self.assertEqual((bare['brand_suggestion'], bare['items'], bare['quantity']),
                                 ('CERAVE', [], 6))
                query = spelling + ' gel moussant 473 ml'
                detailed = {**index.find(query, limit=8, allow_sku=False),
                            'query':query, 'quantity':6, 'intention_kind':'product'}
                identify(index, detailed)
                self.assertEqual(detailed['items'][0]['sku'], '108393')
                self.assertTrue(detailed['review_required'])
                self.assertEqual((detailed['query'], detailed['quantity']), (query, 6))

    def test_transposed_brand_chat_and_list_preserve_quantity_without_adding(self):
        index = Search.load()
        service = StructuredOrders(index)
        self.addCleanup(service.close)
        draft = {'cart':{}, 'intentions':[]}
        _, reply, _ = turn(index, draft, '6 cervea', structured=service)
        self.assertIn('Vous vouliez dire CERAVE ?', reply)
        self.assertEqual((draft['intentions'][0]['quantity'],draft['intentions'][0]['skus']), (6,[]))
        row, = service(index, 'cervea gel moussant 473 ml - 6')
        self.assertEqual((row['items'][0]['sku'],row['quantity']), ('108393',6))
        self.assertFalse(eligible(row))
        self.assertEqual(draft['cart'], {})

    def test_brand_fallback_respects_exact_catalogue_words_and_variant_constraints(self):
        titles = [('01','CERAVE GEL 473 ML'), ('02','CERAVE GEL 236 ML'),
                  ('03','URIAGE GEL 473 ML'), ('04','ACEERV LOTION 250 ML')]
        index = Search([{'sku':sku,'name':name,'normalized':normalize(name)}
                        for sku,name in titles])
        row, = structured_input(index, 'ACeerv lotion 250 ml - 4')
        self.assertEqual([item['sku'] for item in row['items']], ['04'])
        self.assertNotIn('brand_suggestion', row)
        row, = structured_input(index, 'ceraev gel 500 ml - 4')
        self.assertEqual(row['items'], [])
        row, = structured_input(index, 'iruage gel 473 ml - 2')
        self.assertEqual([item['sku'] for item in row['items']], ['03'])
        self.assertFalse(eligible(row))

    def test_compact_ampoule_pack_preserves_count_and_per_ampoule_volume(self):
        products = [('01', 'SESDERMA C-VIT AMPOULES X 10 AMPOULES X 1.5 ML'),
                    ('02', 'SESDERMA C-VIT AMPOULES X 10 AMPOULES X 2 ML'),
                    ('03', 'SESDERMA C-VIT AMPOULES X 5 AMPOULES X 1.5 ML')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        phrase = 'Sesderma C-Vit ampoules x10 x1.5ml'
        for suffix, quantity in (('', None), (' - 4', 4)):
            with self.subTest(suffix=suffix):
                row, = structured_input(index, phrase + suffix)
                self.assertEqual([item['sku'] for item in row['items']], ['01'])
                self.assertEqual(row['quantity'], quantity)

    def test_combined_darija_color_and_pump_requires_both_for_verified_match(self):
        products = [('01', 'CERAVE GEL 473 ML'), ('02', 'CERAVE GEL 236 ML'),
                    ('03', 'CERAVE LOTION 473 ML'), ('04', 'CERAVE CREME 473 ML')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        index.visual_colors = {'01': {('label', 'green'), ('type', 'pump')},
                               '02': {('label', 'green')},
                               '03': {('label', 'green'), ('type', 'spray')},
                               '04': {('packaging', 'blue'), ('type', 'pump')}}
        row, = structured_input(index, 'cerave flacon khder b pompe - 6')
        self.assertEqual([(item['sku'], item['visual_compatibility']) for item in row['items']],
                         [('01', 'match'), ('02', 'unknown')])
        self.assertEqual(row['quantity'], 6)

    def test_deodorant_color_variants_use_catalogue_title_evidence(self):
        products = [('01', 'DEO BILLE MINIRAL BLEU CIEL VICHY'),
                    ('02', 'DEO BILLE ROSE VICHY'),
                    ('03', 'DEO BILLE BLEU VICHY'),
                    ('04', 'CREME ROSE VICHY'),
                    ('05', 'DEO BILLE ROSE AUTRE')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        for expression, sku in (('vichy deodorant bleu ciel', '01'), ('vichy deo rose', '02')):
            with self.subTest(expression=expression):
                row, = structured_input(index, expression + ' - 4')
                self.assertEqual([item['sku'] for item in row['items']], [sku])
                self.assertEqual(row['quantity'], 4)

    def test_reordered_mustela_baby_soap_matches_the_standalone_title(self):
        products = [('01', 'MUSTELA SAVON BB 100 GR'),
                    ('02', 'PROMO MUSTELA SAVON BB 100 GR + LINGETTES'),
                    ('03', 'MUSTELA SAVON BB 200 GR')]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        phrase = 'savon mustela bébé 100g'
        self.assertEqual(index.unique_mustela_alias(phrase), '01')
        row, = structured_input(index, phrase + ' - 5')
        self.assertEqual(([item['sku'] for item in row['items']], row['quantity']), (['01'], 5))
        self.assertTrue(eligible(row))

    def test_saved_arabic_miss_can_be_recovered_and_explicitly_added(self):
        name = 'HUILE LAVANTE 1L URIAGE'
        index = Search([{'sku': '01', 'name': name, 'normalized': normalize(name)}])
        row = {'id': 'request', 'query': 'زيت أوريـاج للدوّش 1 لتر', 'skus': [],
               'total': 0, 'quantity': 8, 'review_required': True, 'original_miss': True,
               'pending': None}
        visible = {**row, 'items': []}
        refresh_saved_candidates(index, visible)
        self.assertEqual([item['sku'] for item in visible['items']], ['01'])
        state = {'cart': {}, 'intentions': [row]}
        change_draft(state, {'action': 'add', 'choices': [
            {'id': 'request', 'sku': '01', 'quantity': 8}]}, index)
        self.assertEqual(state['cart'], {'01': 8})

    def test_arabic_script_list_keeps_volume_separate_from_quantity(self):
        products = [
            ('01', 'SAVON NOVOBAC (COMED)'),
            ('02', 'HUILE LAVANTE 1L URIAGE'),
            ('03', 'HUILE LAVANTE 500 ML URIAGE'),
            ('04', 'CERAVE CREME MAINS REPARATRICE 50 ML'),
            ('05', 'CERAVE CREME MAINS REPARATRICE 100 ML'),
        ]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        rows = structured_input(index, 'صابون نوڤوباك - ١٥\n'
                                'زيت أوريـاج للدوّش ١ لتر - ٨\n'
                                'كريم اليدين سيرافي ٥٠ مل - ١٠')
        self.assertEqual([([item['sku'] for item in row['items']], row['quantity']) for row in rows],
                         [(['01'], 15), (['02'], 8), (['04'], 10)])

    def test_saved_fallback_list_refreshes_when_exact_title_is_now_understood(self):
        items = [{'name': name, 'sku': sku} for sku, name in (
            ('01', "EUCERIN CREME PIED 10% D'UREE"),
            ('02', "SUPP PROMO EUCERIN CREME PIED 10% D'UREE"),
            ('03', 'EUCERIN EMOLLIENT CORPS REP10%'),
        )]
        index = Search([{**item, 'normalized': normalize(item['name'])} for item in items])
        row = {'query': 'eucerin creme dyal rjlin 10% uree', 'items': items,
               'total': 9, 'quantity': 8, 'review_required': True}
        manual = {**row, 'manual_lookup': True}
        refresh_saved_candidates(index, row)
        refresh_saved_candidates(index, manual)
        self.assertEqual((row['total'], row['items'], row['quantity']), (1, items[:1], 8))
        self.assertEqual(manual['items'], items)

    def test_darija_shower_oil_keeps_brand_type_and_volume(self):
        items = [{'name': name, 'sku': sku} for sku, name in (
            ('01', 'HUILE LAVANTE 1L URIAGE'),
            ('02', 'ATODERM HUILE DE DOUCHE 1 LITRE'),
            ('03', 'URIAGE EAU NETTOYANTE 1 LITRE'),
            ('04', 'HUILE LAVANTE 500 ML URIAGE'),
        )]
        index = Search([{**item, 'normalized': normalize(item['name'])} for item in items])
        row, = structured_input(index, 'uriage zit dyal douche 1 litre - 6')
        self.assertEqual(([item['sku'] for item in row['items']], row['quantity']), (['01'], 6))

    def test_explicit_brand_excludes_unrelated_fallbacks(self):
        items = [{'name': "EUCERIN CREME PIED 10% D'UREE", 'sku': '01'},
                 {'name': "BABE CREME REPARATRICE PIEDS 10% D'UREE", 'sku': '02'},
                 {'name': 'CETAPHIL CREME PIED 10% UREE', 'sku': '03'}]
        row = {'query': 'eucerin creme dyal rjlin 10% uree', 'items': items, 'total': 3}
        restrict_explicit_brand(row)
        self.assertEqual((row['total'], row['items']), (1, items[:1]))
        index = Search([{**item, 'normalized': normalize(item['name'])} for item in items])
        resolved, = structured_input(index, row['query'] + ' - 8')
        self.assertEqual(([item['sku'] for item in resolved['items']], resolved['quantity']), (['01'], 8))

    def test_darija_hand_cream_keeps_the_requested_volume(self):
        products = [
            ('01', 'CERAVE CREME MAINS REPARATRICE 50 ML'),
            ('02', 'CERAVE CREME MAINS REPARATRICE 100 ML'),
        ]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        for hands in ('lidin', 'lydin', "l'idin"):
            with self.subTest(hands=hands):
                row, = structured_input(index, f'creme dyal {hands} cerave 50ml - 4')
                self.assertEqual([item['sku'] for item in row['items']], ['01'])
                self.assertEqual(row['quantity'], 4)

    def test_label_spellings_keep_volume_and_flag_spf_alternative(self):
        products = [
            ('01', 'EAU THERMALE 150 MLVICHY'),
            ('02', 'VICHY EAU THERMALE 300 ML'),
            ('03', 'AVENE CICALFATE MULTIPROTECTION SPF 50+ 30 ML'),
            ('04', 'AVENE CICALFATE MULTIPROTECTION SPF 50+ 40 ML'),
        ]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        water, cream = structured_input(
            index, 'vichi eau thermal 150ml - 10, avenn cicalfat spf50 30ml - 7')
        self.assertEqual(([item['sku'] for item in water['items']], water['quantity']), (['01'], 10))
        self.assertEqual(([item['sku'] for item in cream['items']], cream['quantity']), (['03'], 7))
        self.assertEqual(cream['pending'], 'clarification')
        self.assertFalse(eligible(cream))

    def setUp(self):
        products = [('0007','FOTIPHANE LOTION 125 ML'), ('0008','FOTIPHANE LOTION 250 ML'),
                    ('0009','DELTAPHANE LOTION 125 ML'), ('0010','DELTAPHANE SHAMPOOING 125 ML'),
                    ('11','CERAVE GEL 125 ML'), ('12','CERAVE GEL 250 ML'),
                    ('13','CERAVE CREME 125 ML'), ('14','CERAVE GEL 500 ML'),
                    ('15','CERAVE LOTION 125 ML'), ('16','LOTION GAMMA 250 ML'),
                    ('17','LOTION GAMMA 250 ML'), ('18','SENSIBIO H2O 125 ML'),
                    ('19','SENSIBIO H2O 250 ML')]
        self.idx = Search([{'sku':sku,'name':title,'normalized':normalize(title)} for sku,title in products])
        self.idx.visual_colors = {'11':{('packaging','green')},'12':{('packaging','blue')},
                                  '13':{('label','green')},'14':{('type','pump')},
                                  '18':{('cap','pink')},'19':{('cap','pink')}}
        self.idx.visual_photos = {sku:'fixture' for sku in self.idx.visual_colors}

    def review(self, text):
        row, = structured_input(self.idx,text)
        return row

    def test_phonetic_variant_preserves_type_and_volume(self):
        row = self.review('fotifan lotion 250 ml - 6')
        self.assertEqual(row['items'][0]['sku'],'0008')
        self.assertEqual(row['quantity'],6)
        self.assertFalse(eligible(row))
        self.assertNotIn('0007',[item['sku'] for item in row['items']])

    def test_unique_exact_family_and_type_is_preselected(self):
        row = self.review('Deltaphane lotion - 6')
        self.assertTrue(eligible(row))
        self.assertEqual((row['items'][0]['sku'],row['quantity']),('0009',6))

    def test_variant_and_duplicate_titles_require_explicit_choice(self):
        for text in ('Fotiphane lotion - 2','Lotion Gamma 250 ml - 2','Fotifan lotion 250 ml - 2'):
            with self.subTest(text=text):
                self.assertFalse(eligible(self.review(text)))

    def test_verified_incompatibility_is_distinct_from_unknown(self):
        row = self.review('CeraVe khder - 3')
        items = {item['sku']:item['visual_compatibility'] for item in row['items']}
        self.assertEqual(items['11'],'match')
        self.assertEqual(items['15'],'unknown')
        self.assertNotIn('12',items)
        self.assertFalse(eligible(row))

    def test_pump_and_volume_are_both_required(self):
        row = self.review('CeraVe li fih pompa 500 ml - 3')
        self.assertEqual([(item['sku'],item['visual_compatibility']) for item in row['items']], [('14','match')])
        self.assertFalse(eligible(row))

    def test_parent_brand_and_volume_include_range_titles(self):
        row = self.review('Bioderma 125 ml bouchon rose - 3')
        self.assertEqual([(item['sku'],item['visual_compatibility']) for item in row['items']], [('18','match')])
        self.assertFalse(eligible(row))

    def test_spelling_repair_preserves_weight_and_all_range_choices(self):
        products = [
            ('01', 'MUSTELA SAVON BB 100 GR'),
            ('02', 'MUSTELA SAVON BB 200 GR'),
            ('03', 'OTHER SAVON BB 100 GR'),
            ('04', 'EUCERIN AQUAPHOR BAUME'),
            ('05', 'EUCERIN AQUAPHOR BAUME LEVRES'),
        ]
        index = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                        for sku, name in products])
        soap, balm = structured_input(
            index, 'mustilla savon bébé 100g - 5, youcerin aquafor - 8')
        self.assertEqual([item['sku'] for item in soap['items']], ['01'])
        self.assertEqual([item['sku'] for item in balm['items']], ['04', '05'])
        self.assertEqual((soap['quantity'], balm['quantity']), (5, 8))
        self.assertFalse(eligible(soap))
        self.assertFalse(eligible(balm))
