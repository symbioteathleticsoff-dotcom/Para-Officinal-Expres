import json
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory

from test_teacher_recovery import t
import teacher_redesign as q


class QuoteTeacherTests(unittest.TestCase):
    def setUp(self):
        self.case = {'id': 'mock', 'request': 'prends deux savons', 'focus_expression': 'deux'}
        self.value = {'quote': 'deux', 'context': '', 'meaning': 'cardinal count',
                      'category': 'count', 'conditions': '', 'alternatives': ''}

    def reply(self, text=None, **overrides):
        return {'status': 'completed',
                'output': [{'type':'message', 'content':[{'type':'output_text',
                            'text': json.dumps(self.value) if text is None else text}]}],
                'usage': {'input_tokens': 100, 'output_tokens': 50,
                          'output_tokens_details': {'reasoning_tokens': 10}}, **overrides}

    def diagnostic(self, reason, **overrides):
        self.value.update(overrides)
        event = q.diagnose(self.case, self.reply(), ('count',))
        self.assertEqual(event['rejection_reason'], reason)

    def test_quantity_is_parsed_locally_and_wrong_claim_is_rejected(self):
        event = q.diagnose(self.case, self.reply(), ('count',), request_id='req-fixture')
        self.assertEqual(event['proposal']['locally_parsed_count_evidence'], 2)
        self.assertEqual(event['proposal']['source_span'], [7, 11])
        self.assertEqual(event['calculated_standard_microusd'], 300)
        self.assertEqual(event['provider_request_id'], 'req-fixture')
        self.diagnostic('teacher_supplied_numeric_claim', meaning='means 8')

    def test_source_and_category_rejections(self):
        self.diagnostic('quote_does_not_match_focus', quote='trois')
        self.diagnostic('incompatible_focus_category', quote='deux', category='replace')
        self.diagnostic('unsupported_category', category='checkout')

    def test_repeated_expression_requires_literal_unique_context(self):
        self.case['request'] = 'deux savons et deux crèmes'
        self.diagnostic('repeated_quote_needs_context')
        self.value['context'] = 'deux crèmes'
        self.assertEqual(q.validate(self.case, self.value, ('count',))['source_span'], [15, 19])

    def test_ambiguous_correction_target_rejected(self):
        self.value['category'] = 'increase'
        event = q.diagnose(self.case, self.reply(), ('increase',), ({'sku':'01'}, {'sku':'02'}))
        self.assertEqual(event['rejection_reason'], 'ambiguous_or_unverified_target')

    def test_truncated_malformed_and_abstaining_responses(self):
        reply = self.reply(status='incomplete', incomplete_details={'reason':'max_output_tokens'})
        event = q.diagnose(self.case, reply, ('count',))
        self.assertEqual(event['rejection_reason'], 'provider_response_incomplete')
        self.assertEqual(event['incomplete_reason'], 'max_output_tokens')
        self.assertEqual(q.diagnose(self.case, self.reply('{'), ('count',))['rejection_reason'], 'malformed_json')
        self.value['category'] = 'abstain'
        self.assertEqual(q.diagnose(self.case, self.reply(), ('count',))['outcome'], 'abstained')

    def test_original_bad_span_associations(self):
        cases = {row['id']: row for row in t.packet()}
        # Fixed regression examples mirror the immutable ledger without requiring
        # that a developer have the paid experiment database locally.
        for identifier, span, count in [('TEACH-02',[0,2],None), ('TEACH-10',[0,13],[0,4])]:
            with self.assertRaisesRegex(q.Rejection, 'legacy_source_does_not_match_focus'):
                q.verify_legacy_association(cases[identifier], {'source_span':span, 'count_span':count})

    def test_replay_redaction_no_overwrite_and_progress(self):
        self.value['meaning'] = 'person@example.com'
        with TemporaryDirectory() as folder:
            path = Path(folder)/'fresh.jsonl'
            messages = []
            fixture = [(self.case, self.reply(), ('count',), (), None)]
            q.replay(fixture, path, messages.append)
            self.assertNotIn('person@example.com', path.read_text())
            self.assertIn('sensitive_response_text', messages[0])
            self.assertIn('Completed 1', messages[-1])
            with self.assertRaises(FileExistsError):
                q.replay(fixture, path)
