"""Paired frozen replay and reference-level V2.5 failure audit."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from catalogue import Search
from contextual_eval import compare_rows, diagnose, summarize_metrics
from coverage_language import CoverageInterpreter
from accuracy_resolution import AccuracyInterpreter
from time import perf_counter
from customer_accuracy import active
from dual_language import eligible
from customer_accuracy import FIXTURE, FINGERPRINT
from dual_language_eval import known_cases
from dual_language_darija import control_cases

OUT = Path('output/final-accuracy')
HISTORICAL_SIGNALS = {
    'operation_or_scope': r'\b(?:zid\w*|7yed\w*|retire\w*|remplace\w*|beddel|non|finalement|inverse|double|dir)\b',
    'implicit_reference': r'\b(?:mno|même|meme|bh[a7]lha|autres?|zidhom|7yedhom|mno|en)\b',
    'negation': r'\b(?:machi|ماشي|non|pas|sans|bla)\b',
    'scope_or_pack': r'\b(?:chaque|chacune?|pack\w*|bo[iî]tes?|total|flacons?|bidons?)\b',
    'attached_count_or_separator': r'\d(?=[a-zA-Z])|[×/]'
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if sha256(FIXTURE.read_bytes()).hexdigest() != FINGERPRINT:
        raise ValueError('Unexpected benchmark snapshot')
    index = Search.load()
    assert len(index.products) == 16159
    baseline, candidate = CoverageInterpreter(index), AccuracyInterpreter(index)
    observed = {(row['suite'], row['id']): row['arms']['v1'] for row in map(json.loads,
                Path('output/engine-v26/comparative-cases.jsonl').open())}
    totals, causes, orders, historical = defaultdict(Counter), Counter(), Counter(), defaultdict(Counter)
    oracle = defaultdict(Counter)
    with (OUT/'comparative-cases.jsonl').open('w') as cases_out, \
         (OUT/'remaining-failures.jsonl').open('w') as failures, \
         (OUT/'historical-gaps.jsonl').open('w') as gaps:
        for suite in ('customer', 'development', 'older', 'transfer', 'wording'):
            cases, customer = (control_cases(), True) if suite == 'wording' else known_cases(suite)
            for case in cases:
                source = case['input']
                results, times = {}, {}
                for name, interpreter in (('v25', baseline), ('candidate', candidate)):
                    started = perf_counter()
                    results[name] = interpreter.interpret(source)
                    times[name] = round((perf_counter()-started)*1000, 3)
                metrics = compare_rows(case, results, customer)
                for name, rows in results.items():
                    metrics[name]['unresolved_rows'] = sum(not eligible(row) for row in active(rows))
                metrics['v1'] = observed[suite, case['id']]
                groups = [suite]
                if suite == 'customer':
                    groups.append(case['category'])
                    if case['reference_count'] >= 20:
                        groups.append('long')
                    if not metrics['v25']['strict_pass']:
                        audit = diagnose(case, results['v25'], baseline.resolver)
                        audit.update(reference_count=case['reference_count'],
                                     candidate_strict=metrics['candidate']['strict_pass'])
                        flags = []
                        for ref in audit['references']:
                            if ref['expected']['clarify'] and not ref['hold']:
                                ref['flags'].append('necessary_clarification_missed')
                            if not ref['strict_line']:
                                flags.extend(ref['flags'])
                        causes.update(flags)
                        orders.update(set(flags))
                        for group in ('all', *(['long'] if 'long' in groups else [])):
                            oracle[group]['failed_orders'] += 1
                            oracle[group]['potential_aligned_oracle'] += audit['oracles']['combined']['strict']
                            for arm, outcome in audit['oracles'].items():
                                oracle[group][arm] += outcome['strict']
                        print(json.dumps(audit, ensure_ascii=False), file=failures)
                if suite in ('development', 'older') and metrics['v1']['strict_pass'] and not metrics['v25']['strict_pass']:
                    tags = [key for key, pattern in HISTORICAL_SIGNALS.items()
                            if re.search(pattern, source, re.I)]
                    history = historical[suite]
                    history.update(tags)
                    history.update(metrics['v25']['causes'])
                    history['v1_only'] += 1
                    history['recovered'] += metrics['candidate']['strict_pass']
                    print(json.dumps({'id': case['id'], 'suite': suite, 'input': source,
                                      'tags': tags, 'arms': metrics, 'projections': results}, ensure_ascii=False),
                          file=gaps)
                summarize_metrics(totals, groups, metrics)
                print(json.dumps({'id': case['id'], 'suite': suite, 'arms': metrics, 'ms':times, 'length':case.get('reference_count')}), file=cases_out)
    (OUT/'summary.json').write_text(json.dumps({
        'metrics': {f'{suite}:{arm}': v for (suite, arm), v in totals.items()},
        'failure_causes': causes, 'affected_orders': orders, 'oracles': oracle,
        'historical': historical}, indent=2)+'\n')


if __name__ == '__main__':
    main()
