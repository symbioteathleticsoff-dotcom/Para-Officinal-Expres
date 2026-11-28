"""Re-run frozen comparative regressions and write local post-freeze controls."""
import argparse
import json
from pathlib import Path
import re

from catalogue import Search
from customer_accuracy import FIXTURE, evaluate
from external_50_eval import Sessions
from generalization_language import GeneralizationInterpreter

OUT = Path('output/generalization-recovery')


def probes(index):
    titles = [r for r in index.products.values() if not r['duplicate'] and
              re.fullmatch(r'[A-ZÉÈÀ][A-ZÉÈÀ ]+ \d+ (?:ML|GR)',r['name'])]
    for n, offset in ((20,700),(50,720),(100,770)):
        sample = titles[offset:offset+n]
        assert len(sample)==n
        names = [r['name'] for r in sample]
        quantities = [i%19+1 for i in range(n)]
        lines = [('Voici la liste de commande :'), 'Livraison vendredi matin']
        for i,(title,count) in enumerate(zip(names,quantities)):
            lines.append(f'{title} – {count} flacons' if i%2 else f'{count} tubes {title}')
        yield {'id':f'postfreeze-{n}','input':'\n'.join(lines),
               'expected':[{'expression':title,'skus':[r['sku']],'quantity':q,'clarify':False}
                           for title,r,q in zip(names,sample,quantities)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comparative',action='store_true')
    args = parser.parse_args()
    index = Search.load()
    engine = GeneralizationInterpreter(index)
    if args.comparative:
        cases = list(map(json.loads,FIXTURE.open()))
        name = 'comparative-regression'
    else:
        cases = list(probes(index))
        name = 'postfreeze-synthetic'
        with (OUT/'postfreeze-fixtures.jsonl').open('x') as f:
            for case in cases:
                print(json.dumps(case,ensure_ascii=False),file=f)
    with (OUT/(name+'.jsonl')).open('x') as f:
        for case in cases:
            rows = engine.interpret(case['input'])
            metrics,_ = evaluate(case,rows)
            print(json.dumps({'id':case['id'],'metrics':metrics}),file=f)
    engine.close()


if __name__ == '__main__':
    main()
