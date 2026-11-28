import json
import sqlite3
import unittest

from test_teacher_recovery import t
import teacher_quote_pilot as pilot


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.batch = pilot.frozen()
        self.evidence = pilot.count_batch(self.batch, lambda _: (
            {'object':'response.input_tokens','input_tokens':2000}, 'fixture-count'))
        self.counts = self.evidence['cases']
        self.targets = {case['id']: () for case, _, _ in self.batch}
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    def reply(self, payload, tokens=700):
        request = json.loads(json.loads(payload)['input'])
        value = {'quote':request['focus_expression'],'context':'','meaning':'uncertain',
                 'category':'abstain','conditions':'','alternatives':''}
        return {'model':t.MODEL,'service_tier':'default','status':'completed',
                'usage':{'input_tokens':2000,'output_tokens':tokens,
                         'output_tokens_details':{'reasoning_tokens':0}},
                'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}]}, 'fixture'

    def test_frozen_counts_and_cap(self):
        _, standard, margin = pilot.verify(self.batch, self.evidence)
        self.assertEqual((str(standard), str(margin)), ('0.02325', '0.0255750'))
        self.evidence['cases'][self.batch[0][0]['id']]['body_sha256'] = 'wrong'
        with self.assertRaises(ValueError):
            pilot.verify(self.batch, self.evidence)

    def test_five_attempts_no_repeat_and_summary(self):
        messages = []
        pilot.run(self.db,self.batch,self.counts,self.targets,self.reply,messages.append)
        result = pilot.summary(self.db)
        self.assertEqual((result['attempts'], result['abstained'], result['reserved_microusd']),
                         (5, 5, 25575))
        self.assertEqual(result['standard_usage_microusd'], 23250)
        self.assertIn('"attempts": 5', messages[-1])
        pilot.run(self.db,self.batch,self.counts,self.targets,lambda _:self.fail('retry'),messages.append)

    def test_unexpected_usage_stops(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected provider'):
            pilot.run(self.db,self.batch,self.counts,self.targets,
                      lambda payload:self.reply(payload,701),lambda _:None)
        self.assertEqual(pilot.summary(self.db)['unreconciled'],1)
        with self.assertRaisesRegex(ValueError, 'Unreconciled'):
            pilot.run(self.db,self.batch,self.counts,self.targets,lambda _:self.fail('retry'),lambda _:None)

    def test_interrupt_leaves_reservation(self):
        def fail(_):
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            pilot.run(self.db,self.batch,self.counts,self.targets,fail,lambda _:None)
        self.assertEqual(pilot.summary(self.db)['reserved_microusd'],5115)
