"""Compare specialized parsers while retaining sealed baseline artifacts."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalogue import Search, connect, migrate
from external_50_eval import Sessions, read, score_case, verify
from external_50_report import summarize
from generalization_language import GeneralizationInterpreter

OUT = Path('output/generalization-recovery')
ROOT = Path.home()/'Downloads'
INPUT = ROOT/'paraofficinal_50_test_orders.jsonl'
KEY = ROOT/'paraofficinal_50_answer_key.jsonl'
ARMS = {'structured': (True, False, False), 'natural': (False, True, False),
        'combined': (True, True, False), 'combined_context': (True, True, True)}


def session(index, engine, arm):
    app = Sessions(index, arm, engine)
    if ARMS[arm][2]:
        app.draft = engine.session()
    return app


def main():
    orders = read(INPUT)
    index = Search.load()
    engines = {arm:GeneralizationInterpreter(index,use_lists=flags[0],use_natural=flags[1])
               for arm,flags in ARMS.items()}
    prediction_path = OUT/'input-only-predictions.jsonl'
    with prediction_path.open('x') as output:
        for order in orders:
            values = {}
            for arm, engine in engines.items():
                app = session(index,engine,arm)
                values[arm] = [app.send(message) for message in order['messages']]
            print(json.dumps({'id':order['id'],'arms':values},ensure_ascii=False),file=output)
    keys = read(KEY)
    if verify(index,orders,keys):
        raise ValueError('Catalogue drift')
    predictions = read(prediction_path)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'review.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, (OUT/'cases.jsonl').open('x') as output:
            for order,key,record in zip(orders,keys,predictions):
                if not order['id']==key['id']==record['id']:
                    raise ValueError('Input and labels reordered')
                outcomes = {}
                for arm, engine in engines.items():
                    app = session(index,engine,arm)
                    for text, frozen in zip(order['messages'], record['arms'][arm]):
                        actual = app.send(text)
                        if {k:v for k,v in actual.items() if k!='ms'} != {k:v for k,v in frozen.items() if k!='ms'}:
                            raise ValueError('Input-only replay drift')
                    outcome = score_case(order,key,record['arms'][arm],app,db,f"{order['id']}-{arm}")
                    outcomes[arm] = {**outcome,'turns':record['arms'][arm]}
                print(json.dumps({'id':order['id'],'cohort':order['cohort'],'language':order['language'],
                                  'refs':len(key['final_expected_items']),'arms':outcomes},
                                 ensure_ascii=False),file=output)
    cases = read(OUT/'cases.jsonl')
    groups = {'all':cases}
    for key in ('cohort','language'):
        for value in {case[key] for case in cases}:
            groups[value] = [case for case in cases if case[key]==value]
    for length in (20,50,100):
        groups[f'long_{length}'] = [case for case in cases if case['refs']==length]
    (OUT/'summary.json').write_text(json.dumps({
        label:{arm:summarize(group,arm) for arm in ARMS}
        for label,group in groups.items()},indent=2)+'\n')
    for engine in engines.values():
        engine.close()


if __name__ == '__main__':
    main()
