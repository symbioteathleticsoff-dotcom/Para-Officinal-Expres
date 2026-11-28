"""Offline scorer for recorded Commande par liste observations."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

FIXTURES = Path(__file__).with_name('fixtures') / 'natural-language.jsonl'
SKU = re.compile(r'\s*SKU (\d+)=(\d+|\?)\s*')

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def split_oracle(value):
    depth, start = 0, 0
    for index, char in enumerate(value):
        depth += (char == '(') - (char == ')')
        if depth == 0 and char in ',;':
            yield value[start:index].strip()
            start = index + 1
    yield value[start:].strip()

def score(case, observation):
    expected = {}
    directives = []
    for part in split_oracle(case['expected']):
        match = SKU.fullmatch(part)
        if match:
            expected[match[1]] = None if match[2] == '?' else int(match[2])
        elif part:
            directives.append(part)
    payload = observation.get('payload', {})
    lines = payload.get('lines', [])
    ui = observation.get('ui')
    auto = Counter()
    for index, line in enumerate(lines):
        selected = (ui[index]['selected'] if ui is not None and index < len(ui)
                    else line['items'][0]['sku'] if ui is None and line['total'] == 1
                    and len(line['items']) == 1 and not line.get('pending') and not line.get('review_required') else '')
        if selected and line['quantity'] is not None and 1 <= line['quantity'] <= 9999:
            auto[selected] += line['quantity']
    identified, quantities = 0, 0
    missing = []
    for sku, quantity in expected.items():
        if quantity == 0:
            continue
        candidates = [line for line in lines if any(item['sku'] == sku for item in line['items'])]
        identified += bool(candidates)
        if not candidates:
            missing.append(sku)
        if quantity is None:
            quantities += any(line['quantity'] is None for line in candidates)
        else:
            quantities += bool(candidates) and sum(line['quantity'] or 0 for line in candidates) == quantity
    positive = Counter({sku:qty for sku,qty in expected.items() if qty})
    active = [line for line in lines if line.get('pending') != 'cancelled']
    exact_draft = (auto == positive and (bool(lines) or bool(expected)) and all(
        line['items'] and line['total'] == 1 and line['items'][0]['sku'] in expected
        and (line['quantity'] == expected[line['items'][0]['sku']] or
             expected[line['items'][0]['sku']] is not None and bool(line['quantity']))
        and not line.get('pending') for line in active
    ) and all(any(line['quantity'] is None and line['total'] == 1 and line['items'][0]['sku'] == sku
                  for line in lines) for sku, qty in expected.items() if qty is None))
    ambiguity_directive = re.compile(r'AMB\(.+\)=(\?|\d+)$')
    ambiguity_cases = [part for part in directives if ambiguity_directive.fullmatch(part)]
    ambiguity_lines = [line for line in lines if line['status'] == 'ambiguous'
                       and line['total'] > 1 and not line.get('pending')]
    # Natural-language descriptions cannot be compared mechanically with catalogue constraints.
    # A complete exact-SKU oracle or an explicit duplicated-SKU ambiguity is machine-gradable.
    duplicate_match = False
    if len(directives) == len(ambiguity_cases) == len(ambiguity_lines) == 1 and not expected:
        part = ambiguity_cases[0]
        skus = set(re.findall(r'SKU (\d+)',part))
        quantity = ambiguity_directive.fullmatch(part)[1]
        target_quantity = None if quantity == '?' else int(quantity)
        duplicate_match = (len(skus) > 1 and len(lines) == 1 and not auto and
                           skus == {item['sku'] for item in lines[0]['items']} and
                           lines[0]['quantity'] == target_quantity)
    informational = not expected and all(
        part == 'NO_ORDER' or part.startswith(('ASK(', 'SEARCH(')) for part in directives
    ) and bool(directives) and bool(lines) and all(line.get('pending') == 'information' for line in lines)
    status = 'FAIL'
    if observation.get('error') or observation.get('status', 200) != 200:
        status = 'BLOCKED'
    elif (exact_draft and not directives) or duplicate_match or informational:
        status = 'PASS'
    elif identified or (directives and lines):
        status = 'PARTIAL'
    causes = []
    if missing:
        causes.append('expected SKU absent from candidates')
    if quantities < identified:
        causes.append('quantity missing or incorrect for a retrieved SKU')
    if len(lines) < sum(qty != 0 for qty in expected.values()):
        causes.append('fewer parsed rows than expected SKU lines')
    if directives:
        causes.append('compound intent or constraint requires review')
    if status == 'BLOCKED':
        causes.append('browser/server observation failed')
    return {**case, 'observation':observation, 'grade':status, 'causes':causes,
            'expected_skus':sum(qty != 0 for qty in expected.values()), 'identified_skus':identified,
            'correct_quantities':quantities, 'missing_skus':missing, 'selected':dict(auto),
            'unexpected_selected_on_plain_cases':sum(sku not in positive for sku in auto) if not directives else None,
            'no_order_auto_selected':bool(auto or (ui and any(row['selected'] for row in ui))) if 'NO_ORDER' in directives and not positive else None,
            'ambiguous_observed': any(line['status'] == 'ambiguous' for line in lines),
            'ambiguity_expected': any(part.startswith('AMB(') for part in directives),
            'directives':directives}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('split', choices=('development','held_out'))
    parser.add_argument('output', type=Path)
    parser.add_argument('--observations', type=Path)
    parser.add_argument('--minimum-pass', type=int)
    parser.add_argument('--oracle', type=Path)
    parser.add_argument('--configured-provider', action='store_true')
    parser.add_argument('--disable-recovery', action='store_true')
    args = parser.parse_args()
    cases = [row for row in read(FIXTURES) if row['split'] == args.split]
    if args.oracle:
        oracle = {row['id']:row for row in read(args.oracle)}
        for case in cases:
            row = oracle[case['id']]
            if row['input'] != case['input'] or row['split'] != case['split']:
                raise ValueError('Oracle input or split does not match the original fixture')
            items = [f"SKU {item['sku']}={item['quantity'] if item['quantity'] is not None else '?'}"
                     for item in row['items']]
            case['expected'] = ';'.join(items + [directive['source'] for directive in row['directives']])
    if args.observations:
        observations = {row['id']:row for row in read(args.observations)}
    else:
        from catalogue import Search
        search = Search.load(recovery=not args.disable_recovery)
        if args.configured_provider:
            from interpretation_provider import ProviderConfig, route_interpretation
            provider_config = ProviderConfig.from_environment()
        observations = {}
        for case in cases:
            start = perf_counter()
            try:
                payload = (route_interpretation(search,case['input'],provider_config)
                           if args.configured_provider else {'lines':search.interpret(case['input'])})
                result = {'payload':payload}
            except ValueError as error:
                result = {'error':str(error)}
            observations[case['id']] = {**result,'ms':(perf_counter()-start)*1000}
    rows = [score(case, observations.get(case['id'], {'error':'Missing observation'})) for case in cases]
    args.output.write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows))
    groups = defaultdict(list)
    for row in rows:
        groups[row['group']].append(row)
    for group, items in [*groups.items(), ('ALL', rows)]:
        timings = sorted(row['observation']['ms'] for row in items if 'ms' in row['observation'])
        print(group, dict(Counter(row['grade'] for row in items)),
              {key:sum(row[key] or 0 for row in items) for key in
               ('expected_skus','identified_skus','correct_quantities','unexpected_selected_on_plain_cases','no_order_auto_selected','ambiguity_expected')},
              'ambiguity_detected', sum(row['ambiguity_expected'] and row['ambiguous_observed'] for row in items),
              'p50/p95 ms', (round(median(timings),2), round(timings[(95*len(timings)+99)//100-1],2)) if timings else None)
    if args.minimum_pass is not None and sum(row['grade'] == 'PASS' for row in rows) < args.minimum_pass:
        raise SystemExit('Regression pass count below requested threshold')

if __name__ == '__main__':
    main()
