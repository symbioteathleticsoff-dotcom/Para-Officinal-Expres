import unittest

from release_evaluation import assisted, first_pass


class ReleaseEvaluationTests(unittest.TestCase):
    def test_first_pass_separates_product_and_quantity_errors(self):
        class Engine:
            def interpret(self, _):
                return [{'items': [{'sku': sku}], 'total': 1, 'pending': None, 'quantity': quantity}
                        for sku, quantity in [('0001', 2), ('0002', 1)]]
        case = {'id':'IND-001','input':'synthetic only','items':[{'sku':'0001','quantity':3},
                 {'sku':'0003','quantity':9}],'outcome':'order','clarification':'no'}
        result = first_pass(case, Engine())
        self.assertEqual((result['wrong_products'], result['wrong_quantities'],
                          result['unresolved_expected']), (1, 1, 1))
        self.assertFalse(result['strict'])

    def test_assisted_requires_confirmation_and_measured_time(self):
        case = {'outcome':'order','items':[{'sku':'0001','quantity':3}]}
        observed = {'cart':{'0001':3}, 'simulated_confirmed':False, 'preparation_seconds':45,
                    'necessary_clarifications':1, 'unnecessary_clarifications':0}
        products = {'0001':{}}
        self.assertFalse(assisted(case,observed,products)['strict'])
        self.assertTrue(assisted(case,{**observed,'simulated_confirmed':True},products)['strict'])
        with self.assertRaises(ValueError):
            assisted(case,{**observed,'cart':{'1':3}},products)
