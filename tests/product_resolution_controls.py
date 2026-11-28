"""Separately authored synthetic V2.2 catalogue probes."""
import json

from catalogue import Search
from customer_accuracy import evaluate
from dual_language import darija_interpret
from product_resolution import ProductResolver
from product_resolution_eval import OUT, POLICIES


def main():
    index = Search.load()
    resolver = ProductResolver(index)
    pack = index.products['107726']['name']
    duplicate = index.products['0141']['name']
    duplicate_skus = [sku for sku, item in index.products.items() if item['name'] == duplicate]
    cases = [
        ('title', 'Je voudrais 7 nuxe prodigieuse huile 50 ml',
         [('nuxe prodigieuse huile 50 ml', ['106289'], 7, False)]),
        ('approximate', '3tini 4 huile prodigieuse nuks 50 ml',
         [('huile prodigieuse nuks 50 ml', ['106289', '115459', '106291'], 4, True)]),
        ('duplicate', f'8 {duplicate}', [(duplicate, duplicate_skus, 8, True)]),
        ('size', 'عطيني ٦ nuxe prodigieuse huile 100 ml néroli',
         [('nuxe prodigieuse huile 100 ml néroli', ['112689'], 6, False)]),
        ('conflicting', '7 nuxe prodigieuse huile 50 ml, mais le flacon 100 ml',
         [('nuxe prodigieuse huile 50 ml', ['106289', '114373'], 7, True)]),
        ('promotion', f'bghit 9 {pack}', [(pack, ['107726'], 9, False)]),
        ('dimension', '11 urgo tul ag 15 x 20', [('urgo tul ag 15 x 20', ['1747'], 11, False)]),
    ]
    # A structured list with distinct, existing catalogue records and fresh counts.
    titles = [item for item in index.products.values() if not item['duplicate']
              and item['name'].startswith('NUXE ') and item['name'].isupper()
              and len(item['name'].split()) <= 7][:20]
    assert len(titles) == 20
    expected = [(item['name'], [item['sku']], i, False) for i, item in enumerate(titles, 2)]
    cases.append(('long', '\n'.join(f'{qty} {title}' for title, _, qty, _ in expected), expected))
    with (OUT/'synthetic-controls.jsonl').open('w') as f:
        for identifier, source, answers in cases:
            case = {'id': identifier, 'input': source, 'expected': [
                {'expression': title, 'skus': skus, 'quantity': q, 'clarify': clarify}
                for title, skus, q, clarify in answers]}
            baseline = darija_interpret(resolver.decoder, source)
            arms = {'v21': baseline, **{arm: resolver.resolve(baseline, arm) for arm in POLICIES}}
            print(json.dumps({**case, 'arms': {arm: evaluate(case, rows)[0]
                                              for arm, rows in arms.items()}}, ensure_ascii=False), file=f)


if __name__ == '__main__':
    main()
