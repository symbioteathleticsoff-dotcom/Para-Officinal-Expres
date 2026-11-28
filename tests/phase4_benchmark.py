"""Controlled synthetic Phase 4 comparison. Use --live to incur API usage."""
import argparse
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
from statistics import median
from time import monotonic, sleep

from ai_usage import Ledger
from catalogue import ROOT, Search, connect, migrate
from interpretation_provider import OpenAIInterpreter, ProviderConfig, route_interpretation

FIXTURE = Path(__file__).with_name('fixtures') / 'phase4-40.jsonl'
MODELS = ('gpt-6.2-sol','gpt-6.1-terra','gpt-6-luna')

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def evaluate(fixture, payload):
    lines = payload['lines']
    if fixture['state'] == 'information':
        handled = bool(lines) and all(row['pending']=='information' for row in lines)
        return handled,handled
    if fixture['state'] == 'ambiguous':
        candidates = [row for row in lines if row['total'] > 1 and row['pending'] is None
                      and row['quantity'] == fixture['quantity']]
        exact = len(lines) == 1 and len(candidates) == 1
        return exact, exact and {item['sku'] for item in candidates[0]['items']} == set(fixture['candidates'])
    active = [row for row in lines if row['pending'] != 'cancelled']
    expected = sorted(item['quantity'] for item in fixture['items'])
    quantities = sorted(row['quantity'] for row in active if not row['pending'] and type(row['quantity']) is int)
    count_ok = quantities == expected and len(active) == len(expected)
    projected = {row['items'][0]['sku']:row['quantity'] for row in active
                 if not row['pending'] and row['total'] == 1 and len(row['items']) == 1}
    intact = (count_ok and len(projected) == len(active) and projected == {
        item['sku']:item['quantity'] for item in fixture['items']})
    return count_ok,intact

def attempt_observations(session_id):
    if not session_id:
        return []
    with closing(connect()) as db:
        return [dict(row) for row in db.execute('SELECT * FROM ai_attempts WHERE session_id=? ORDER BY attempt',(session_id,))]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    followup = parser.add_mutually_exclusive_group()
    followup.add_argument('--sol-medium-from',type=Path,help='Run at most ten genuine Sol-low misses')
    followup.add_argument('--astra-from',type=Path,help='Run at most five genuine advanced Sol-low misses')
    parser.add_argument('--output',type=Path,default=ROOT/'output'/'phase4'/'controlled-40.jsonl')
    args = parser.parse_args()
    if (args.sol_medium_from or args.astra_from) and not args.live:
        parser.error('Follow-ups require --live and an existing genuine low-effort result file')
    fixtures = read(FIXTURE)
    effort = 'medium' if args.sol_medium_from else 'low'
    models = MODELS if args.live else ('deterministic',)
    if args.sol_medium_from or args.astra_from:
        previous = read(args.sol_medium_from or args.astra_from)
        misses = {row['case'] for row in previous if row['model']=='gpt-6.2-sol'
                  and row['effort']=='low' and row['route']=='ai' and row['order_correct'] is False}
        fixtures = [fixture for fixture in fixtures if fixture['id'] in misses and
                    (not args.astra_from or fixture['group']=='HARD')][:5 if args.astra_from else 10]
        models = ('gpt-6.2-astra',) if args.astra_from else ('gpt-6.2-sol',)
        if not fixtures:
            parser.error('No qualifying genuine Sol-low misses')
    config = ProviderConfig.from_environment()
    if args.live and config.mode == 'deterministic':
        parser.error('Set EXPRESS_INTERPRETATION_MODE=ai and export OPENAI_API_KEY in this terminal')
    migrate()
    index,ledger = Search.load(),Ledger()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    if args.output.exists():
        parser.error('Choose a fresh output path. Existing results are preserved and identical requests are cached.')
    with args.output.open('x') as output:
        for model in models:
            rows = []
            for fixture in fixtures:
                started = monotonic()
                chosen = replace(config,model=model,mode='ai' if args.live else 'deterministic',effort=effort)
                provider = OpenAIInterpreter(chosen,'phase4-controlled-v1:'+fixture['id'],ledger)
                payload = route_interpretation(index,fixture['input'],chosen,provider)
                interpretation, order = evaluate(fixture,payload)
                session_id = payload.get('ai_session_id')
                genuine = args.live and payload['route']=='ai'
                if genuine and session_id:
                    ledger.grade(session_id,int(interpretation),int(order))
                attempts = attempt_observations(session_id)
                cached = payload.get('usage',{}).get('cache_hit',False)
                row = {'case':fixture['id'],'group':fixture['group'],'model':model,'effort':effort,
                       'route':payload['route'],'fallback':payload.get('fallback'),'diagnostic':payload.get('diagnostic'),
                       'session_id':session_id,
                       'interpretation_correct':interpretation if genuine or not args.live else None,
                       'order_correct':order if genuine or not args.live else None,
                       'e2e_ms':round((monotonic()-started)*1000,2),'cache_hit':cached,
                       'attempts':attempts,'lines':payload['lines']}
                output.write(json.dumps(row,ensure_ascii=False)+'\n')
                output.flush()
                rows.append(row)
                if args.live:
                    print(f'{model} {len(rows)}/{len(fixtures)} {fixture["id"]} {payload["route"]}',flush=True)
                if args.live and not cached:
                    if any(attempt['status'] in {'http_401','http_403','http_404'} for attempt in attempts):
                        raise SystemExit('Provider authentication or access failed. Partial results were preserved.')
                    if not attempts and payload.get('fallback'):
                        raise SystemExit('Request admission blocked. Check limits and preserved partial results.')
                    sleep(60/ledger.limits.requests_per_minute+.1)
            scored = [row for row in rows if row['order_correct'] is not None]
            billed = [attempt for row in rows if not row['cache_hit'] for attempt in row['attempts']]
            successful = sum(row['order_correct'] for row in scored)
            cost = sum(a['cost_microusd'] or 0 for a in billed)/1_000_000
            accounted = sum(attempt['cost_microusd'] or 0 for row in rows for attempt in row['attempts'])/1_000_000
            print(json.dumps({'model':model,'effort':effort,'evaluated':len(scored),'cases':len(rows),
                              'interpretation_passes':sum(row['interpretation_correct'] for row in scored),
                              'projected_order_passes':successful,
                              'median_ms':median(row['e2e_ms'] for row in rows),
                              'estimated_new_usd':cost,
                              'accounted_usd_per_correct_projection':accounted/successful if successful else None,
                              'unpriced_attempts':sum(a['cost_microusd'] is None for a in billed)}),flush=True)

if __name__ == '__main__':
    main()
