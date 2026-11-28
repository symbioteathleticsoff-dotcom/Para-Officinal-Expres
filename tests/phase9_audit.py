"""Compare raw and segmented catalogue discovery using immutable Phase 8 scores."""
from collections import Counter
from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from candidate_retrieval import Retrieval
from catalogue import Search
from language_qa import SKU, split_oracle

OUT = Path('output/phase9')
DEPTHS = (1,3,5,10,20)


def summarize(ranks):
    return {f'@{k}':sum(rank is not None and rank <= k for rank in ranks) for k in DEPTHS}


def rank(values, sku):
    return values.index(sku) + 1 if sku in values else None


def best(values):
    return min((value for value in values if value is not None), default=None)


def serialize(groups, sku):
    for group in ('eligible', 'unknown', 'contradictory'):
        for candidate in groups[group]:
            if candidate['sku'] == sku:
                return group, [(asdict(c), result) for c, result in candidate['assessment']]
    return 'not_retrieved', []


def main(index, search):
    rows = [json.loads(line) for line in (OUT/'before.jsonl').read_text().splitlines()]
    ranks = {channel: [] for channel in ('raw','parsed','lexical','eligible')}
    failures = Counter()
    optimistic = 0
    latency = []
    with (OUT/'failure-matrix.jsonl').open('w') as stream:
        for row in rows:
            raw = search.broad(row['input'],20)
            lines = row['observation']['payload']['lines']
            start = perf_counter()
            groups = [search.retrieve(line['query'], index.product_query(line['query']))
                      for line in lines]
            latency.append((perf_counter()-start)*1000)
            targets = {}
            for part in split_oracle(row['expected']):
                match = SKU.fullmatch(part)
                if not match or match[2] == '0':
                    continue
                targets[match[1]] = None if match[2] == '?' else int(match[2])
            target_evidence = []
            for sku, quantity in targets.items():
                found = {'raw':rank(raw,sku)}
                for method in ('bm25','lexical','eligible'):
                    key = 'parsed' if method == 'bm25' else method
                    found[key] = best(rank([v['sku'] if isinstance(v,dict) else v for v in g[method]],sku)
                                      for g in groups)
                for channel, value in found.items():
                    ranks[channel].append(value)
                target_evidence.append({'sku':sku,'name':index.products.get(sku,{}).get('name'),
                                        'quantity':quantity,'ranks':found,
                                        'line_eligibility':[serialize(g,sku) for g in groups]})
            if row['grade'] == 'PASS':
                continue
            # An oracle may repair candidate lists only. It may not repair intent, counts or row count.
            active = [line for line in lines if line['pending'] != 'cancelled']
            possible = (not row['directives'] and len(active) == len(targets) and bool(active)
                        and all(not line['pending'] and not line.get('review_required') for line in active)
                        and Counter(line['quantity'] for line in active) == Counter(targets.values()))
            optimistic += possible
            if row['directives']:
                stage = 'intent_or_fixture_review'
            elif len(active) != len(targets):
                stage = 'segmentation_or_context'
            elif Counter(line['quantity'] for line in active) != Counter(targets.values()):
                stage = 'quantity_or_alignment'
            elif any(line['pending'] for line in active):
                stage = 'intent_constraints_or_context'
            elif row['missing_skus']:
                stage = 'retrieval_or_query'
            else:
                stage = 'ambiguity_or_projection'
            failures[stage] += 1
            print(json.dumps({'id':row['id'],'input':row['input'],'stage':stage,
                              'directives':row['directives'],'targets':target_evidence,
                              'optimistic_retrieval_repair':possible,'lines':lines},ensure_ascii=False),file=stream)
    large_fixtures = [row for row in map(json.loads, Path('tests/fixtures/natural-language-oracle-v2.jsonl')
                                        .read_text().splitlines()) if row['id'] in {'H097','H098'}]
    (OUT/'large-fixture-conflicts.json').write_text(json.dumps(
        {row['id']:{'issues':row['issues'],'directives':row['directives']} for row in large_fixtures},
        ensure_ascii=False, indent=2))
    large = next(row for row in large_fixtures if row['id']=='H098')
    text = '\n'.join(large['input'].split('\n')[1:101])
    lines = index.interpret(text)
    assert len(lines) == len(large['items']) == 100
    old_lines = json.loads((OUT/'large-before.json').read_text())
    assert len(old_lines) == len(lines)
    counts = Counter()
    with (OUT/'large-order-misses.jsonl').open('w') as stream:
        for old,line,item in zip(old_lines, lines, large['items']):
            sku = item['sku']
            groups = search.retrieve(line['query'], index.product_query(line['query']))
            counts['lines'] += 1
            counts['units'] += line['quantity']
            counts['exact_quantity'] += line['quantity'] == item['quantity']
            counts['bm25@10'] += sku in groups['bm25'][:10]
            counts['eligible@10'] += sku in [entry['sku'] for entry in groups['eligible'][:10]]
            present = sku in {candidate['sku'] for candidate in line['items']}
            counts['displayed'] += present
            previously_present = sku in {candidate['sku'] for candidate in old['items']}
            if not previously_present:
                counts['recovered_from_baseline_misses'] += present
                print(json.dumps({'line':line,'baseline_line':old,'now_displayed':present,'expected':item,'reference_exists':sku in index.products,
                                  'lexical_rank':rank(groups['lexical'],sku),
                                  'bm25_rank':rank(groups['bm25'],sku),'validation':serialize(groups,sku)},
                                 ensure_ascii=False), file=stream)
    print(json.dumps({'targets':len(ranks['raw']),'recall':{k:summarize(v) for k,v in ranks.items()},
                      'failure_stages':failures,'optimistic_additional_passes':optimistic,
                      'hybrid_case_median_ms':round(median(latency),3),
                      'hybrid_case_p95_ms':round(sorted(latency)[303],3),'large':counts},indent=2))


if __name__ == '__main__':
    index = Search.load()
    with closing(Retrieval(index)) as search:
        main(index, search)
