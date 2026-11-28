"""Freeze catalogue-sampled transfer inputs and replay without external services."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

from accuracy_resolution import AccuracyInterpreter
from catalogue import Search
from coverage_language import CoverageInterpreter
from customer_accuracy import active, evaluate
from dual_language import eligible
from transactional_language import ConversationDraft

OUT = Path('output/final-accuracy')


def product(query, sku, quantity):
    return {'expression':query,'skus':[sku],'quantity':quantity,'clarify':False}


def cases(index, holdout=False):
    if holdout:
        yield {'id':'separate-count-field','input':'SERINGUE INSULINE BD 1 ML quantité : quatre',
               'expected':[product('SERINGUE INSULINE BD 1 ML','4581',4)]}
        yield {'id':'holdout-correction','input':'5 CICABIO CREME CICATRISANTE 40 ML\n'
               'CICABIO CREME CICATRISANTE 40 ML mets 8',
               'expected':[product('CICABIO CREME CICATRISANTE 40 ML','2303',8)]}
        yield {'id':'holdout-ambiguous-dimension','input':'3 urgo tul ag',
               'expected':[{'expression':'urgo tul ag','skus':['8589','1747'],
                            'quantity':3,'clarify':True}]}
    else:
        yield {'id':'quantity-postposed','input':'HUILE LAVANTE 500 ML URIAGE, quantité : onze',
               'expected':[product('HUILE LAVANTE 500 ML URIAGE','108336',11)]}
        yield {'id':'explicit-title-correction','input':'4 NUXE PRODIGIEUSE HUILE 50 ML\n'
               'NUXE PRODIGIEUSE HUILE 50 ML mets 9',
               'expected':[product('NUXE PRODIGIEUSE HUILE 50 ML','106289',9)]}
        yield {'id':'ambiguous-volume','input':'3 huile lavante uriage',
               'expected':[{'expression':'huile lavante uriage','skus':['108336','113651'],
                            'quantity':3,'clarify':True}]}
    # Sample by catalogue attributes, without invoking either engine to choose rows.
    products = [row for sku,row in index.products.items() if not row['duplicate']
                and re.fullmatch(r"[A-ZÉÈÀ][A-ZÉÈÀ ]+ \d+ (?:ML|GR)", row['name'])
                and len(row['name'].split()) >= 5 and row['name'].split()[0] not in ('PROMO','SUPP')]
    for length in (20,50,100):
        offset = {20:220,50:240,100:290}[length] if holdout else length//2
        sample = products[offset:offset+length]
        assert len(sample) == length
        expected = [product(row['name'],row['sku'],i%17+1) for i,row in enumerate(sample)]
        source = '\n'.join(f"{item['quantity']} {item['expression']}" for item in expected)
        yield {'id':f'catalogue-{length}','input':source,'expected':expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout', action='store_true')
    args = parser.parse_args()
    index = Search.load()
    fixtures = list(cases(index,args.holdout))
    prefix = 'heldout' if args.holdout else 'fresh'
    freeze = OUT/f'{prefix}-synthetic.jsonl'
    payload = ''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in fixtures).encode()
    if freeze.exists():
        if freeze.read_bytes() != payload:
            raise ValueError('Transfer fixture drift')
    else:
        freeze.write_bytes(payload)
    (OUT/f'{prefix}-synthetic.sha256').write_text(sha256(payload).hexdigest()+'\n')
    engines = {'v25':CoverageInterpreter(index),'candidate':AccuracyInterpreter(index)}
    with (OUT/f'{prefix}-transfer.jsonl').open('w') as output:
        for case in fixtures:
            outcomes = {}
            for name, engine in engines.items():
                start = perf_counter()
                rows = engine.interpret(case['input'])
                duration = round((perf_counter()-start)*1000,3)
                outcomes[name] = {'metrics': evaluate(case, rows)[0], 'ms':duration,
                                  'unresolved_rows':sum(not eligible(row) for row in active(rows))}
            print(json.dumps({'id':case['id'],'refs':len(case['expected']),'arms':outcomes}),file=output)
        for name, engine in engines.items():
            draft = ConversationDraft(engine)
            draft.submit('3 URGO TUL AG 15 X 20',0)
            draft.submit('Je rectifie le conditionnement',1)
            try:
                draft.review(2)
            except ValueError:
                print(json.dumps({'id':'contradictory-unbound-correction','arm':name,
                                  'confirmation_blocked':True}),file=output)
            else:
                raise AssertionError('Unresolved correction was eligible for confirmation')
    engines['candidate'].close()


if __name__ == '__main__':
    main()
