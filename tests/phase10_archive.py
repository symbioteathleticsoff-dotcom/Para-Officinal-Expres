"""Audit retained genuine operations without making any provider requests."""
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path

from candidate_retrieval import attributes
from catalogue import Search
from interpretation_provider import project_operations, validate_proposals, ProposalError
from order_language import fragments
from phase9_archive import assess, records


if __name__ == '__main__':
    index = Search.load()
    reasons = Counter()
    with Path('output/phase10/archived-learning-audit.jsonl').open('w') as output:
        for audit_id,(case,fixture,operations,schema) in enumerate(records(),1):
            original = fixture['input']
            spans = [text for text,_ in fragments(original)]
            reason = assess(index,fixture,operations,schema)
            reasons[reason] += 1
            projection = None
            diagnostic = None
            try:
                proposal = validate_proposals({'operations':operations},len(spans),schema)
                projection = project_operations(index,spans,proposal)
            except ProposalError as error:
                diagnostic = error.diagnostic
            except (ValueError, TypeError, KeyError):
                diagnostic = {'code':'projection_unavailable'}
            operation_evidence = []
            for operation in operations:
                source_id = operation.get('source_id')
                if type(source_id)!=int or not 1<=source_id<=len(spans):
                    continue
                source = spans[source_id-1]
                description = operation.get('description') or ''
                required = tuple(attributes(source))
                proposed = {(c.role,c.value,c.excluded) for c in attributes(description)}
                operation_evidence.append({'source':source,'description':description,
                    'omitted_constraints':[asdict(c) for c in required if (c.role,c.value,c.excluded) not in proposed]})
            expected = {item['sku']:item['quantity'] for item in fixture.get('items',())
                        if item.get('state')=='requested'}
            observed = {row['items'][0]['sku']:row['quantity'] for row in projection or ()
                        if row.get('total')==1 and len(row['items'])==1 and not row.get('pending')}
            checks = {
                'sole_candidate_skus_exist':all(sku in index.products for sku in observed),
                'projected_quantity_agrees_with_fixture':{sku:observed[sku]==count
                    for sku,count in expected.items() if sku in observed},
                'missing_fixture_skus':sorted(expected.keys()-observed.keys()),
                'added_fixture_skus':sorted(observed.keys()-expected.keys()),
            }
            print(json.dumps({'archive_sequence':audit_id,'case':case,'input':original,
                'proposal':operations,'schema':schema,'projected':projection,'diagnostic':diagnostic,
                'fixture_items':fixture.get('items'),'verification':'fixture_only',
                'constraints':operation_evidence,'qualification':reason,'checks':checks,
                'additional_evidence':'Independent confirmation of the exact expression, scope and applicable catalogue variant.'},
                ensure_ascii=False),file=output)
    print(json.dumps({'responses':sum(reasons.values()),'reasons':reasons},indent=2))
