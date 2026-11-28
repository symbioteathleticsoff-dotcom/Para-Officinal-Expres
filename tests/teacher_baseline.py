"""Freeze local evidence for the twenty authorized teacher requests."""
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path

from ai_usage import PRICES
from catalogue import Search
from coverage_language import CoverageInterpreter
from contextual_eval import diagnose
from customer_accuracy import FIXTURE, evaluate
from language_qa import score

OUT = Path('output/engine-v26')
PACKET = Path('output/engine-v25')
MODEL = 'gpt-5.4-mini-2026-03-17'


def records(path):
    return list(map(json.loads, path.read_text().splitlines()))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    requests = records(PACKET/'teacher-requests.jsonl')
    review = records(PACKET/'teacher-private-review.jsonl')
    cases = {row['id']: row for row in records(Path('output/accuracy-recovery/development-v2.jsonl'))}
    assert len(requests) == len(review) == len({row['id'] for row in requests}) == 20
    assert [row['id'] for row in requests] == [row['id'] for row in review]
    engine = CoverageInterpreter(Search.load())
    with (OUT/'teacher-baseline.jsonl').open('w') as f:
        for request, evidence in zip(requests, review):
            case = cases[evidence['fixture_id']]
            assert request['request'] == case['input']
            rows = engine.interpret(case['input'])
            verdict = score(case, {'payload': {'lines': rows}})
            assert verdict['grade'] != 'PASS'
            print(json.dumps({'id': request['id'], 'fixture_id': case['id'],
                              'input': case['input'], 'expression': request['focus_expression'],
                              'local_projection': rows, 'local_grade': verdict['grade'],
                              'failure_reasons': verdict['causes'],
                              'linguistic_gap_hypothesis': evidence['verification_evidence']['diagnosis'],
                              'fixture_expected': evidence['verification_evidence']['expected'],
                              'independent_employee_verification': None},
                             ensure_ascii=False), file=f)
    max_cost = (Decimal('0.75') * 2000 + Decimal('4.50') * 600) * 20 / 1000000
    (OUT/'teacher-preflight.json').write_text(json.dumps({
        'model': MODEL, 'request_count_cap': 20, 'input_token_cap': 2000,
        'output_token_cap': 600, 'retries': 0, 'estimated_usd': '0.0495',
        'standard_reserved_total_usd': str(max_cost),
        'regional_reserved_total_usd': str(max_cost * Decimal('1.10')),
        'hard_cap_usd': '0.10', 'attempted': 0, 'actual_spend_usd': '0.00',
        'status': 'no_dispatch',
        'api_credential_available': bool(os.getenv('OPENAI_API_KEY')),
        'model_supported_by_existing_ledger': MODEL in PRICES,
        'teacher_runner_enforced_cap_verified': False,
        'request_packet_sha256': sha256((PACKET/'teacher-requests.jsonl').read_bytes()).hexdigest(),
        'review_packet_sha256': sha256((PACKET/'teacher-private-review.jsonl').read_bytes()).hexdigest(),
    }, indent=2)+'\n')
    prior = {r['id']: r['arms']['v25']['strict_pass'] for r in records(PACKET/'comparative-cases.jsonl')
             if r['suite'] == 'customer'}
    with (OUT/'v25-residual-audit.jsonl').open('w') as f:
        for case in records(FIXTURE):
            if prior[case['id']]:
                continue
            rows = engine.interpret(case['input'])
            assert not evaluate(case, rows)[0]['strict_pass']
            result = diagnose(case, rows, engine.resolver)
            result['reference_count'] = case['reference_count']
            print(json.dumps(result, ensure_ascii=False), file=f)


if __name__ == '__main__':
    main()
