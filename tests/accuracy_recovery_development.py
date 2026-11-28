"""Local historical replay and diagnostic oracle interventions on the original suite."""
from collections import Counter
import json
from pathlib import Path
import re
from time import perf_counter

from catalogue import Search, SOURCE_BRANDS, normalize
from candidate_retrieval import attributes
from language_qa import score
from order_graph import clauses
from phase10_oracle import outcome

OUT = Path('output/accuracy-recovery')
EXPERIMENTS = {
    'segmentation_only': ('A_segmentation',),
    'canonical_description_only': ('B_description',),
    'correct_quantity_only': ('C_quantity',),
    'pending_state_only': ('D_context',),
    'add_missing_candidate_only': ('E_availability',),
    'rank_expected_first_only': ('F_eligibility',),
    'oracle_selection_only': ('G_selection',),
    'segmentation_and_quantity': ('A_segmentation','C_quantity'),
    'segmentation_description_quantity': ('A_segmentation','B_description','C_quantity'),
    'all_oracles': ('A_segmentation','B_description','C_quantity','D_context',
                    'E_availability','F_eligibility','G_selection')
}


def read(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def diagnose(case, result, oracle, index):
    lines = result['observation']['payload']['lines']
    visible = {product['sku'] for row in lines for product in row['items']}
    graph = clauses(case['input'])
    typed_edits = [
        node for node in graph
        if node['operation'] or re.search(r'\b(?:remplace|annule|finalement|retire|enl[eè]ve|n9es|dir ghi)\b',
                                         node['source'],re.I)
    ]
    targets = []
    reasons = set()
    plain = not oracle['requires_semantic_review'] and not oracle['directives']
    products = [row for row in lines if row.get('intention_kind')=='product' and
                row.get('pending') not in {'cancelled','rejected','information','exclusion'}]
    if plain:
        expected_mentions = sum(item['state']=='requested' for item in oracle['items'])
        if len(products)<expected_mentions:
            reasons.add('missing_mention')
        if len(products)>expected_mentions:
            reasons.add('extra_or_unattached_mention')
    if oracle['issues'] or oracle['requires_semantic_review']:
        reasons.add('fixture_requires_semantic_adjudication')
    if typed_edits:
        reasons.add('correction_or_operation_present')
    if any(row.get('pending') for row in lines):
        reasons.add('pending_or_validation_gate')
    if any(row['total']>1 for row in lines) or result['ambiguity_expected']:
        reasons.add('ambiguity')
    raw_brands = set(normalize(case['input']).split()) & SOURCE_BRANDS
    parsed_brands = set(normalize(' '.join(row['query'] for row in products)).split()) & SOURCE_BRANDS
    if raw_brands - parsed_brands:
        reasons.add('source_brand_missing_in_product_query')
    def variants(text):
        return {(item.role,item.value,item.excluded) for item in attributes(text)
                if item.role not in {'brand','category'}}
    missing_variants = sorted(variants(case['input']) - variants(' '.join(row['query'] for row in products)))
    if missing_variants:
        reasons.add('explicit_variant_not_carried_by_product_query')
    if any(node['span'] is None for node in graph):
        reasons.add('clause_span_requires_manual_alignment')
    if case['group'] in {'DARIJA','MIXED'} and any(
            node['quantity'] is None and node['state'] is None for node in graph):
        reasons.add('darija_or_mixed_unbound_count_check')
    for item in oracle['items']:
        sku = item['sku']
        if sku not in index.products or item.get('quantity')==0:
            continue
        carriers = [row for row in products if any(p['sku']==sku for p in row['items'])]
        if sku not in visible:
            reasons.add('candidate_absent')
        if carriers and item['quantity'] not in {row['quantity'] for row in carriers}:
            reasons.add('quantity_alignment')
        if any(row['total'] != 1 or row.get('review_required') for row in carriers):
            reasons.add('selection_needs_review')
        target = {'sku':sku,'expected_name':index.products[sku]['name'],
                  'quantity':item['quantity'],'candidate_present':sku in visible,
                  'observed_quantities':[row['quantity'] for row in carriers]}
        targets.append(target)
    if any(item.get('state')!='requested' for item in oracle['items']) or oracle['directives']:
        reasons.add('contextual_or_directive_oracle')
    candidates = {sku for row in products for sku in
                  [item['sku'] for item in row['items']]}
    probes = {key:outcome(result,index,stages) for key,stages in EXPERIMENTS.items()}
    if result['grade']=='PASS':
        primary = 'already_recovered_by_v1'
    elif not plain:
        primary = 'fixture_or_context_needs_adjudication'
    elif probes['segmentation_only']:
        primary = 'segmentation_confirmed_by_oracle'
    elif probes['correct_quantity_only']:
        primary = 'quantity_confirmed_by_oracle'
    elif probes['canonical_description_only']:
        primary = 'description_or_retrieval_confirmed_by_oracle'
    elif probes['pending_state_only']:
        primary = 'validation_or_intention_gate_confirmed_by_oracle'
    elif 'candidate_absent' in reasons:
        primary = 'candidate_absent_cause_unisolated'
    elif 'correction_or_operation_present' in reasons:
        primary = 'correction_or_context_target_unisolated'
    elif 'ambiguity' in reasons or 'selection_needs_review' in reasons:
        primary = 'ambiguity_or_selection'
    else:
        primary = 'combined_or_unisolated'
    return {'primary':primary,'observed_signals':sorted(reasons),'typed_edit_evidence':typed_edits,
            'missing_source_brand_terms':sorted(raw_brands-parsed_brands),
            'source_variant_terms_not_carried':missing_variants,'source_clause_plan':graph,
            'targets':targets,'oracle_interventions':probes,'directives':oracle['directives'],
            'fixture_issues':oracle['issues'],'catalogue_candidates':sorted(candidates),
            'employee_adjudicated':False}


def main():
    index = Search.load()
    archive = read('output/phase12/before.jsonl')
    assert len(archive)==320 and sum(row['grade']=='PASS' for row in archive)==188
    source = {row['id']:row for row in read('tests/fixtures/natural-language-oracle-v2.jsonl')}
    summary, diagnoses, probes = Counter(),Counter(),Counter()
    frozen = OUT/'development-v1.jsonl'
    if frozen.is_file():
        observations = {row['id']:row for row in read(frozen)}
    else:
        observations = {}
        for case in archive:
            start = perf_counter()
            lines = index.interpret(case['input'])
            observed = {'payload':{'lines':lines},'ms':(perf_counter()-start)*1000}
            observations[case['id']] = score(case,observed)
        with frozen.open('x') as replay:
            for row in observations.values():
                print(json.dumps(row,ensure_ascii=False),file=replay)
    with (OUT/'historical-132-failures.jsonl').open('w') as evidence:
        for case in archive:
            compared = observations[case['id']]
            lines = compared['observation']['payload']['lines']
            summary['v1_pass'] += compared['grade']=='PASS'
            summary['changed_grades'] += compared['grade']!=case['grade']
            if case['grade']=='PASS':
                continue
            diagnosis = diagnose(case,compared,source[case['id']],index)
            diagnoses[diagnosis['primary']] += 1
            for key,value in diagnosis['oracle_interventions'].items():
                probes[key] += value is True and compared['grade']!='PASS'
            summary['diagnostic_oracle_cases'] += diagnosis['oracle_interventions']['all_oracles'] is not None
            print(json.dumps({'id':case['id'],'language':case['group'],'input':case['input'],
                              'historical_grade':case['grade'],'v1_grade':compared['grade'],
                              'expected':case['expected'],'parsed':lines,**diagnosis},
                             ensure_ascii=False),file=evidence)
    print(json.dumps({**summary,'historical_nonpasses':sum(diagnoses.values()),
                      'primary_evidence':diagnoses,'additional_strict_passes_with_oracle':probes},indent=2))


if __name__ == '__main__':
    main()
