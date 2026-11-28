"""Diagnostic counterfactuals. Uses fixture answers exclusively in this offline tool."""
from collections import Counter
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path

from catalogue import Search
from language_qa import SKU, score, split_oracle

OUT = Path('output/phase10')
STAGES = ('A_segmentation','B_description','C_quantity','D_context',
          'E_availability','F_eligibility','G_selection')


def aligned(lines, targets):
    assignment = {}
    for sku in targets:
        matches = [i for i, line in enumerate(lines)
                   if any(item['sku']==sku for item in line['items'])]
        if len(matches)==1 and matches[0] not in assignment.values():
            assignment[sku] = matches[0]
    # Assume alignment only for a single order line and a single expected item.
    if len(lines)==len(targets)==1:
        assignment[next(iter(targets))] = 0
    return assignment


def outcome(case, products, stages):
    lines = deepcopy(case['observation']['payload']['lines'])
    targets = {}
    for part in split_oracle(case['expected']):
        item = SKU.fullmatch(part)
        if item and item[2]!='0':
            targets[item[1]] = None if item[2]=='?' else int(item[2])
    if not targets or case['directives'] or not targets.keys() <= products.products.keys():
        return None
    lines = [line for line in lines if line.get('pending')!='cancelled']
    mapping = aligned(lines,targets)
    if 'A_segmentation' in stages:
        previous = lines
        lines = [previous[mapping[sku]] if sku in mapping else dict(
            original=case['input'],query='',quantity=None,items=[],total=0,status='none',pending=None,
            intention_kind='product',review_required=False) for sku in targets]
        mapping = dict(zip(targets,range(len(lines))))
    for sku, pos in mapping.items():
        line = lines[pos]
        canonical = products.products[sku]
        if 'B_description' in stages:
            line['query'] = canonical['name']
            line.update(products.find(canonical['name'],limit=8,allow_sku=False))
        if 'C_quantity' in stages:
            line['quantity'] = targets[sku]
        if 'D_context' in stages:
            # Only plain fixture requests enter this experiment. Supplying cart
            # operations for open-ended directives requires a separate oracle.
            line['pending'] = None
        if 'E_availability' in stages and sku not in {item['sku'] for item in line['items']}:
            line['items'].append(canonical)
            line['total'] = max(line['total']+1,len(line['items']))
            line['status'] = 'ambiguous' if line['total']>1 else 'candidate'
            line['review_required'] = True
        if 'F_eligibility' in stages and any(item['sku']==sku for item in line['items']):
            # A rank improvement preserves the other candidates and review flags.
            line['items'].sort(key=lambda item:item['sku']!=sku)
        if 'G_selection' in stages and any(item['sku']==sku for item in line['items']):
            line.update(items=[canonical],total=1,status='candidate',review_required=False)
    return score(case,{'payload':{'lines':lines}})['grade']=='PASS'


def main():
    index = Search.load()
    oracle = {r['id']:r for r in map(json.loads,Path('tests/fixtures/natural-language-oracle-v2.jsonl').read_text().splitlines())}
    previous = {r['id']:r for r in map(json.loads,Path('output/phase9/failure-matrix.jsonl').read_text().splitlines())}
    experiments = [(stage,) for stage in STAGES]
    experiments += list(combinations(STAGES,2))
    experiments += [('A_segmentation','B_description','C_quantity'), STAGES]
    passes = Counter({key:0 for key in ('+'.join(expr) for expr in experiments)})
    evaluated = 0
    baseline_passes = 0
    with (OUT/'oracle-failure-matrix.jsonl').open('w') as result:
        for row in map(json.loads,(OUT/'before.jsonl').read_text().splitlines()):
            if row['grade']=='PASS':
                baseline_passes += 1
                continue
            fixture = oracle[row['id']]
            outcomes = {'+'.join(expr):outcome(row,index,expr) for expr in experiments}
            evaluated += outcomes['+'.join(STAGES)] is not None
            for key, passed in outcomes.items():
                passes[key] += passed is True
            prior = previous.get(row['id'],{})
            print(json.dumps({'id':row['id'],'input':row['input'],'expected':row['expected'],
                              'structured_oracle':fixture['items'],'fixture_flags':fixture['issues'],
                              'employee_verified':False,'requires_semantic_review':fixture['requires_semantic_review'],
                              'actual':row['observation']['payload']['lines'],'selected':row['selected'],
                              'stage':prior.get('stage'),'additional_failures':row['causes'],
                              'target_evidence':prior.get('targets',[]),'oracle':outcomes},
                             ensure_ascii=False),file=result)
    print(json.dumps({'baseline_passes':baseline_passes,'plain_cases_evaluated':evaluated,
                      'additional_passes':passes},indent=2))


if __name__ == '__main__':
    main()
