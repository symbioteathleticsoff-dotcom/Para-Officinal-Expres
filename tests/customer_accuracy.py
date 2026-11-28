"""Evaluate the frozen synthetic customer benchmark without a provider or mutable order."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from catalogue import Search, normalize

FIXTURE = Path(__file__).resolve().parent/'fixtures/customer-orders-v1.jsonl'
OUT = Path('output/accuracy-recovery')
FINGERPRINT = '42d8e5e9317ff062101f41854ed9d3fd7684c187fb3ed6cad8ded0c2e5784639'
IGNORED = {'cancelled','rejected','information','exclusion'}


def active(rows):
    return [row for row in rows if row.get('pending') not in IGNORED]


def alignment(expected, rows):
    normalized = [normalize(line['query']).strip() for line in rows]
    tokens = [set(query.split()) for query in normalized]
    candidates = [{item['sku'] for item in line['items']} for line in rows]
    edges = []
    for i, target in enumerate(expected):
        query = normalize(target['expression']).strip()
        terms = set(query.split())
        for j, words in enumerate(tokens):
            candidate = bool(candidates[j] & set(target['skus']))
            exact = bool(query) and query == normalized[j]
            overlap = len(words & terms)/max(1,len(words | terms))
            if candidate or exact or overlap >= .72:
                edges.append((candidate,exact,overlap,-abs(i-j),i,j))
    mapping, used = {}, set()
    for *_,i,j in sorted(edges,reverse=True):
        if i not in mapping and j not in used:
            mapping[i] = j
            used.add(j)
    return mapping, candidates


def evaluate(case, all_lines):
    rows = active(all_lines)
    expected = case['expected']
    mapping, candidates = alignment(expected, rows)
    hits = Counter(refs=len(expected),cases=1)
    decisions = []
    safe = []
    for i, item in enumerate(expected):
        options = set(item['skus'])
        position = mapping.get(i)
        row = rows[position] if position is not None else None
        pool = candidates[position] if row is not None else set()
        covered = bool(options & pool)
        singleton = bool(row and row['total']==len(pool)==1 and options == pool)
        correct_quantity = bool(row and row['quantity']==item['quantity'])
        hold = bool(row and (not pool or row['pending'] or row.get('review_required') or
                             row['total']!=1 or row['quantity'] is None))
        necessary = item['clarify']
        hits.update({'single_expected':not necessary or len(options)==1,
                     'product_identified':singleton,
                     'quantity_correct':correct_quantity,
                     'product_and_quantity':singleton and correct_quantity,
                     'candidate_recalled':covered,
                     'candidate_missing':not covered,
                     'mention_unaligned':row is None,
                     'clarification_needed':necessary,'clarification_detected':necessary and hold,
                     'clarification_unnecessary':not necessary and hold,
                     'ordinary_clear_refs':not necessary})
        if necessary:
            passed = bool(row and hold and options <= pool and correct_quantity)
        else:
            passed = singleton and correct_quantity and not hold
        safe.append(passed)
        decisions.append({'expected':i,'row':position,'recall':covered,'quantity_correct':correct_quantity,
                          'hold':hold,'strict_line':passed})
    allowed = {item['skus'][0]:item['quantity'] for item in expected if not item['clarify']}
    proposed = Counter()
    for row in rows:
        if (row['total']==1 and len(row['items'])==1 and not row['pending'] and
                not row.get('review_required') and row['quantity'] is not None):
            sku = row['items'][0]['sku']
            proposed[sku] += row['quantity']
            hits['auto_selections'] += 1
            hits['wrong_auto_sku'] += sku not in allowed
            hits['wrong_auto_quantity'] += sku in allowed and row['quantity'] != allowed[sku]
    hits['strict_pass'] = len(rows)==len(expected) and all(safe)
    hits['extra_rows'] = max(0,len(rows)-len(expected))
    hits['wrong_auto_cases'] = bool(hits['wrong_auto_sku'] or hits['wrong_auto_quantity'])
    return dict(hits),decisions


def summarize(observations):
    groups = defaultdict(list)
    for row in observations:
        for group in ('all',f"category:{row['category']}",f"language:{row['customer_language']}",
                      f"difficulty:{row['difficulty']}",f"length:{row['reference_count']}"):
            groups[group].append(row)
    summary = {}
    for group,rows in sorted(groups.items()):
        counts = Counter()
        for row in rows:
            counts.update(row['metrics'])
        times = sorted(row['ms'] for row in rows)
        summary[group] = {**counts,'p50_ms':round(median(times),3),
                          'p95_ms':round(times[ceil(len(times)*.95)-1],3),
                          'employee_verified_cases':0,'final_assisted_accuracy':None}
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label',choices=('v1','v2'),default='v1')
    args = parser.parse_args()
    data = FIXTURE.read_bytes()
    if sha256(data).hexdigest()!=FINGERPRINT:
        raise ValueError('Frozen benchmark fingerprint mismatch')
    cases = [json.loads(line) for line in data.splitlines()]
    groups = Counter(case['category'] for case in cases)
    assert len(cases)==500 and set(groups.values())=={100}
    index = Search.load()
    assert len(index.products)==16159
    observations = []
    with (OUT/f'customer-{args.label}-observations.jsonl').open('x') as output:
        for case in cases:
            assert not case['employee_verified']
            assert all(sku in index.products for item in case['expected'] for sku in item['skus'])
            assert not any(sku in case['input'].split() and len(sku)>3
                           for item in case['expected'] for sku in item['skus'])
            start = perf_counter()
            error = None
            try:
                rows = index.interpret(case['input'])
            except ValueError as exception:
                rows,error = [],str(exception)
            ms = (perf_counter()-start)*1000
            counts,decisions = evaluate(case,rows)
            counts['blocked'] = bool(error)
            row = {key:case[key] for key in ('id','category','customer_language','difficulty','reference_count')}
            row.update(metrics=counts,ms=ms,error=error,alignment=decisions,lines=rows)
            observations.append(row)
            print(json.dumps(row,ensure_ascii=False),file=output)
    (OUT/f'customer-{args.label}-summary.json').write_text(json.dumps(summarize(observations),indent=2)+'\n')


if __name__=='__main__':
    main()
