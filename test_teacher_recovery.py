import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from hashlib import sha256
import sys
sys.path.insert(0, str(Path(__file__).parent/'tests'))
import teacher_run as t
import teacher_review as r


class TeacherRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'ledger'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.rows = t.packet()
        self.counts = {x['id']: {'input_tokens': 1500,
                                 'body_sha256': sha256(t.body(x)).hexdigest()} for x in self.rows}

    def reply(self, data, over=False):
        identifier = json.loads(json.loads(data)['input'])['id']
        value = dict.fromkeys(t.FIELDS, '')
        value.update(id=identifier, operation='set', source_span=[0, 1], count_span=None,
                     target_span=None, conflicts=[], constraints=[])
        return {'model': t.MODEL, 'service_tier': 'default', 'status': 'completed',
                'usage': {'input_tokens': 1501 if over else 1000, 'output_tokens': 300,
                          'output_tokens_details': {'reasoning_tokens': 100}},
                'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps(value)}]}]}

    def test_full_batch_reserves_at_most_92400_and_never_retries(self):
        t.run(self.db, self.rows, self.counts, self.reply)
        self.assertEqual(self.db.execute('SELECT count(*),sum(reserved),sum(usage_cost) FROM attempts').fetchone(),
                         (20, 92400, 42000))
        t.run(self.db, self.rows, self.counts, lambda _: self.fail('attempt repeated'))

    def test_unknown_usage_halts_later_requests(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            t.run(self.db, self.rows, self.counts, lambda data: self.reply(data, True))
        self.assertEqual(self.db.execute('SELECT state,reserved FROM attempts').fetchone(),
                         ('unexpected_usage', 4620))
        with self.assertRaises(ValueError):
            t.run(self.db, self.rows, self.counts, lambda _: self.fail('unexpected dispatch'))

    def test_interrupt_and_restart_keep_reservation(self):
        def interrupted(_):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            t.run(self.db, self.rows, self.counts, interrupted)
        with sqlite3.connect(self.path) as restarted:
            with self.assertRaises(ValueError):
                t.run(restarted, self.rows, self.counts, lambda _: self.fail('interrupted attempt retried'))

    def test_evidence_bound_to_exact_payload(self):
        evidence = {'model': t.MODEL, 'source': 'provider_verified_exact', 'cases': self.counts}
        t.verify_counts(self.rows, evidence)
        self.counts[self.rows[0]['id']]['input_tokens'] = 2001
        with self.assertRaises(ValueError):
            t.verify_counts(self.rows, evidence)

    def test_review_persists_valid_choices_and_rejects_invalid_sku(self):
        r.setup(self.db)
        r.record(self.db, 'TEACH-01', 'fixture employee', 'correct',
                 [{'sku':'0001','quantity':2}], 'fixture evidence', {'0001':{}})
        with self.assertRaises(ValueError):
            r.record(self.db, 'TEACH-01', 'fixture employee', 'correct',
                     [{'sku':'1','quantity':2}], 'fixture evidence', {'0001':{}})
        with sqlite3.connect(self.path) as reopened:
            self.assertEqual(reopened.execute('SELECT decision FROM reviews').fetchall(), [('correct',)])

    def test_retrieval_development_control_preserves_volume_and_review(self):
        from candidate_retrieval import Retrieval
        from catalogue import Search, normalize
        catalogue = Search([{'sku': sku, 'name': name, 'normalized': normalize(name)}
                            for sku, name in (('0001', 'URIAGE HUILE LAVANTE 500 ML'),
                                              ('0002', 'URIAGE HUILE LAVANTE 1 L'),
                                              ('0003', 'URIAGE HUILE LAVANTE 500 ML'))])
        engine = Retrieval(catalogue)
        self.addCleanup(engine.close)
        result = engine.retrieve('Uriage huile lavnte 500 ml')
        compatible = result['eligible'] + result['unknown']
        self.assertEqual({item['sku'] for item in compatible}, {'0001','0003'})
        self.assertTrue(all(item['review_required'] and item['duplicate'] for item in compatible))
        self.assertIn('0002', {item['sku'] for item in result['contradictory']})
