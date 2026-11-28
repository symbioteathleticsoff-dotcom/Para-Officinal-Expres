"""Score the sealed internal release evaluation without a provider or order writes."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from catalogue import Search
from coverage_language import CoverageInterpreter
from dual_language import eligible
from independent_review import evaluate_case


def read_sealed(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Sealed file digest mismatch')
    rows = list(map(json.loads, raw.splitlines()))
    if len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Repeated case ID')
    return rows


def first_pass(case, engine):
    start = perf_counter()
    lines = engine.interpret(case['input'])
    elapsed = (perf_counter() - start) * 1000

    class Projection:
        def interpret(self, _):
            return lines

    result = evaluate_case(case, Projection())
    target = {row['sku']: row['quantity'] for row in case['items']}
    selected = Counter()
    for row in lines:
        if eligible(row):
            selected[row['items'][0]['sku']] += row['quantity']
    result.update(
        wrong_products=len(selected.keys()-target.keys()),
        wrong_quantities=sum(selected[sku] != target[sku] for sku in selected.keys() & target.keys()),
        unresolved_expected=len(target.keys()-selected.keys()),
        missing_from_candidates=result['expected_candidates']-result['retrieved_expected_candidates'],
        necessary_clarifications=int(result['clarification_expected'] and result['clarification_observed']),
        unnecessary_clarifications=int(not result['clarification_expected'] and result['clarification_observed']),
        interpretation_ms=round(elapsed, 3),
    )
    return result


def assisted(case, observed, products):
    cart = observed['cart']
    elapsed = observed['preparation_seconds']
    decisions = [observed['necessary_clarifications'], observed['unnecessary_clarifications']]
    if (not isinstance(cart, dict) or any(sku not in products or type(n) is not int or not 1 <= n <= 9999
                                         for sku,n in cart.items())
            or type(elapsed) not in (float,int) or not 0 < elapsed <= 14400
            or any(type(n) is not int or n < 0 for n in decisions)
            or type(observed['simulated_confirmed']) is not bool):
        raise ValueError('Invalid assisted observation or timing')
    target = {row['sku']: row['quantity'] for row in case['items']}
    if case['outcome'] == 'order':
        strict = observed['simulated_confirmed'] and cart == target
    else:
        strict = not observed['simulated_confirmed'] and not cart
    return {'strict':strict, 'preparation_seconds':elapsed,
            'wrong_products':len(cart.keys()-target.keys()),
            'wrong_quantities':sum(cart[sku] != target[sku] for sku in cart.keys() & target.keys()),
            'missing_references':len(target.keys()-cart.keys()),
            'necessary_clarifications':decisions[0], 'unnecessary_clarifications':decisions[1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sealed_cases', type=Path)
    parser.add_argument('case_sha256')
    parser.add_argument('destination', type=Path)
    parser.add_argument('--assisted', type=Path)
    parser.add_argument('--assisted-sha256')
    parser.add_argument('--accuracy-candidate', action='store_true')
    args = parser.parse_args()
    cases = read_sealed(args.sealed_cases, args.case_sha256)
    if len(cases) < 50 or any(not case.get('reviewer') or not case.get('evidence') for case in cases):
        parser.error('Collect at least 50 independently reviewed authentic orders')
    observations = {}
    if args.assisted:
        observations = {row['id']:row for row in read_sealed(args.assisted, args.assisted_sha256)}
        if set(observations) != {case['id'] for case in cases}:
            parser.error('Assisted observations must cover the same sealed cases')
    index = Search.load()
    engines = {'v1':index,'v25':CoverageInterpreter(index)}
    if args.accuracy_candidate:
        from accuracy_resolution import AccuracyInterpreter
        engines['candidate'] = AccuracyInterpreter(index)
    totals = {arm:Counter() for arm in engines}
    assisted_totals = {arm:Counter() for arm in engines}
    times = {arm:[] for arm in engines}
    with args.destination.open('x') as stream:
        for case in cases:
            outcomes = {}
            for arm, engine in engines.items():
                first = first_pass(case, engine)
                totals[arm].update({k:v for k,v in first.items() if type(v) in (int,bool)})
                final = assisted(case, observations[case['id']][arm], index.products) if observations else None
                if final:
                    times[arm].append(final['preparation_seconds'])
                    assisted_totals[arm].update({k:v for k,v in final.items() if type(v) in (int,bool)})
                outcomes[arm] = {'first_pass':first, 'assisted':final}
            print(json.dumps({'id':case['id'],'outcomes':outcomes}), file=stream)
    print(json.dumps({'cases':len(cases), 'first_pass':totals,
                      'assisted':assisted_totals if observations else None,
                      'median_preparation_seconds':{a:median(t) for a,t in times.items()} if observations else None},
                     indent=2))


if __name__ == '__main__':
    main()
