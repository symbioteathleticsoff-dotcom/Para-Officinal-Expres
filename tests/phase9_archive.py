"""Find archived genuine proposals that independently support a new local rule."""
from collections import Counter
import json
from pathlib import Path

from candidate_retrieval import learned_constraints_supported
from catalogue import Search
from interpretation_provider import project_operations, validate_proposals, ProposalError
from learning import expression_key
from order_language import fragments


def records():
    for row in map(json.loads, Path('output/phase6/replayed-proposals.jsonl').open()):
        yield row['case'], row['expected'], row['operations'], 1
    for row in map(json.loads, Path('output/phase7/live-audit.jsonl').open()):
        if row['saved_operations']:
            yield row['case'], row['original_case'], row['saved_operations'], 2 if row['config']=='terra_schema' else 1


def assess(index, fixture, proposal, schema):
    expected = [item for item in fixture.get('items',()) if item['state']=='requested']
    if len(expected) != 1:
        return 'requires_multi_line_oracle'
    target = expected[0]
    text = fixture['input']
    local = index.interpret(text)
    if len(local) != 1 or local[0]['pending'] or local[0]['quantity'] != target['quantity']:
        return 'local_quantity_segmentation_or_context_unverified'
    line = local[0]
    if line['total']:
        return 'existing_candidates_or_ambiguity'
    try:
        expression_key(line['query'],'alias')
        source = [original for original,_ in fragments(text)]
        operations = validate_proposals({'operations':proposal},len(source),schema)
        assisted = project_operations(index,source,operations)
    except (ValueError, ProposalError):
        return 'expression_or_proposal_ineligible'
    if (len(assisted)!=1 or assisted[0]['pending'] or assisted[0]['quantity']!=target['quantity']
        or [item['sku'] for item in assisted[0]['items']] != [target['sku']]
        or assisted[0]['total']!=1
        or not learned_constraints_supported(line['query'],index.products[target['sku']]['name'])):
        return 'no_independently_confirmed_unique_proposal'
    return 'candidate_for_employee_review'


if __name__ == '__main__':
    index = Search.load()
    outcomes = Counter()
    with Path('output/phase9/archive-review.jsonl').open('w') as output:
        for case, fixture, proposal, schema in records():
            result = assess(index, fixture, proposal, schema)
            outcomes[result] += 1
            print(json.dumps({'case':case, 'result':result}),file=output)
    print(json.dumps(outcomes,indent=2))
