"""Compare archived structured proposals without a provider or ledger writes."""
import json
import sys

from pathlib import Path

from catalogue import DB, Search
from interpretation_provider import ProviderConfig, route_interpretation
from phase4_benchmark import evaluate
from phase6_replay import ReplayProvider


def main():
    index = Search.load(Path(sys.argv[1]) if len(sys.argv) > 1 else DB)
    for raw in sys.stdin:
        record = json.loads(raw)
        if 'saved_operations' in record:
            if record['saved_operations'] is None:
                continue
            fixture = record['original_case']
            record = {'case':record['case'],'model':record['config'],'expected':fixture,
                      'input':fixture['input'],'operations':record['saved_operations']}
        provider = ReplayProvider({'operations':record['operations'],'usage':{}}, None)
        output = route_interpretation(index, record['input'], ProviderConfig('ai', schema_version=2 if record['model']=='terra_schema' else 1), provider)
        lines = output['lines']
        if record['case'] == 'P601':
            intent = [line['quantity'] for line in lines] == [3, 7]
            scores = (intent, intent and not lines[0]['items'] and
                      [item['sku'] for item in lines[1]['items']] == ['630'])
        else:
            scores = evaluate(record['expected'], output)
        print(json.dumps({'case':record['case'],'model':record['model'],'route':output['route'],
                          'fallback':output.get('fallback'),'scores':scores,
                          'projection':[[line['quantity'],[item['sku'] for item in line['items']]]
                                        for line in output['lines']]}))


if __name__ == '__main__':
    main()
