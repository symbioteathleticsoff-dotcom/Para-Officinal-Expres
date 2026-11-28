"""Read-only diagnostic replay of the recorded Phase 4 synthetic comparison."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
from statistics import mean, median

from ai_usage import estimated_microusd
from catalogue import ROOT, Search, connect
from interpretation_provider import ProposalError, project_operations, validate_proposals
from order_language import fragments
from phase4_benchmark import FIXTURE, evaluate, read

def classify(fixture, record, saved, index):
    if not saved:
        return {'stage':'provider_response_or_validation','reason':'response and exact error not recorded'}
    parts = [original for original,_ in fragments(fixture['input'])]
    try:
        operations = validate_proposals({'operations':saved['operations']},len(parts))
    except ProposalError as error:
        return error.diagnostic
    try:
        projected = project_operations(index,parts,operations)
    except ProposalError as error:
        return {**error.diagnostic,'validated_operations':operations}
    before = evaluate(fixture,{'lines':projected})
    completed = record['route']=='ai'
    stage = 'passed'
    if not completed:
        stage = 'historical_failure_not_reproduced'
    elif not record['order_correct']:
        if before[1]:
            stage = 'disagreement_guard'
        elif fixture['state']=='information':
            stage = 'intent_classification'
        elif any(row['pending'] for row in projected):
            stage = 'pending_intent_or_constraints'
        elif not before[0]:
            stage = 'quantity_or_mention_extraction'
        elif any(not row['items'] for row in projected):
            stage = 'catalogue_retrieval'
        elif any(row['total']>1 for row in projected):
            stage = 'ambiguity_resolution'
        else:
            stage = 'candidate_or_projection_mismatch'
    return {'stage':stage,'validated_operations':operations,
            'before_disagreement_guard':{'interpretation':before[0],'order':before[1],'lines':projected}}

def shadow_hints(matrix, model):
    """Suggest only on a one-to-one source match with an unresolved local line."""
    hints = []
    for case,row in matrix.items():
        local = row['engines']['deterministic']['lines']
        remote = row['engines'][model]
        if remote['route'] != 'ai':
            continue
        expected = {(item['sku'],item['quantity']) for item in row['oracle']['items'] if item['quantity']}
        for proposal in remote['lines']:
            if proposal['pending'] or proposal['total'] != 1 or not proposal['quantity']:
                continue
            matching = [line for line in local if line['original'].strip() == proposal['original'].strip()]
            if len(matching) != 1:
                continue
            line = matching[0]
            if line['pending'] or line['total'] or line['quantity'] not in (None,proposal['quantity']):
                continue
            sku = proposal['items'][0]['sku']
            hints.append({'case':case,'sku':sku,'quantity':proposal['quantity'],
                          'matches_oracle':(sku,proposal['quantity']) in expected,'manual_review':True})
    return hints


def main():
    directory = ROOT/'output'/'phase4'
    source = max(directory.glob('live-40-*.jsonl'),key=lambda path:path.stat().st_mtime_ns)
    local = {row['case']:row for row in read(directory/'deterministic-40-verified.jsonl')}
    fixtures = {row['id']:row for row in read(FIXTURE)}
    records = read(source)
    models = list(dict.fromkeys(row['model'] for row in records))
    by_model = {model:{row['case']:row for row in records if row['model']==model} for model in models}
    if len(records) != len(models)*len(fixtures) or any(set(rows)!=set(fixtures) for rows in by_model.values()):
        raise ValueError('Incomplete or duplicated live benchmark')
    joint = {case for case in fixtures if all(rows[case]['route']=='ai' for rows in by_model.values())}
    target = ROOT/'output'/'phase5'
    target.mkdir(parents=True,exist_ok=True)
    matrix = {}
    with closing(connect()) as db:
        index = Search.load()
        for case,fixture in fixtures.items():
            engines = {'deterministic':{**local[case],'end_to_end':evaluate(fixture,local[case])}}
            for model,rows in by_model.items():
                record = rows[case]
                entry = db.execute('SELECT proposal,status FROM ai_sessions WHERE id=?',
                                   (record['session_id'],)).fetchone()
                saved = json.loads(entry['proposal']) if entry and entry['proposal'] else None
                engines[model] = {**record,'end_to_end':evaluate(fixture,record),
                                  'session_status':entry['status'] if entry else None,
                                  'diagnosis':classify(fixture,record,saved,index)}
            matrix[case] = {'case':case,'oracle':fixture,'common_model_completion':case in joint,'engines':engines}
    (target/'case-matrix.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in matrix.values()))
    summary = {'source':source.name,'joint_completed':len(joint),'models':{}}
    local_failed = {case for case,row in local.items() if not row['order_correct']}
    summary['deterministic_misses'] = sorted(local_failed)
    summary['terra_shadow_hints'] = shadow_hints(matrix,'gpt-6.1-terra')
    summary['oracle_union_order'] = sum(any(r['end_to_end'][1] for r in row['engines'].values()) for row in matrix.values())
    for model in ('deterministic',*models):
        rows = {case:row['engines'][model] for case,row in matrix.items()}
        completed = [row for row in rows.values() if row['route']=='ai' or model=='deterministic']
        passes = [row for row in rows.values() if row['end_to_end'][1]]
        attempts = [attempt for row in rows.values() for attempt in row['attempts']]
        cost = sum(attempt['cost_microusd'] or 0 for attempt in attempts)
        priced = [attempt for attempt in attempts if attempt['input_tokens'] is not None]
        tokens = ('input_tokens','cached_tokens','cache_write_tokens','output_tokens','reasoning_tokens')
        repriced = sum(estimated_microusd(model,a) for a in priced) if priced else 0
        summary['models'][model] = {
            'completed':len(completed),'attempts':len(attempts),
            'common_interpretation':sum(rows[case]['end_to_end'][0] for case in joint),
            'common_order':sum(rows[case]['end_to_end'][1] for case in joint),
            'end_to_end_interpretation':sum(row['end_to_end'][0] for row in rows.values()),
            'end_to_end_order':len(passes),
            'completion_only_interpretation':sum(row['interpretation_correct'] is True for row in completed),
            'completion_only_order':sum(row['order_correct'] is True for row in completed),
            'rescued':sorted(case for case in local_failed if rows[case]['route']=='ai' and rows[case]['order_correct']),
            'local_pass_ai_failed':sorted(case for case,row in rows.items()
                                        if row['route']=='ai' and not row['order_correct'] and case not in local_failed),
            'fallbacks':{case:row['diagnosis'] for case,row in rows.items() if row.get('fallback')},
            'failure_stages':dict(Counter(row['diagnosis']['stage'] for row in rows.values() if 'diagnosis' in row)),
            'cost_usd':cost/1_000_000,'repriced_usd':repriced/1_000_000,
            'cost_per_attempt_usd':cost/1_000_000/len(attempts) if attempts else None,
            'cost_per_model_correct_projection_usd':cost/1_000_000/sum(row['order_correct'] is True for row in completed) if
            model!='deterministic' and any(row['order_correct'] is True for row in completed) else None,
            'cost_per_end_to_end_projection_usd':cost/1_000_000/len(passes) if passes else None,
            'fallback_cost_usd':sum(a['cost_microusd'] or 0 for r in rows.values() if r.get('fallback') for a in r['attempts'])/1_000_000,
            'retry_cost_usd':sum(a['cost_microusd'] or 0 for a in attempts if a['attempt']>1)/1_000_000,
            'mean_tokens':{key:round(mean(a[key] for a in priced if a[key] is not None),2)
                           if any(a[key] is not None for a in priced) else None for key in tokens},
            'attempts_with_cached_tokens':sum(bool(a['cached_tokens']) for a in attempts),
            'app_cache_hits':sum(bool(row['cache_hit']) for row in rows.values()),
            'unpriced_attempts':sum(a['cost_microusd'] is None for a in attempts),
            'median_ms':median(row['e2e_ms'] for row in rows.values()),
        }
    (target/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    main()
