"""Measure frozen suites, with per-reference evidence and sequential sealed scoring."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from candidate_retrieval import attributes, catalogue_facts, validate
from catalogue import Search
from contextual_language import ContextInterpreter
from customer_accuracy import FIXTURE, FINGERPRINT, active, evaluate
from dual_language_eval import known_cases
from dual_language_darija import control_cases
from language_qa import score
from product_resolution import ProductResolver
from product_resolution_eval import audit

OUT = Path('output/engine-v23')


def compare_rows(case, projections, customer):
    if customer:
        return {arm: evaluate(case, rows)[0] for arm, rows in projections.items()}
    verdicts = {arm: score(case, {'payload': {'lines': rows}}) for arm, rows in projections.items()}
    return {arm: {'strict_pass': v['grade'] == 'PASS', 'causes': v['causes'],
                  'unexpected_selected': v['unexpected_selected_on_plain_cases'],
                  'no_order_auto_selected': v['no_order_auto_selected']} for arm, v in verdicts.items()}


def diagnose(case, rows, resolver):
    result = audit(case, rows, resolver)
    lines = active(rows)
    for ref in result['references']:
        if ref['row'] is None:
            continue
        row = lines[ref['row']]
        if not ref['strict_line'] and not ref['expected']['clarify'] and ref['hold']:
            ref['flags'].append('unnecessary_clarification')
        if not ref['strict_line'] and not ref['hold'] and ref['recall'] is False:
            ref['flags'].append('incorrect_selection')
        if row.get('operations') and not ref['strict_line']:
            ref['flags'].append('operation_present')
        if any(any(status == 'CONTRADICTION' for _, status in
                   validate(attributes(row['query']), catalogue_facts(item['name'])))
               for item in row['items']):
            ref['flags'].append('contradictory_displayed_variant')
    unaligned = set(range(len(lines))) - {e['row'] for e in result['references']}
    result['unaligned_rows'] = [lines[i] for i in sorted(unaligned)]
    result['input'] = case['input']
    return result


def summarize_metrics(totals, groups, metrics):
    for group in groups:
        for arm, result in metrics.items():
            totals[group, arm]['requests'] += 1
            totals[group, arm].update({key: value for key, value in result.items()
                                       if type(value) in (bool, int)})


def run(sealed=None, expected_digest=None):
    OUT.mkdir(parents=True, exist_ok=True)
    index = Search.load()
    if len(index.products) != 16159 or sha256(FIXTURE.read_bytes()).hexdigest() != FINGERPRINT:
        raise ValueError('Unexpected catalogue or frozen fixture version')
    v22, v23 = ProductResolver(index), ContextInterpreter(index)
    totals, causes, orders, historical = defaultdict(Counter), Counter(), Counter(), Counter()
    recovery = defaultdict(Counter)
    if sealed:
        data = sealed.read_bytes()
        if sha256(data).hexdigest() != expected_digest:
            raise ValueError('Sealed fixture fingerprint mismatch')
        suites = [('sealed', (json.loads(line) for line in data.splitlines()), True)]
    else:
        suites = [(suite, *known_cases(suite)) for suite in ('customer', 'development', 'older', 'transfer')]
        suites.append(('wording', control_cases(), True))
    prefix = 'sealed-' + expected_digest[:12] if sealed else 'comparative'
    with (OUT/f'{prefix}-cases.jsonl').open('w') as detail, \
         (OUT/f'{prefix}-failure-audit.jsonl').open('w') as failures, \
         (OUT/f'{prefix}-historical-gaps.jsonl').open('w') as historical_file:
        for suite, cases, customer in suites:
            for case in cases:
                source = case['input']
                projections = {}
                for name, engine in (('v1', index), ('v22', v22), ('v23', v23)):
                    try:
                        projections[name] = engine.interpret(source)
                    except ValueError as error:
                        if str(error) != 'Experimental input limit exceeded':
                            raise
                        projections[name] = []
                metrics = compare_rows(case, projections, customer)
                groups = [suite]
                if suite == 'customer':
                    groups.append(case['category'])
                    if case['reference_count'] >= 20:
                        groups.append('long')
                    if not metrics['v22']['strict_pass']:
                        result = diagnose(case, projections['v22'], v22)
                        result['v23_strict'] = metrics['v23']['strict_pass']
                        result['reference_count'] = case['reference_count']
                        flags = [flag for ref in result['references'] if not ref['strict_line']
                                 for flag in ref['flags']]
                        causes.update(flags)
                        orders.update(set(flags))
                        recovery['all']['multiple_failing_references'] += sum(
                            not ref['strict_line'] for ref in result['references']) > 1
                        if 'long' in groups:
                            for intervention, effect in result['oracles'].items():
                                recovery[intervention].update(effect)
                        print(json.dumps(result, ensure_ascii=False), file=failures)
                if suite in ('development', 'older') and metrics['v1']['strict_pass']:
                    historical[suite+'_v1_only'] += not metrics['v22']['strict_pass']
                    if not metrics['v22']['strict_pass']:
                        historical[suite+'_recovered'] += metrics['v23']['strict_pass']
                        print(json.dumps({'suite': suite, 'id': case['id'], 'input': source,
                                          'metrics': metrics, 'projections': projections},
                                         ensure_ascii=False), file=historical_file)
                summarize_metrics(totals, groups, metrics)
                print(json.dumps({'suite': suite, 'id': case['id'], 'arms': metrics,
                                  'contextual_operation': any(row.get('contextual_operation')
                                      or row.get('intention_span') for row in projections['v23'])}),
                      file=detail)
    (OUT/f'{prefix}-summary.json').write_text(json.dumps({
        'metrics': {f'{suite}:{arm}': counts for (suite, arm), counts in totals.items()},
        'failed_reference_causes': causes, 'affected_orders': orders,
        'long_order_oracles': recovery, 'historical': historical}, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sealed', type=Path)
    parser.add_argument('--sha256')
    args = parser.parse_args()
    if args.sealed and not args.sha256:
        parser.error('--sealed requires --sha256')
    run(args.sealed, args.sha256)
