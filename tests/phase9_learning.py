"""Synthetic wording/format generalization and archive review, entirely offline."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from candidate_retrieval import Retrieval
from catalogue import Search, connect, migrate
from interpretation_provider import ProviderConfig, route_interpretation
from learning import LearnedIndex, catalogue_version, propose, review


# One teaching alias per SKU. Evaluation changes the surrounding request,
# quantity, language, or ownership and keeps the approved lexical key fixed.
TEACHING = (
    ('sabon nvobkk','2102'), ('gel moussan cervaa','108393'),
    ('ghassoul ouryajj','113651'), ('lotion sistiffann','630'),
    ('seringue baydayy','4579'), ('seringue silikk','108012'),
    ('shampooing novuffaan','8811'), ('bande sterrffi','0453'),
    ('صابون نوفوباقق','2102'), ('زيت اوريااج','113651'),
)
# The named product from the catalogue acts as a reference for the local label,
# not as an input to the retrieval system.
SHELLS = (
    ('3tini jouj {}',2), ('Je voudrais cinq {}.',5),
    ('Bghit ٩ {}',9), ('{} : 6',6), ('عطيني ٣ ديال {}',3),
    ('Salam, 8 x {}',8), ('Bghit rb3a dyal {}',4),
    ('Bonjour, je voudrais 2 {}.',2), ('3tini sept {}',7), ('{} x10',10),
)


class OfflineProvider:
    def propose(self, _):
        raise AssertionError('Provider must remain disabled')


def run(index, search, db):
    revision = catalogue_version(index)
    enrolled = []
    rejected = {}
    for phrase, sku in TEACHING:
        try:
            with db:
                rule = propose(db,index,revision,'alias',phrase,sku,'fixture','Synthetic mapping')
                review(db,index,revision,rule,'approve','test','Catalogue label and declared association')
        except ValueError as ex:
            rejected[phrase] = str(ex)
        else:
            enrolled.append(phrase)

    totals = Counter()
    target = Path('output/phase9/generalization.jsonl')
    with target.open('w') as output:
        for phrase, sku in TEACHING:
            for n, (template, quantity) in enumerate(SHELLS):
                text = template.format(phrase)
                learned = LearnedIndex(index, db, revision, f'synthetic-customer-{n % 4}')
                original = index.interpret(text)
                revised = learned.interpret(text)
                totals['cases'] += 1
                groups = {}
                if len(original) == 1:
                    parsed = original[0]
                    probe = search.retrieve(parsed['query'], index.product_query(parsed['query']))
                    supported = [i['sku'] for i in revised[0]['items']] if revised[0].get('learned_rule') else []
                    combined = search.retrieve(parsed['query'], index.product_query(parsed['query']), supported)
                    groups = {
                        'base_candidate': any(i['sku'] == sku for i in parsed['items']),
                        'learned_candidate': any(i['sku'] == sku for i in revised[0]['items']),
                        'advanced_candidate': any(i['sku'] == sku for i in probe['eligible'][:10]),
                        'combined_candidate': any(i['sku'] == sku for i in combined['eligible'][:10]),
                        'advanced_discovered':sku in probe['bm25'][:10],
                        'quantity_correct':parsed['quantity']==quantity,
                    }
                    for label, rows in (('base', original), ('learned', revised)):
                        row = rows[0]
                        eligible = row['total']==1 and not row['review_required'] and not row['pending']
                        groups[label+'_exact'] = bool(eligible and groups[label+'_candidate'] and row['quantity']==quantity)
                        groups[label+'_wrong_auto'] = bool(eligible and not groups[label+'_exact'])
                    if revised[0].get('learned_rule') and revised[0]['quantity'] is not None:
                        out = route_interpretation(learned,text,ProviderConfig('hybrid'),OfflineProvider())
                        groups['local_provider_route_bypassed'] = bool(out.get('learned_bypass'))
                for key, value in groups.items():
                    totals[key] += value
                print(json.dumps({'input':text,'sku':sku,'quantity':quantity,'results':groups},
                                 ensure_ascii=False),file=output)
    return {'approved':enrolled,'rejected':rejected,'scores':totals}


if __name__ == '__main__':
    index = Search.load()
    with TemporaryDirectory() as directory, closing(Retrieval(index)) as search:
        db_path = Path(directory)/'learning.sqlite3'
        migrate(db_path)
        with closing(connect(db_path)) as db:
            print(json.dumps(run(index,search,db),ensure_ascii=False,indent=2))
