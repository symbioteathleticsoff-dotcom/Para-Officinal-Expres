"""Evaluator-only reconciliation of the 49 baseline pair misses and correction checkpoints."""
from collections import Counter
import json
from pathlib import Path

from catalogue import normalize

OUT = Path('output/conversation-recovery')


def read(path):
    return {r['id']:r for r in map(json.loads, path.open())}


def classify(sku, count, title, state):
    if sku in state['selected']:
        return 'count_binding', None
    matched = [row for row in state['unresolved'] if sku in row['candidates']]
    if matched:
        row = matched[0]
        if state['held_correction']:
            return 'pending_operation_scope', row
        if row['quantity'] != count:
            return 'count_binding', row
        if len(row['candidates']) > 1:
            return 'variant_or_eligibility_review', row
        return 'single_candidate_protected_hold', row
    terms = set(normalize(title).split())
    ranked = []
    for row in state['unresolved']:
        words = set(normalize(row['query']).split())
        ranked.append((len(words & terms)/max(1,len(terms | words)),row))
    overlap, row = max(ranked,key=lambda x:x[0],default=(0,None))
    if row is not None and overlap >= .55:
        return ('unbound_count_or_contaminated_span' if row['quantity'] is None
                else 'extracted_query_missing_candidate'), row
    return 'no_reliably_aligned_product_span', row


def main():
    old = read(Path('output/generalization-recovery/verified/cases.jsonl'))
    new = read(OUT/'sealed/cases.jsonl')
    keys = read(Path.home()/'Downloads/paraofficinal_50_answer_key.jsonl')
    categories = Counter()
    with (OUT/'pair-and-correction-audit.jsonl').open('w') as f:
        for identifier, case in old.items():
            a = case['arms']['combined_context']
            b = new[identifier]['arms']['conversational']
            initial, latest = a['turns'][-1], b['turns'][-1]
            key = keys[identifier]
            for item in key['final_expected_items']:
                sku,expected = item['sku'],item['quantity']
                if initial['selected'].get(sku)==expected:
                    continue
                if key['expected_review']:
                    reason, matched = 'requires_later_customer_clarification', None
                else:
                    reason, matched = classify(sku, expected, item['catalogue_name'],initial)
                categories[reason] += 1
                print(json.dumps({'case':identifier,'kind':'pair','sku':sku,
                    'quantity':expected,'cause':reason,'baseline_row':matched,
                    'baseline_quantity':initial['selected'].get(sku),
                    'recovered':latest['selected'].get(sku)==expected,
                    'current_projection':latest['selected'].get(sku),
                    'current_candidates':[row for row in latest['unresolved'] if sku in row['candidates']]},
                    ensure_ascii=False),file=f)
            for i,(before,after) in enumerate(zip(a['intermediate'],b['intermediate'])):
                if before['pass']:
                    continue
                previous = a['turns'][i]
                category = ('initial_product_or_count_projection' if i==0 else
                            'unresolved_operation_or_recovery' if previous['held_correction']
                            else 'incorrect_operation_or_projection')
                print(json.dumps({'case':identifier,'kind':'correction_checkpoint','turn':i+1,
                                  'cause':category,'expected':before['expected'],
                                  'baseline':previous,'candidate':b['turns'][i],
                                  'recovered':after['pass']},ensure_ascii=False),file=f)
    (OUT/'audit-summary.json').write_text(json.dumps(categories,indent=2)+'\n')


if __name__ == '__main__':
    main()
