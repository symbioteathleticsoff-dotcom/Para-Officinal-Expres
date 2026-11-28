"""Reconcile the known V2.5 residuals against the experimental second pass."""
from collections import Counter
import json
from pathlib import Path

from accuracy_resolution import AccuracyInterpreter
from catalogue import Search
from contextual_eval import diagnose
from customer_accuracy import FIXTURE, evaluate

OUT = Path('output/final-accuracy')


def main():
    fixtures = {case['id']:case for case in map(json.loads, FIXTURE.open())}
    engine = AccuracyInterpreter(Search.load())
    totals, long = Counter(), Counter()
    try:
        with (OUT/'candidate-residual-reconciliation.jsonl').open('w') as stream:
            for baseline in map(json.loads,Path('output/engine-v26/v25-residual-audit.jsonl').open()):
                case = fixtures[baseline['id']]
                rows = engine.interpret(case['input'])
                outcome = diagnose(case, rows, engine.resolver)
                outcome['reference_count'] = case['reference_count']
                outcome['previous_failures'] = [ref for ref in baseline['references'] if not ref['strict_line']]
                outcome['changed_policies'] = [row['resolution_evidence'] for row in rows
                    if row.get('resolution_evidence') in ('review_only_fallback',
                        'normalized_unique_catalogue_title','intact_literal_catalogue_title')]
                evidence = Counter(cases=1, recovered=outcome['metrics']['strict_pass'],
                                   candidate_missing=outcome['metrics']['candidate_missing'])
                totals.update(evidence)
                if case['reference_count'] >= 20:
                    long.update(evidence)
                print(json.dumps(outcome,ensure_ascii=False),file=stream)
    finally:
        engine.close()
    print(json.dumps({'all':totals,'long':long},indent=2))


if __name__ == '__main__':
    main()
