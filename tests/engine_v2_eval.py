"""Paired evaluation using the existing frozen scorers and fixed evaluation inputs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from catalogue import Search, normalize
from candidate_retrieval import attributes, NUMERIC
from customer_accuracy import FINGERPRINT, FIXTURE, active, evaluate, summarize
from experimental_language import Decoder
from language_qa import read, score

OUT = Path('output/engine-v2')
OLDER = Path('tests/fixtures/natural-language-oracle-v2.jsonl')
OLDER_HASH = '6681ba4a29865530629ad9de4fc195535525d11de53ec2b84761ee1d85e9b8cc'
ARMS = ('v1','line','lattice')


def components(source, expected, rows, alignment):
    # Exact raw boundaries require an independently annotated source span.
    # This frozen oracle exposes authored product wording, not offsets.
    counts = Counter()
    for record in alignment:
        target = expected[record['expected']]
        position = record['row']
        counts['mentions'] += position is not None
        if position is None:
            continue
        row = rows[position]
        expression = target['expression']
        if 'product_span' in target and 'product_span' in row:
            counts['exact_source_product_boundary'] += row['product_span']==target['product_span']
            counts['exact_source_quantity_boundary'] += row['quantity_span']==target['quantity_span']
        if target.get('edited'):
            counts['annotated_edit_target'] += 1
            operations = row.get('operations', [])
            counts['correct_edit_target'] += any(
                event['target_span']==target['product_span'] and event['before']==target['initial_quantity']
                and event['after']==target['quantity'] for event in operations)
        if 'initial_quantity' in target:
            initial = row.get('operations',[{'before':row['quantity']}])[0]['before']
            counts['initial_quantity_correct'] += initial==target['initial_quantity']
        counts['normalized_boundary_match'] += normalize(expression) == normalize(row['query'])
        if 'source_span' in row:
            start,end = row['source_span']
            a,b = row['product_span']
            counts['auditable_span'] += (
                source[start:end] == row['original'] and source[a:b].strip() == row['query']
                and 0<=start<=a<=b<=end<=len(source))
        counts['quantity_binding'] += record['quantity_correct']
        target_constraints = {(value.role,value.value,value.excluded) for value in attributes(expression)
                              if value.role in NUMERIC}
        current = {(value.role,value.value,value.excluded) for value in attributes(row['query'])
                   if value.role in NUMERIC}
        counts['numeric_attributes'] += len(target_constraints)
        counts['numeric_attributes_preserved'] += len(target_constraints & current)
        if row.get('operations') or row.get('edits'):
            counts['aligned_mentions_with_edits'] += 1
    return dict(counts)


def evaluate_runs(cases, engines, label, customer):
    result = {}
    with (OUT/f'{label}-paired.jsonl').open('x') as output:
        for arm,engine in engines.items():
            observations = []
            for case in cases:
                start = perf_counter()
                try:
                    rows = engine(case['input'])
                except ValueError:
                    rows = []
                ms = (perf_counter()-start)*1000
                if customer:
                    metrics, alignment = evaluate(case,rows)
                    metrics.update(components(case['input'],case['expected'],active(rows),alignment))
                    item = {key:case[key] for key in ('id','category','customer_language','difficulty','reference_count')}
                    item.update(ms=ms,metrics=metrics)
                else:
                    verdict = score(case,{'payload':{'lines':rows}})
                    item = {'id':case['id'],'ms':ms,'grade':verdict['grade'],
                            'candidate_recall':verdict['identified_skus'],
                            'quantity_correct_with_candidate':verdict['correct_quantities'],
                            'wrong_automatic_sku_on_plain_cases':verdict['unexpected_selected_on_plain_cases']}
                observations.append(item)
                print(json.dumps({'engine':arm,**item,'lines':rows},ensure_ascii=False),file=output)
            if customer:
                result[arm] = summarize(observations)
            else:
                result[arm] = {
                    'cases':len(observations),
                    'grade':dict(Counter(o['grade'] for o in observations)),
                    'candidate_recall':sum(o['candidate_recall'] for o in observations),
                    'quantity_correct_with_candidate':sum(o['quantity_correct_with_candidate'] for o in observations),
                    'wrong_automatic_sku_on_plain_cases':sum(o['wrong_automatic_sku_on_plain_cases'] or 0
                                                            for o in observations),
                }
    (OUT/f'{label}-summary.json').write_text(json.dumps(result,indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('split',choices=('development','held-out','customer','transfer'))
    args = parser.parse_args()
    index = Search.load()
    assert len(index.products)==16159
    engines = dict(zip(ARMS,(index.interpret,Decoder(index,'line').interpret,Decoder(index,'lattice').interpret)))
    if args.split=='customer':
        assert sha256(FIXTURE.read_bytes()).hexdigest()==FINGERPRINT
        cases = read(FIXTURE)
    elif args.split=='transfer':
        cases = read(Path('tests/fixtures/engine-v2-transfer.jsonl'))
    else:
        assert sha256(OLDER.read_bytes()).hexdigest()==OLDER_HASH
        selected = 'development' if args.split=='development' else 'held_out'
        cases = [case for case in read(Path('tests/fixtures/natural-language.jsonl')) if case['split']==selected]
        if selected=='development':
            archive = {case['id']:case for case in read(Path('output/accuracy-recovery/development-v2.jsonl'))}
            cases = [{**case,'expected':archive[case['id']]['expected']} for case in cases]
        else:
            oracle = {row['id']:row for row in read(OLDER)}
            for case in cases:
                answer = oracle[case['id']]
                case['expected'] = ';'.join([f"SKU {item['sku']}={item['quantity'] if item['quantity'] is not None else '?'}"
                                             for item in answer['items']] +
                                            [directive['source'] for directive in answer['directives']])
    evaluate_runs(cases,engines,args.split,args.split in {'customer','transfer'})


if __name__=='__main__':
    main()
