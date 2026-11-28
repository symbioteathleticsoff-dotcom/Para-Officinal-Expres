"""Produce a reviewer queue without changing or approving any fixture."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]
baseline = {row['id']:row for row in records(ROOT/'output/phase2/after.jsonl')}
after = {row['id']:row for row in records(ROOT/'output/phase3/after.jsonl')}
oracle = records(ROOT/'tests/fixtures/natural-language-oracle-v2.jsonl')

def diagnose(row, observed):
    kinds = {item['kind'] for item in row['directives']}
    if row['issues']:
        return 'fixture_disagreement', 'Compare the supplied SKU fields against the original product names.'
    if kinds & {'AMB','AMB_OR_UNRESOLVED','CHOICE'}:
        return 'ambiguous_expectation', 'Have a reviewer identify all compatible catalogue variants.'
    if kinds & {'COND','CONDITIONAL_CHOICE','ASK','SEARCH','NO_ORDER','CLARIFY'}:
        return 'language_intent_review', 'Confirm the intended action, conditions and required clarification.'
    if observed and observed['missing_skus']:
        queries = [line['query'] for line in observed['observation']['payload']['lines']]
        if any(term in ' '.join(queries).lower() for term in ('meme','même','nafs','mno','نفس')):
            return 'context_reference', 'Resolve the source product before changing retrieval.'
        return 'retrieval_or_segmentation', 'Compare extracted phrases with requested catalogue attributes and original wording.'
    return 'directive_review', 'Validate the expected final draft and any exclusions against the customer expression.'

for row in oracle:
    old, new = baseline.get(row['id']), after.get(row['id'])
    if not row['requires_semantic_review'] and not row['issues'] and not (old and old['missing_skus']):
        continue
    category,resolution = diagnose(row,new or old)
    lines = (new or old or {}).get('observation',{}).get('payload',{}).get('lines',[])
    print(json.dumps({**row,'review_state':'pending','triage_category':category,'proposed_resolution':resolution,
                      'baseline_missing_skus':old['missing_skus'] if old else None,
                      'current_missing_skus':new['missing_skus'] if new else None,
                      'catalogue_candidates':[{'query':line['query'],'items':line['items']} for line in lines]},
                     ensure_ascii=False))
