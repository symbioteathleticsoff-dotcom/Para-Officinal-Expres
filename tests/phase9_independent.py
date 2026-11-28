"""Handwritten product-intention probe with frozen catalogue labels."""
from contextlib import closing
import json

from candidate_retrieval import Retrieval
from catalogue import Search
from phase9_audit import summarize

PROBES = (
    ('Bghit khmsa sabon Novobac', 'savon Novobac', '2102', 5),
    ('Seringues BD demi ml, trois pièces', 'seringue BD 0,5 ml', '4579', 3),
    ('3tini jouj huile lavante Uriage le litre', 'huile lavante Uriage 1 L', '113651', 2),
    ('Quatre lotions Cystiphane s’il vous plaît', 'lotion Cystiphane', '630', 4),
    ('عطيني ٣ ديال صابون نوفوباك', 'صابون نوفوباك', '2102', 3),
    ('Mets-moi neuf seringues Select 2,5 ml', 'seringue Select 2,5 ml', '108012', 9),
    ('Cinq du lait de toilette pour bébé Mustela, 200 ml', 'Mustela lait toilette bébé 200 ml', '1464', 5),
    ('Jouj eau de soin Uriage première senteur 50 ml', 'Uriage première eau de soin senteur 50 ml', '110647', 2),
    ('Bghit setta déo Vichy bille intensive 72h 50 ml', 'Vichy déo bille intensive 72h 50 ml', '110008', 6),
    ('8 lingettes Novobac, le format 120 unités', 'lingettes Novobac 120 unités', '108682', 8),
    ('Décale à 7 les lotions Cystiphane', 'lotion Cystiphane', '630', None),
    ('Katbi3o savon Novobac ?', 'savon Novobac', '2102', None),
)


if __name__ == '__main__':
    index = Search.load()
    ranks = {'raw':[], 'independent_intention':[], 'eligible':[]}
    observations = []
    with closing(Retrieval(index)) as search:
        for text, intention, sku, count in PROBES:
            if sku not in index.products:
                raise ValueError(sku)
            groups = search.retrieve(intention)
            entry = {'input':text, 'intention':intention,'expected':index.products[sku],
                     'quantity':count,'ranks':{}}
            for method, ordering in [('raw', search.broad(text)), ('independent_intention', groups['bm25']),
                                     ('eligible', [row['sku'] for row in groups['eligible']])]:
                rank = ordering.index(sku) + 1 if sku in ordering else None
                ranks[method].append(rank)
                entry['ranks'][method] = rank
            observations.append(entry)
    print(json.dumps({'recall':{method:summarize(r) for method,r in ranks.items()},
                      'observations':observations},ensure_ascii=False,indent=2))
