import unittest

from catalogue import Search
from conversation import turn
from visual_catalogue import visual_query


class Phase11Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()

    def test_rejected_count_is_scoped_and_conflicting_count_stays_pending(self):
        line, = self.index.interpret('Zid 3 savon Novobac, machi 5')
        self.assertEqual(3,line['quantity'])
        self.assertIn('machi 5',line['original'])
        line, = self.index.interpret('Zid 3 savon Novobac, pas 3.')
        self.assertIsNone(line['quantity'])
        self.assertEqual('clarification',line['pending'])
        lines = self.index.interpret('3 savon Novobac, pas 5 lotions Cystiphane')
        self.assertEqual(2,len(lines))

    def test_visual_vocabulary_keeps_explicit_constraints(self):
        self.assertEqual('la roche posay',visual_query('La Roche-Posay li b orange')[1])
        self.assertEqual('pump',visual_query('Eucerin li fih pompe')[2])
        self.assertEqual('white',visual_query('Vichy lbyed')[2])
        self.assertIsNone(visual_query('CeraVe pas vert'))
        state = {'cart':{}}
        turn(self.index,state,'Bghit 3 CeraVe khder 473 ml')
        row, = state['intentions']
        self.assertTrue(row['review_required'])
        self.assertEqual(3,row['quantity'])
        self.assertTrue(row['skus'])
        self.assertTrue(all('473ml' in self.index.names[sku].split() for sku in row['skus']))
