"""Frozen Phase 6 diagnostic matrix. --live is required for any API call."""
import argparse
from dataclasses import replace
from datetime import datetime
import json
from time import sleep

from ai_usage import Ledger
from catalogue import ROOT, Search, connect, migrate
from interpretation_provider import OpenAIInterpreter, ProviderConfig, route_interpretation
from phase4_benchmark import FIXTURE, attempt_observations, evaluate, read

PREFIX = 'phase6-v1:'
CASES = ('F064','H020','H027','H030','M013','P601')
MATRIX = (
    ('terra_control','gpt-6.1-terra','low',False,1),
    ('terra_prompt','gpt-6.1-terra','low',True,1),
    ('terra_medium','gpt-6.1-terra','medium',True,1),
    ('terra_schema','gpt-6.1-terra','low',True,2),
    ('sol_prompt','gpt-6.2-sol','low',True,1),
)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    args = parser.parse_args()
    fixtures = {row['id']:row for row in read(FIXTURE)}
    source = next(row for row in read(ROOT/'tests/fixtures/natural-language-oracle-v2.jsonl') if row['id']=='M013')
    fixtures['M013'] = {**source,'state':'order'}
    fixtures['P601'] = {'id':'P601','state':'mixed_pending','input':
        'Bghit 5 dyal dak gel CeraVe li khder, la dir ghi 3, w zid lia 7 lotion Cystiphane.'}
    print(json.dumps({'cases':CASES,'matrix':MATRIX,'first_attempts':len(CASES)*len(MATRIX),
                      'retry_limit':0,'hard_attempt_cap':32,'admission_budget_usd':.5}))
    if not args.live:
        return
    try:
        config = ProviderConfig.from_environment()
    except ValueError as error:
        parser.error(str(error))
    if config.mode == 'deterministic':
        parser.error('Use EXPRESS_INTERPRETATION_MODE=ai in the terminal with an exported OPENAI_API_KEY')
    migrate()
    index, ledger = Search.load(), Ledger(experiment=(PREFIX,32,500000))
    ledger.limits = replace(ledger.limits,max_output_tokens=min(ledger.limits.max_output_tokens,1400))
    filename = ROOT/'output'/'phase6'/('live-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.jsonl')
    filename.parent.mkdir(parents=True,exist_ok=True)
    with filename.open('x') as stream:
        for arm,model,effort,prompt,schema in MATRIX:
            for identifier in CASES:
                case = fixtures[identifier]
                name = PREFIX+identifier
                selected = replace(config,mode='ai',model=model,effort=effort,retries=0,
                                   revised_prompt=prompt,schema_version=schema)
                result = route_interpretation(index,case['input'],selected,OpenAIInterpreter(selected,name,ledger))
                attempts = attempt_observations(result.get('ai_session_id'))
                if identifier=='P601':
                    lines = result['lines']
                    intent = len(lines)==2 and [row['quantity'] for row in lines]==[3,7]
                    exact = intent and not lines[0]['items'] and [p['sku'] for p in lines[1]['items']]==['630']
                    grades = (intent,exact)
                else:
                    grades = evaluate(case,result)
                genuine = result['route']=='ai'
                if genuine:
                    ledger.grade(result['ai_session_id'],int(grades[0]),int(grades[1]))
                stream.write(json.dumps({'config':arm,'case':identifier,'result':result,
                                         'model_scores':grades if genuine else None,'end_to_end':grades,
                                         'attempts':attempts},ensure_ascii=False)+'\n')
                stream.flush()
                print(arm,identifier,result['route'],grades,flush=True)
                if result.get('fallback')=='provider_limit' or any(
                    a['status'] in {'http_401','http_403','http_404'} for a in attempts
                ):
                    raise SystemExit('Stopped at admission or provider access limit. Partial results saved.')
                if not result.get('usage',{}).get('cache_hit'):
                    sleep(60/ledger.limits.requests_per_minute+.1)
    with connect() as db:
        spent = db.execute("""SELECT COUNT(*),SUM(a.cost_microusd),COUNT(*)-COUNT(a.cost_microusd)
             FROM ai_attempts a JOIN ai_sessions s ON s.id=a.session_id
             WHERE substr(s.scope,1,length(?))=?""",(PREFIX,PREFIX)).fetchone()
    print('Attempts, estimated micro-USD, unpriced:',tuple(spent),'Results:',filename)

if __name__=='__main__':
    main()
