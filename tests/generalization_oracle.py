"""Audit the 138 previously absent expected SKUs using evaluator-only label names."""
from collections import Counter
import json
from pathlib import Path

from catalogue import Search, normalize
from candidate_retrieval import Retrieval

OUT = Path('output/generalization-recovery')


def words(text):
    return set(normalize(text).split())


def main():
    index = Search.load()
    retrieval = Retrieval(index)
    key = {case['id']:case for case in map(json.loads,
          (Path.home()/'Downloads/paraofficinal_50_answer_key.jsonl').open())}
    problems = Counter()
    with (OUT/'missing-reference-oracle.jsonl').open('w') as output:
        for case in map(json.loads,Path('output/external-50/case-results.jsonl').open()):
            outcomes = case['arms']['candidate']
            held = outcomes['turns'][-1]['unresolved']
            expected = {r['sku']:r for r in key[case['id']]['final_expected_items']}
            for sku in outcomes['missing_from_candidates']:
                item = expected[sku]
                oracle = index.find(item['catalogue_name'],limit=25,allow_sku=False)
                token_set = words(item['catalogue_name'])
                ranked = sorted(((len(token_set & words(row['query']))/max(1,len(token_set | words(row['query']))),
                                  pos,row) for pos,row in enumerate(held)),key=lambda value:-value[0])
                confidence, row = (ranked[0][0],ranked[0][2]) if ranked else (0,None)
                if confidence < .55 or row is None:
                    cause = 'no_reliably_aligned_extracted_row'
                elif row['quantity'] is None:
                    cause = 'unbound_quantity_or_contaminated_span'
                else:
                    cause = 'count_bound_current_query_retrieval_miss'
                query_hit = bool(row and sku in {i['sku'] for i in index.find(
                    row['query'], limit=25,allow_sku=False)['items']})
                recall = sku in {p['sku'] for p in oracle['items']}
                problems[cause] += 1
                problems['canonical_title_recalled'] += recall
                problems['baseline_query_recalled_at_25'] += query_hit
                print(json.dumps({'case':case['id'],'sku':sku,'cause':cause,
                                  'baseline_query':row['query'] if row else None,
                                  'source_alignment_overlap':round(confidence,3),
                                  'oracle_title':item['catalogue_name'],'oracle_title_recall':recall,
                                  'baseline_query_recall_at_25':query_hit},ensure_ascii=False),file=output)
    retrieval.close()
    (OUT/'oracle-summary.json').write_text(json.dumps(problems,indent=2)+'\n')


if __name__ == '__main__':
    main()
