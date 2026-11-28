"""Offline diagnostic probes. Expected SKUs score candidates, never select them."""
from collections import Counter
import json
from pathlib import Path

from candidate_retrieval import Retrieval
from catalogue import Search

ROOT = Path('output/engine-v26')


def main():
    index = Search.load()
    retrieval = Retrieval(index)
    summary = Counter()
    with (ROOT/'recovery-residual-probes.jsonl').open('w') as stream:
        for line in (ROOT/'v25-residual-audit.jsonl').read_text().splitlines():
            case = json.loads(line)
            ref, = [ref for ref in case['references'] if not ref['strict_line']]
            expected = set(ref['expected']['skus'])
            analysis = retrieval.retrieve(ref['query'])
            compatible = {result['sku'] for key in ('eligible','unknown') for result in analysis[key]}
            missing = 'candidate_absent' in ref['flags']
            summary['retrieval' if missing else 'eligibility'] += 1
            summary['missing_recovered_for_review'] += missing and bool(expected & compatible)
            summary['missing_in_lexical_40'] += missing and bool(expected & set(analysis['lexical']))
            summary['combined_oracle'] += case['oracles']['combined']['strict']
            summary['long_combined_oracle'] += case['reference_count'] >= 20 and case['oracles']['combined']['strict']
            print(json.dumps({'id': case['id'], 'query': ref['query'], 'flags': ref['flags'],
                              'compatibility_partition': {key:[r['sku'] for r in analysis[key]]
                                                          for key in ('eligible','unknown','contradictory')},
                              'expected_recalled_for_review': bool(expected & compatible),
                              'expected_lexical_40': bool(expected & set(analysis['lexical'])),
                              'oracle': case['oracles']}, ensure_ascii=False), file=stream)
    retrieval.close()
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
