"""Prepare and replay natural product-list sizes without API access."""
import json
from statistics import median
from time import perf_counter
from unittest.mock import patch

from catalogue import ROOT, Search
from interpretation_provider import ProviderConfig, route_interpretation
from phase4_benchmark import read

def main():
    oracle = next(row for row in read(ROOT/'tests/fixtures/natural-language-oracle-v2.jsonl')
                  if row['id']=='H098')
    original_lines = oracle['input'].splitlines()[1:101]
    index = Search.load()
    output = ROOT/'output'/'phase5'
    output.mkdir(parents=True,exist_ok=True)
    fixtures, results = [], []
    for count in (1,5,10,20,50,100):
        text = '\n'.join(original_lines[:count])
        expected = oracle['items'][:count]
        fixtures.append({'id':f'P5-L{count:03}','input':text,'expected':expected})
        timings = []
        for _ in range(5):
            started = perf_counter()
            rows = index.interpret(text)
            timings.append((perf_counter()-started)*1000)
        assert len(rows) == count
        recovery = None
        if count > 30:
            with patch('interpretation_provider.OpenAIInterpreter.propose',side_effect=AssertionError('No API allowed')):
                response = route_interpretation(index,text,ProviderConfig('ai'))
            assert response['lines'] == rows
            recovery = response['fallback']
        results.append({'size':count,'rows':len(rows),
                        'correct_quantities':sum(row['quantity']==item['quantity'] for row,item in zip(rows,expected)),
                        'expected_sku_in_candidates':sum(item['sku'] in {p['sku'] for p in row['items']}
                                                         for row,item in zip(rows,expected)),
                        'median_local_ms':round(median(timings),2),'remote_capacity_fallback':recovery})
    for name, rows in [('order-size-fixtures.jsonl',fixtures),('order-size-local.jsonl',results)]:
        (output/name).write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))
    for result in results:
        print(json.dumps(result))

if __name__=='__main__':
    main()
