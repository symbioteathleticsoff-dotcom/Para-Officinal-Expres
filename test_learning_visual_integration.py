from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catalogue import Search, connect, migrate, normalize
from dual_language import eligible
import learning
from structured_order import StructuredOrders
from visual_proposals import proposal_cues


class StructuredLearningTests(unittest.TestCase):
    def test_private_and_global_rules_survive_reopen_and_shared_engine_does_not_leak(self):
        names = {'007':'NOVOBAC SAVON TUBE 125 ML 2 %','008':'CERAVE GEL 250 ML','009':'CREME TEST 75 ML'}
        index = Search([{'sku':sku,'name':title,'normalized':normalize(title)} for sku,title in names.items()])
        version = learning.catalogue_version(index)
        service = StructuredOrders(index)
        self.addCleanup(service.close)
        with TemporaryDirectory() as temp:
            path = Path(temp)/'learning.db'
            migrate(path)
            db = connect(path)
            private = learning.propose(db,index,version,'alias','nverbik zulkane','007',
                                       'customer_selection','test','owner-a')
            global_rule = learning.propose(db,index,version,'alias','gribane vaboux','009',
                                           'fixture','synthetic')
            for rule in (private,global_rule):
                learning.review(db,index,version,rule,'approve','fixture reviewer','synthetic control')
            db.commit()
            db.close()

            def run(owner,text):
                db = connect(path)
                try:
                    return service(learning.LearnedIndex(index,db,version,owner),text)
                finally:
                    db.close()

            requests = [('owner-a','NVERBIK ZULKANE - 5; CERAVE GEL 250 ML : 2'),
                        ('owner-b','nverbik zulkane - 7; gribane vaboux × 11')]
            with ThreadPoolExecutor(2) as pool:
                left,right = list(pool.map(lambda args:run(*args),requests))
            self.assertEqual([(r['quantity'],r.get('learned_rule')) for r in left],[(5,private),(2,None)])
            self.assertTrue(eligible(left[0]))
            self.assertEqual([(r['quantity'],r.get('learned_rule')) for r in right],[(7,None),(11,global_rule)])
            for suffix,expected in [('125 ml',private),('250 ml',None),('2 %',private),('3 %',None),
                                    ('tube',private),('flacon',None),('cerave',None),('novobac',private)]:
                with self.subTest(suffix=suffix):
                    row, = run('owner-a',f'nverbik zulkane {suffix} : 8')
                    self.assertEqual(row.get('learned_rule'),expected)
            row, = run('owner-a','nverbik zulkane pompe : 8')
            self.assertIsNone(row.get('learned_rule'))
            index.visual_colors = {'007':{('type','pump')}}
            row, = run('owner-a','nverbik zulkane pompe : 8')
            self.assertEqual(row.get('learned_rule'),private)
            row, = run('owner-a','nverbik zulkanez - 9')
            self.assertIsNone(row.get('learned_rule'))
            db = connect(path)
            learning.review(db,index,version,private,'disable','fixture reviewer','rollback')
            db.commit()
            db.close()
            row, = run('owner-a','nverbik zulkane - 3')
            self.assertIsNone(row.get('learned_rule'))

    def test_color_requires_foreground_and_agreement(self):
        green = [{'color':'green','image_fraction':.30}]
        blue = [{'color':'blue','image_fraction':.30}]
        evidence = {'dimensions_sample':[100,100],
                    'silhouette':{'foreground_bounds':[20,10,80,90]},
                    'packaging_colors':green, 'label_region_colors':green}
        self.assertEqual(proposal_cues(evidence,green),{('label','green'),('packaging','green')})
        self.assertEqual(proposal_cues(evidence,blue),set())
        evidence['silhouette']['foreground_bounds'][0] = 0
        self.assertEqual(proposal_cues(evidence,green),set())

    def test_photo_proposal_is_review_only_and_verified_conflict_wins(self):
        index = Search([{'sku':str(n),'name':f'CERAVE GEL {n} ML',
                         'normalized':normalize(f'CERAVE GEL {n} ML')} for n in range(20,24)])
        index.visual_colors = {'20':{('packaging','blue')},'21':{('packaging','green')}}
        index.visual_proposals = {sku:{('packaging','green')} for sku in ('20','22')}
        service = StructuredOrders(index)
        self.addCleanup(service.close)
        row, = service(index,'cerave khder - 3')
        self.assertEqual([(x['sku'],x['visual_compatibility']) for x in row['items']],
                         [('21','match'),('22','proposed'),('23','unknown')])
        self.assertFalse(eligible(row))
