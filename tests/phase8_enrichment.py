"""Compare name-only search against typed name attributes on the cached source sample."""
from collections import Counter
from contextlib import closing
import hashlib
import json
import sqlite3

from catalogue import Search, normalize
from enrichment_sample import SAMPLE_DB, VERSION
from phase8_accuracy import Experiment


def main():
    index = Search.load()
    totals = Counter()
    with closing(sqlite3.connect(SAMPLE_DB)) as cache, closing(sqlite3.connect(':memory:')) as db:
        search = Experiment(db, index)
        for sku, name, digest, encoded in cache.execute(
            'SELECT sku,source_name,source_hash,attributes FROM extraction WHERE version=?', (VERSION,)
        ):
            if index.products.get(sku, {}).get('name') != name or hashlib.sha256(name.encode()).hexdigest() != digest:
                totals['stale'] += 1
                continue
            totals['current_rows'] += 1
            attributes = [field for field in json.loads(encoded)
                          if field['role'] in {'volume','weight','dimension','concentration','spf','pack'}]
            if not attributes:
                continue
            terms = set(normalize(name).split())
            required = {token for field in attributes for token in normalize(field['text']).split()
                        if token[:1].isdigit() or token.startswith('spf') and token[3:4].isdigit()}
            if not required or not (terms - required):
                continue
            totals['testable_rows'] += 1
            raw = search.ranked('words', terms - required)
            constrained = [candidate for candidate in raw if required <= search.title_terms[candidate]]
            totals['unfiltered_recall_at_5'] += sku in raw[:5]
            totals['constrained_recall_at_5'] += sku in constrained[:5]
            totals['other_candidates_unfiltered_at_5'] += sum(candidate != sku for candidate in raw[:5])
            totals['other_candidates_constrained_at_5'] += sum(candidate != sku for candidate in constrained[:5])
            totals['target_removed_by_filter'] += sku in raw and sku not in constrained
        totals['approved_versions'] = cache.execute("SELECT COUNT(*) FROM review WHERE decision='approved'").fetchone()[0]
    print(json.dumps(totals, indent=2))


if __name__ == '__main__':
    main()
