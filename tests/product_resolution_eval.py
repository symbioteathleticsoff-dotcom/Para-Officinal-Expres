"""Replay V2.2 policies and audit each long-order reference offline."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from candidate_retrieval import attributes, catalogue_facts, validate
from catalogue import Search, normalize
from customer_accuracy import active, evaluate
from dual_language import darija_interpret
from dual_language_eval import known_cases
from language_qa import score
from dual_language_darija import control_cases
from product_resolution import ProductResolver

OUT = Path('output/engine-v22')
POLICIES = ('literal', 'normalized', 'discriminated')
ORACLES = ('eligibility', 'ranking', 'review_hold', 'exact_title', 'variant', 'correction')


def audit(case, rows, resolver):
    metrics, aligned = evaluate(case, rows)
    lines = active(rows)
    references = []
    for entry in aligned:
        expected = case['expected'][entry['expected']]
        pool = set(expected['skus'])
        row = lines[entry['row']] if entry['row'] is not None else None
        flags, remedies, quantity_remedies = [], [], []
        displayed, rank, exact = [], None, []
        evidence = None
        if row:
            displayed = [item['sku'] for item in row['items']]
            title = normalize(row['query'])
            exact = resolver.titles.get(title, [])
            _, evidence = resolver.evidence(row)
        if expected['clarify']:
            flags.append('genuine_ambiguity')
        if not row:
            flags.append('missing_intention')
        elif not entry['strict_line']:
            if not entry['quantity_correct']:
                flags.append('correction_scope' if row.get('operations') else 'quantity_binding')
                if row.get('operations'):
                    quantity_remedies.append('correction')
            if not entry['recall']:
                deeper = resolver.index.find(row['query'], limit=max(8, row['total']), allow_sku=False)
                rank = next((n for n, item in enumerate(deeper['items'], 1) if item['sku'] in pool), None)
                flags.append('below_shortlist' if rank else 'candidate_absent')
                if rank and not expected['clarify']:
                    remedies.append('ranking')
            elif not expected['clarify'] and entry['hold']:
                flags.append('candidate_present_ineligible')
                if displayed[0] not in pool:
                    flags.append('candidate_ranked_lower')
                    remedies.append('ranking')
                if row['total'] == 1:
                    flags.append('singleton_review_hold')
                    remedies.append('review_hold')
                if len(exact) > 1 or evidence == 'equivalent_title':
                    flags.append('duplicate_or_equivalent_title')
                elif len(exact) == 1 and exact[0] in pool:
                    flags.append('exact_title_held')
                    if evidence in ('literal', 'normalized'):
                        remedies.append('exact_title')
                if row['total'] > 1 and row['total'] == len(displayed):
                    rivals = [sku for sku in displayed if sku not in pool]
                    if rivals and all(any(status == 'CONTRADICTION' for _, status in
                                    validate(attributes(row['query']),
                                             catalogue_facts(resolver.index.products[sku]['name'])))
                                      for sku in rivals):
                        flags.append('variant_conflict_discriminates')
                        remedies.append('variant')
                if evidence not in ('duplicate_title', 'equivalent_title') and not row.get('pending'):
                    remedies.append('eligibility')
                if row.get('review_required'):
                    flags.append('explicit_review_guard')
            if pool and all(any(status == 'CONTRADICTION' for _, status in
                                validate(attributes(row['query']),
                                         catalogue_facts(resolver.index.products[sku]['name'])))
                            for sku in pool):
                flags.append('expected_constraint_conflict')
            if not flags:
                flags.append('other_validation')
        references.append({**entry, 'expected': expected, 'query': row['query'] if row else None,
                           'source_span': row.get('source_span') if row else None,
                           'quantity_span': row.get('quantity_span') if row else None,
                           'quantity': row['quantity'] if row else None, 'displayed': displayed,
                           'rank_below_shortlist': rank, 'exact_title_skus': exact, 'evidence': evidence,
                           'flags': flags, 'product_oracles': remedies, 'quantity_oracles': quantity_remedies})
    effects = {}
    for name in (*ORACLES, 'combined'):
        enabled = set(ORACLES if name == 'combined' else [name])
        fixed = [entry['strict_line'] or (entry['row'] is not None and not entry['expected']['clarify']
                 and (entry['quantity_correct'] or bool(enabled.intersection(entry['quantity_oracles'])))
                 and (bool(enabled.intersection(entry['product_oracles'])) or
                      (entry['recall'] and not entry['hold']))) for entry in references]
        effects[name] = {'strict': len(lines) == len(references) and all(fixed),
                         'recovered_refs': sum(passed and not ref['strict_line']
                                               for passed, ref in zip(fixed, references))}
    return {'id': case['id'], 'metrics': metrics, 'references': references, 'oracles': effects}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    resolver = ProductResolver(Search.load())
    if len(resolver.index.products) != 16159:
        raise ValueError('Unexpected catalogue size')
    summary, causes, affected, oracle = defaultdict(Counter), Counter(), Counter(), defaultdict(Counter)
    with (OUT/'long-reference-audit.jsonl').open('w') as audit_file, (OUT/'cases.jsonl').open('w') as case_file:
        for suite in ('customer', 'development', 'older', 'transfer', 'wording_controls'):
            cases, customer = (control_cases(), True) if suite == 'wording_controls' else known_cases(suite)
            for case in cases:
                try:
                    rows = darija_interpret(resolver.decoder, case['input'])
                except ValueError as error:
                    if str(error) != 'Experimental input limit exceeded':
                        raise
                    rows = []
                groups = [suite]
                if suite == 'customer':
                    groups.append(case['category'])
                    if case['reference_count'] >= 20:
                        groups.append('long')
                        result = audit(case, rows, resolver)
                        if not result['metrics']['strict_pass']:
                            print(json.dumps(result, ensure_ascii=False), file=audit_file)
                            flags = [flag for ref in result['references'] if not ref['strict_line']
                                     for flag in ref['flags']]
                            causes.update(flags)
                            affected.update(set(flags))
                            for name, verdict in result['oracles'].items():
                                oracle[name].update(verdict)
                case_metrics = {}
                historical_causes = []
                for arm in ('v21', *POLICIES):
                    projected = rows if arm == 'v21' else resolver.resolve(rows, arm)
                    if customer:
                        metrics = evaluate(case, projected)[0]
                    else:
                        verdict = score(case, {'payload': {'lines': projected}})
                        metrics = {'strict_pass': verdict['grade'] == 'PASS',
                                   'candidate_recalled': verdict['identified_skus'],
                                   'quantity_correct': verdict['correct_quantities'],
                                   'unexpected_selected_on_plain_cases': verdict['unexpected_selected_on_plain_cases'],
                                   'no_order_auto_selected': verdict['no_order_auto_selected']}
                        if arm == 'v21':
                            historical_causes = verdict['causes']
                    metrics['requests'] = 1
                    metrics['pending_refs'] = len([row for row in active(projected) if
                        row['total'] != 1 or row.get('pending') or row.get('review_required') or row['quantity'] is None])
                    for group in groups:
                        summary[group, arm].update({key: value for key, value in metrics.items()
                                                   if value is not None})
                    case_metrics[arm] = metrics
                print(json.dumps({'suite': suite, 'id': case['id'], 'groups': groups,
                                  'historical_causes': historical_causes,
                                  'arms': case_metrics}), file=case_file)
    (OUT/'summary.json').write_text(json.dumps({
        'metrics': {f'{suite}:{arm}': counts for (suite, arm), counts in summary.items()},
        'failed_long_reference_causes': causes, 'failed_long_orders_affected': affected,
        'oracle_on_failed_long_orders': oracle}, indent=2)+'\n')


if __name__ == '__main__':
    main()
