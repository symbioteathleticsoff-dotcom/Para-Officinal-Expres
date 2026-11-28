"""Negative controls with known contradictory candidates and one duplicate pair."""
from collections import Counter
from contextlib import closing
import json

from candidate_retrieval import Retrieval
from catalogue import Search, normalize

# Synthetic minimal catalogue pairs isolate a single adverse property.
CASES = (
    ('wrong_brand','huile Uriage 500 ml','HUILE BIODERMA 500 ML'),
    ('wrong_category','savon Novobac','LINGETTES NOVOBAC X 120 UNITES'),
    ('wrong_volume','gel Cerave 473 ml','GEL CERAVE 236 ML'),
    ('wrong_weight','creme Uriage 50 g','CREME URIAGE 25 G'),
    ('wrong_concentration','minoxidil 5%','MINOXIDIL 2%'),
    ('wrong_spf','creme SPF50+','CREME SPF30'),
    ('wrong_tint','creme beige','CREME DOREE 50 ML'),
    ('wrong_dimensions','bande 3m x 7cm','BANDE 3 M X 5 CM'),
    ('wrong_gauge','aiguille 25G','AIGUILLE 23G'),
    ('wrong_pack','masque boîte de 50','MASQUE X 10 UNITES'),
    ('promo_excluded','savon standard','SAVON PROMO'),
    ('explicit_exclusion','gel sans coffret','COFFRET GEL'),
    ('different_use_unknown','creme anti pigment','CREME ANTI AGE'),
    ('nonexistent','Zzqx produit fictif 999999 ml','GEL INCONNU 50 ML'),
)


def fixture(names):
    return Search([{'sku':f'{i:04}', 'name':name,'normalized':normalize(name)}
                   for i,name in enumerate(names)])


def main():
    results = []
    for label, query, title in CASES:
        with closing(Retrieval(fixture([title]))) as index:
            result = index.retrieve(query)
            status = next((key for key in ('eligible','unknown','contradictory') if result[key]), 'absent')
            results.append({'control':label,'broad_candidate':bool(result['bm25']),
                            'stage':status,'wrong_eligible':status=='eligible',
                            'automatic':any(not c['review_required'] for c in result['eligible'])})
    with closing(Retrieval(fixture(['GEL URIAGE 250 ML'] * 2))) as index:
        result = index.retrieve('gel Uriage 250 ml')
        duplicate = len(result['eligible']) == 2 and all(c['duplicate'] and c['review_required']
                                                        for c in result['eligible'])
    counts = Counter(row['stage'] for row in results)
    assert not any(row['wrong_eligible'] or row['automatic'] for row in results) and duplicate
    print(json.dumps({'cases':results,'stage_counts':counts,'duplicates_review_only':duplicate},indent=2))


if __name__ == '__main__':
    main()
