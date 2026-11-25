"""Repeatable synthetic and brief-derived search evaluation."""
import json
from statistics import median
from time import perf_counter

from catalogue import Search

REFERENCE = {
    'shampooing phytokeratine': '106749',
    'brosse à dents tepe bleu souple': '116001',
    'huile lavante uriage 1000 ml': '113651',
    'seringue 2.5 ml medicare': '116696',
    'cystifane lotion': '630',
    'seringue select 2.5': '108012',
}

def evaluate(index, cases):
    timings, ranks = [], []
    for query, expected in cases:
        start = perf_counter()
        found = index.find(query)['items']
        timings.append((perf_counter()-start)*1000)
        ranks.append(next((i for i,p in enumerate(found,1) if p['sku'] == expected),0))
    size = len(ranks)
    return {
        'n': size,
        'top1': round(sum(rank == 1 for rank in ranks)/size,4),
        'top3': round(sum(0 < rank <= 3 for rank in ranks)/size,4),
        'top5': round(sum(0 < rank <= 5 for rank in ranks)/size,4),
        'mrr_at_25': round(sum(1/rank for rank in ranks if rank)/size,4),
        'median_ms': round(median(timings),3),
        'p95_ms': round(sorted(timings)[(95*size+99)//100-1],3),
    }

def main():
    for fuzzy in (False,True):
        index = Search.load(fuzzy=fuzzy)
        exact = [(sku,sku) for sku in index.products]
        sample = list(index.products.values())[::37]
        reordered = [(' '.join(reversed(index.names[p['sku']].split())),p['sku'])
                     for p in sample if not p['duplicate'] and index.names[p['sku']]]
        typo = []
        for product in sample:
            words = index.names[product['sku']].split()
            word = next((w for w in words if w.isalpha() and len(w) >= 6),None)
            if word and not product['duplicate']:
                words[words.index(word)] = word[:2]+word[3:]
                typo.append((' '.join(words),product['sku']))
        print(json.dumps({
            'variant': 'lexical+fuzzy' if fuzzy else 'lexical',
            'exact': evaluate(index,exact), 'brief_examples': evaluate(index,list(REFERENCE.items())),
            'synthetic_reordered': evaluate(index,reordered), 'synthetic_deletion':evaluate(index,typo),
        }))

if __name__ == '__main__':
    main()
