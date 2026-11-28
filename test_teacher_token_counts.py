import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_teacher_recovery import t
import teacher_token_counts as counts


class TeacherTokenCountsTests(unittest.TestCase):
    def test_all_frozen_inputs_and_runner_evidence(self):
        rows = t.packet()
        sent = []

        def count(payload):
            sent.append(json.loads(payload))
            return {'object': 'response.input_tokens', 'input_tokens': 1000}, 'req-synthetic'

        evidence = counts.collect(rows, count)
        self.assertEqual(len(sent), 20)
        for row, actual in zip(rows, sent):
            original = json.loads(t.body(row))
            self.assertEqual(actual, {k: v for k, v in original.items()
                                      if k not in ('store', 'max_output_tokens', 'service_tier')})
        self.assertEqual(t.verify_counts(rows, evidence), evidence['cases'])
        self.assertEqual([str(x) for x in counts.expenditure(evidence)], ['0.069', '0.07590', '0.0924'])
        with TemporaryDirectory() as directory:
            target = Path(directory)/'counts.json'
            counts.save(target, evidence)
            self.assertEqual(json.loads(target.read_text()), evidence)
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_unknown_field_fails_closed(self):
        source = json.loads(t.body(t.packet()[0]))
        source['previous_response_id'] = 'unexpected'
        with self.assertRaisesRegex(ValueError, 'cannot be mapped'):
            counts.count_body(json.dumps(source))

    def test_invalid_or_unbounded_response_stops_immediately(self):
        for reply in (
            {'object': 'response.input_tokens', 'input_tokens': 2001},
            {'object': 'response.input_tokens', 'input_tokens': 300, 'model': 'unexpected'},
            {'object': 'unexpected', 'input_tokens': 300},
        ):
            called = []
            with self.assertRaisesRegex(ValueError, 'TEACH-01'):
                counts.collect(t.packet(), lambda data: (called.append(data) or reply, None))
            self.assertEqual(len(called), 1)
