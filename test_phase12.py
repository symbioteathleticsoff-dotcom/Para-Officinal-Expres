import unittest

from catalogue import Search
from order_graph import clauses
from acquire_catalogue_media import HTTPStatus


class Phase12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()

    def test_explicit_balanced_allocation_keeps_one_intention(self):
        line, = self.index.interpret('8 lotions Cystiphane, 3 pour la vitrine et 5 pour la réserve')
        self.assertEqual(8,line['quantity'])
        self.assertEqual([3,5],[entry['quantity'] for entry in line['allocation_evidence']])
        rows = self.index.interpret('8 lotions Cystiphane, 3 pour la vitrine et 4 pour la réserve')
        self.assertEqual(3,len(rows))
        rows = self.index.interpret('8 lotions Cystiphane, 3 pour la vitrine et 5 savon Novobac')
        self.assertEqual(3,len(rows))
        self.assertTrue(any(row['items'] and row['items'][0]['sku']=='2102' for row in rows))

    def test_clause_source_trace(self):
        text = 'Bghit 3 savon Novobac, zid lia 2 lotion Cystiphane.'
        result = clauses(text)
        self.assertEqual([3,2],[node['quantity'] for node in result])
        for node in result:
            start,end = node['span']
            self.assertEqual(node['source'],text[start:end])

    def test_http_reason_preserves_status(self):
        self.assertEqual(429,HTTPStatus(429).status)

    def test_verified_teacher_import_is_pending_and_checks_request_digest(self):
        from contextlib import closing
        from hashlib import sha256
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from catalogue import connect, migrate
        from interpretation_provider import PROPERTIES, proposal_request_body
        from learning_evidence_import import CONFIG, MAX_OUTPUT, import_verified
        from order_language import fragments

        text = 'Bghit 5 savon novobaqqq'
        session = 'a'*32
        sources = [original for original,_ in fragments(text)]
        digest = sha256(proposal_request_body(CONFIG,sources,MAX_OUTPUT)).hexdigest()
        proposal = {**dict.fromkeys(PROPERTIES),'source_id':1,'action':'add',
                    'description':'savon Novobac','quantity':5}
        with TemporaryDirectory() as directory:
            path = Path(directory)/'test.sqlite3'
            migrate(path)
            with closing(connect(path)) as db, db:
                db.execute("""INSERT INTO ai_sessions(id,scope,request_hash,model,effort,status,proposal)
                    VALUES (?,?,?,?,?,'accepted',?)""",(session,'phase12-teaching:TEACH-01',digest,
                    CONFIG.model,CONFIG.effort,json.dumps({'operations':[proposal],'usage':{}})))
                db.execute("""INSERT INTO ai_attempts(session_id,attempt,status,reserved_microusd,provider_request_id)
                    VALUES (?,1,'completed',1,'synthetic-fixture')""",(session,))
                body = {'session':session,'case':'TEACH-01','input':text,'sku':'2102','quantity':5,
                        'reason':'Synthetic independent test evidence'}
                identifier = import_verified(db,self.index,body,'unit test')
                self.assertEqual('pending',db.execute('SELECT status FROM learning_rules WHERE id=?',
                                                      (identifier,)).fetchone()[0])
                with self.assertRaises(ValueError):
                    import_verified(db,self.index,{**body,'input':'Bghit 5 savon novobaqq'},'unit test')

    def test_independent_scorer_keeps_clarification_separate(self):
        from independent_review import evaluate_case
        case = {'id':'IND-001','input':'Bghit 3 savon Novobac','outcome':'order',
                'clarification':'no','items':[{'sku':'2102','quantity':3}]}
        result = evaluate_case(case,self.index)
        self.assertTrue(result['strict'])
        self.assertEqual(0,result['wrong_selections'])
        self.assertFalse(evaluate_case({**case,'clarification':'yes'},self.index)['strict'])
        case['items'] = [{'sku':'2102','quantity':4}]
        self.assertEqual(1,evaluate_case(case,self.index)['wrong_selections'])

    def test_unanchored_packaging_does_not_guess_product_or_count(self):
        from conversation import turn
        for text,packaging in [('Dak tube sghir','tube'),('Dak coffret fih jouj produits','pack')]:
            with self.subTest(text=text):
                state = {'cart':{}}
                _,reply,event = turn(self.index,state,text)
                row, = state['intentions']
                self.assertEqual(packaging,row['visual']['type'])
                self.assertIsNone(row['quantity'])
                self.assertEqual([],row['skus'])
                self.assertTrue(row['review_required'])
                self.assertEqual({},state['cart'])

    def test_composer_dash_list_uses_live_chat_parser(self):
        from conversation import turn
        items = ['Novobac - 10','Cystiphane lotion - 5','Uriage huile lavante 1L - 8']
        for separator in (', ','\n'):
            state = {'cart':{}}
            turn(self.index,state,separator.join(items))
            rows = state['intentions']
            self.assertEqual([10,5,8],[row['quantity'] for row in rows])
            self.assertIn('2102',rows[0]['skus'])
            self.assertEqual(['630'],rows[1]['skus'])
            self.assertEqual(['113651'],rows[2]['skus'])
            self.assertEqual({},state['cart'])

    def test_dash_list_does_not_treat_an_order_count_as_subtraction(self):
        line, = self.index.interpret('10 savon Novobac - 5')
        self.assertEqual('clarification',line['pending'])
