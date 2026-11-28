"""Summarize sealed 50-order predictions and assisted scores."""
from collections import Counter
import json
import math
from statistics import median
from pathlib import Path

OUT = Path('output/external-50')
ARMS = ('v1','v25','candidate')


def summarize(cases, arm):
    totals = Counter()
    latency = []
    for case in cases:
        observed = case['arms'][arm]
        for key in ('strict','exact_first_pass_eligible','exact_pairs','selected_expected_skus',
                    'candidate_recalled','necessary_detected','necessary_expected',
                    'unnecessary_clarifications','blocked_correct','assisted_exact'):
            totals[key] += observed[key]
        totals['refs'] += case['refs']
        totals['resolvable_cases'] += bool(observed['target'])
        for key in ('wrong_skus','wrong_quantities','premature_selections','missing_from_candidates',
                    'unresolved_expected_skus','assistance'):
            totals[key] += len(observed[key])
        totals['cases_wrong_auto'] += bool(observed['wrong_skus'] or observed['wrong_quantities']
                                          or observed['premature_selections'])
        totals['correction_checkpoints'] += len(observed['intermediate'])
        totals['correct_checkpoints'] += sum(x['pass'] for x in observed['intermediate'])
        totals['correct_correction_scenarios'] += bool(observed['intermediate'] and
                                                      all(x['pass'] for x in observed['intermediate']))
        totals['wrong_simulated_confirmations'] += (observed['confirmed_cart'] is not None
                                                   and not observed['assisted_exact'])
        latency.append(sum(turn['ms'] for turn in observed['turns']))
    latency.sort()
    return {**totals,'cases':len(cases),'p50_ms':round(median(latency),2),
            'p95_ms':round(latency[math.ceil(len(latency)*.95)-1],2)}


def pretty(values):
    return ', '.join(f'{sku} × {qty}' for sku,qty in values.items()) or '—'


def main():
    cases = list(map(json.loads,(OUT/'case-results.jsonl').open()))
    groups = {'all':cases}
    for key in ('cohort','language'):
        for value in sorted({c[key] for c in cases}):
            groups[key+':'+value] = [r for r in cases if r[key]==value]
    groups['language:darija_combined'] = [r for r in cases if r['language'].startswith('ary-')]
    for n in (20,50,100):
        groups[f'length:{n}'] = [r for r in cases if r['refs']==n and r['cohort']=='long_order']
    summary = {key:{arm:summarize(group,arm) for arm in ARMS}
               for key,group in groups.items() if group}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with (OUT/'case-diagnostics.md').open('w') as f:
        print('# Case-by-case external synthetic diagnostics\n',file=f)
        for case in cases:
            print(f"## {case['id']} · {case['cohort']} · {case['refs']} expected resolved references\n",file=f)
            print(f"Expected final projection {pretty(case['arms']['v1']['target'])}.\n",file=f)
            for arm, outcome in case['arms'].items():
                final = outcome['turns'][-1]
                print(f"- **{arm}** — strict {'pass' if outcome['strict'] else 'fail' if outcome['exact_first_pass_eligible'] else 'not eligible'}, "
                      f"assisted exact {'yes' if outcome['assisted_exact'] else 'no'}, selected {pretty(final['selected'])}. "
                      f"Missing from candidates {', '.join(outcome['missing_from_candidates']) or 'none'}. "
                      f"Wrong SKUs {', '.join(outcome['wrong_skus']) or 'none'}. "
                      f"Wrong quantities {json.dumps(outcome['wrong_quantities'])}. "
                      f"Unselected expected SKUs {', '.join(outcome['unresolved_expected_skus']) or 'none'}. "
                      f"Premature SKUs {', '.join(outcome['premature_selections']) or 'none'}. "
                      f"Necessary clarification {outcome['necessary_detected']}/{outcome['necessary_expected']}. "
                      f"Initial confirmation {'blocked' if final['confirmation_blocked'] else 'eligible'}. "
                      f"Confirmed simulated cart {pretty(outcome['confirmed_cart'] or {})}.",
                      file=f)
                if final['unresolved']:
                    print('  - Unresolved '+ '; '.join(
                        f"{row['query']} (qty {row['quantity']}, candidates {', '.join(row['candidates']) or 'none'}, "
                        f"status {row['reason'] or ('review' if row['review_required'] else 'ambiguous or quantity unresolved')})"
                        for row in final['unresolved'])+'.', file=f)
                if final['engine_reply']:
                    print('  - Final engine reply '+final['engine_reply'],file=f)
                for n,(target,observed) in enumerate(zip(outcome['intermediate'],outcome['turns']),1):
                    print(f"  - Turn {n} {'pass' if target['pass'] else 'fail'}. Expected {pretty(target['expected'])}, "
                          f"observed {pretty(observed['selected'])}. "
                          f"Correction held {observed['held_correction']}. "
                          f"Reply {observed['engine_reply'] or '—'}.",file=f)
                if outcome['assistance']:
                    post = outcome['assistance'][-1]
                    print(f"  - Scripted reply supplied after a relevant clarification. "
                          f"Result {pretty(post['selected'])}, {len(post['unresolved'])} unresolved; "
                          f"reply {post['engine_reply'] or '—'}.",file=f)
            print(file=f)


if __name__ == '__main__':
    main()
