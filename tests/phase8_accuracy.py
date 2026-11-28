"""Offline retrieval comparison on frozen development interpretations."""
import argparse
from collections import Counter
from contextlib import closing
from pathlib import Path
import json
import math
import re
import sqlite3
from statistics import median
from time import perf_counter

from catalogue import Search, normalize
from language_qa import SKU, split_oracle

DEPTHS = (1, 3, 5, 10, 20)
METHODS = ('shown', 'lexical', 'bm25', 'character', 'rrf', 'numeric_rrf')

NEXT_CHECK = {
    'quantity_or_context': 'Check whether the product quantity is explicit, approximate, or governed by an edit or pack.',
    'reference_absent_from_active_catalogue': 'Verify source revision and intended reference with staff.',
    'ranking_or_query_repair': 'Compare original constraints with candidate promotion or projection filters.',
    'retrieval_or_missing_query_terms': 'Inspect residual terms and context; test bounded lexical suggestions with brand and attribute evidence.',
    'segmentation_description_catalogue_or_deeper_rank': 'Align original spans to products before testing deeper retrieval.',
    'fixture_review_required': 'Request employee interpretation of the original wording and the minimum information required.',
    'intent_or_exact_projection': 'Replay decision and context operations or review the fixture directives.',
}



def read(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def grams(term):
    return {term[i:i + 3] for i in range(len(term) - 2)}


def fts_query(terms):
    return ' OR '.join('"' + term.replace('"', '""') + '"' for term in sorted(terms))


class Experiment:
    def __init__(self, db, index):
        self.db, self.index = db, index
        db.execute('CREATE VIRTUAL TABLE words USING fts5(sku UNINDEXED, title)')
        db.execute('CREATE VIRTUAL TABLE chars USING fts5(sku UNINDEXED, title)')
        db.executemany('INSERT INTO words VALUES (?,?)', index.names.items())
        db.executemany('INSERT INTO chars VALUES (?,?)', (
            (sku, ' '.join(sorted(set().union(*(grams(term) for term in name.split())))))
            for sku, name in index.names.items()
        ))
        self.title_terms = {sku: set(name.split()) for sku, name in index.names.items()}

    def ranked(self, table, terms):
        if not terms:
            return []
        return [sku for (sku,) in self.db.execute(
            f'SELECT sku FROM {table} WHERE {table} MATCH ? ORDER BY rank,sku LIMIT 80',
            (fts_query(terms),)
        )]

    def retrieve(self, line):
        query = self.index.product_query(line['query'])
        terms = set(normalize(query).split())
        timings = {}
        start = perf_counter()
        lexical = [item['sku'] for item in self.index.find(query, limit=20)['items']]
        timings['lexical'] = perf_counter() - start
        start = perf_counter()
        bm25 = self.ranked('words', terms)
        timings['bm25'] = perf_counter() - start
        start = perf_counter()
        character = self.ranked('chars', set().union(*(grams(term) for term in terms)))
        timings['character'] = perf_counter() - start
        start = perf_counter()
        fused = Counter()
        for ranking in (lexical, bm25, character):
            for rank, sku in enumerate(ranking, 1):
                fused[sku] += 1 / (60 + rank)
        rrf = sorted(fused, key=lambda sku: (-fused[sku], sku))
        timings['rrf'] = sum(timings.values()) + perf_counter() - start
        start = perf_counter()
        required = {term for item in line.get('numeric_attributes', [])
                    if item['role'] in {'volume', 'weight', 'dimension', 'concentration', 'spf', 'pack'}
                    for term in normalize(item['text']).split() if re.match(r'^[0-9]|^spf[0-9]', term)}
        numeric = [sku for sku in rrf if required <= self.title_terms[sku]]
        timings['numeric_rrf'] = timings['rrf'] + perf_counter() - start
        ranks = dict(shown=[item['sku'] for item in line['items']], lexical=lexical,
                     bm25=bm25, character=character, rrf=rrf, numeric_rrf=numeric)
        return query, sorted(required), {k: v[:20] for k, v in ranks.items()}, timings


def audit(baseline, oracle, experiment, matrix):
    metrics = {method: Counter() for method in METHODS}
    delays = {method: [] for method in METHODS}
    for row in baseline:
        fixture = oracle[row['id']]
        lines = row['observation']['payload']['lines']
        evidence = []
        for line in lines:
            query, attributes, rankings, timings = experiment.retrieve(line)
            for method, elapsed in timings.items():
                delays[method].append(elapsed * 1000)
            evidence.append({'line': {k:v for k,v in line.items() if k != 'items'},
                             'query': query, 'typed_terms': attributes, 'candidates': rankings})
        expected = {match[1]: {'sku':match[1], 'quantity':None if match[2] == '?' else int(match[2]),
                               'catalogue_name':experiment.index.products.get(match[1], {}).get('name')}
                    for part in split_oracle(row['expected']) if (match := SKU.fullmatch(part)) and match[2] != '0'}
        failures = []
        literal_sku = any(entry['query'].strip() in experiment.index.products for entry in evidence)
        for sku, item in expected.items():
            ranks = {method: min((entry['candidates'][method].index(sku) + 1 for entry in evidence
                                  if sku in entry['candidates'][method]), default=None)
                     for method in METHODS}
            matched = [entry['line'] for entry in evidence if sku in entry['candidates']['shown']]
            for method, rank in ranks.items():
                stat = metrics[method]
                stat['targets'] += 1
                stat['natural_targets'] += not literal_sku
                if rank:
                    stat['reciprocal_rank'] += 1 / rank
                    for depth in DEPTHS:
                        stat[f'@{depth}'] += rank <= depth
                        stat[f'natural@{depth}'] += not literal_sku and rank <= depth
            quantity_matches = (any(line['quantity'] is None for line in matched) if item['quantity'] is None
                                else sum(line['quantity'] or 0 for line in matched) == item['quantity'])
            if not matched or not quantity_matches:
                if matched:
                    stage = 'quantity_or_context'
                elif not sku in experiment.index.products:
                    stage = 'reference_absent_from_active_catalogue'
                elif ranks['lexical']:
                    stage = 'ranking_or_query_repair'
                elif any(ranks[m] for m in ('bm25','character','rrf')):
                    stage = 'retrieval_or_missing_query_terms'
                else:
                    stage = 'segmentation_description_catalogue_or_deeper_rank'
                supporting = [i for i, entry in enumerate(evidence)
                              if sku in entry['candidates']['bm25'] or sku in entry['candidates']['shown']]
                failures.append({'expected':item, 'stage':stage,'best_case_ranks':ranks,
                                 'supporting_line_indices':supporting,'next_check':NEXT_CHECK[stage]})
        # Noise proxy on single-product, single-line cases with a uniquely matching baseline.
        if len(expected) == len(evidence) == 1 and evidence[0]['candidates']['shown'] == list(expected):
            for method in METHODS:
                ranking = evidence[0]['candidates'][method]
                metrics[method]['control_cases'] += 1
                metrics[method]['other_top1'] += bool(ranking and ranking[0] not in expected)
                metrics[method]['empty_top1'] += not ranking
        if row['grade'] != 'PASS' or failures:
            first_evidence = ('fixture_review_required' if fixture['requires_semantic_review']
                              else failures[0]['stage'] if failures else 'intent_or_exact_projection')
            print(json.dumps({'id':row['id'],'input':row['input'],'grade':row['grade'],
                              'first_observable_stage':first_evidence,'next_check':NEXT_CHECK[first_evidence],
                              'causes':row['causes'],
                              'fixture_issues':fixture['issues'],'directives':fixture['directives'],
                              'expected':fixture['items'],'selected':row['selected'],
                              'failures':failures,'lines':evidence},ensure_ascii=False),file=matrix)
    for method, stat in metrics.items():
        stat['mrr_at_20'] = stat.pop('reciprocal_rank', 0) / stat['targets']
        samples = sorted(delays[method])
        if samples:
            stat['median_ms'] = round(median(samples), 3)
            stat['p95_ms'] = round(samples[math.ceil(len(samples) * .95) - 1], 3)
    return metrics


def contradictory_volume_controls(experiment):
    """Test whether retrieval returns candidates for an impossible explicit volume."""
    index = experiment.index
    volume = '999999ml'
    assert volume not in index.tokens
    result = Counter()
    controls = sorted((sku, name) for sku, name in index.names.items()
                      if any(re.fullmatch(r'\d+(?:\.\d+)?ml', term) for term in name.split()))
    for _, name in controls[::max(1, len(controls) // 50)][:50]:
        query = re.sub(r'\b\d+(?:\.\d+)?ml\b', volume, name)
        line = {'query':query, 'numeric_attributes':[{'role':'volume','text':volume}], 'items':[]}
        _, _, rankings, _ = experiment.retrieve(line)
        result['controls'] += 1
        for method, items in rankings.items():
            if method != 'shown':
                result[method] += bool(items)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline')
    parser.add_argument('matrix')
    args = parser.parse_args()
    oracle = {row['id']:row for row in read('tests/fixtures/natural-language-oracle-v2.jsonl')}
    start = perf_counter()
    index = Search.load()
    with closing(sqlite3.connect(':memory:')) as db, open(args.matrix,'w') as matrix:
        experiment = Experiment(db,index)
        setup = perf_counter() - start
        totals = audit(read(args.baseline), oracle, experiment, matrix)
        print(json.dumps({'index_seconds':round(setup,3),'catalogue_size':len(index.products),
                          'metrics':totals, 'contradictory_volume_controls':
                          contradictory_volume_controls(experiment)},indent=2))


if __name__ == '__main__':
    main()
