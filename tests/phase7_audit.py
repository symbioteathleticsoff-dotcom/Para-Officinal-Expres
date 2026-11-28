"""Offline audit of paid outcomes and every missing development SKU."""
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path

from catalogue import ROOT, Search, connect, normalize
from interpretation_provider import ProviderConfig, route_interpretation
from order_language import numeric_roles
from phase4_benchmark import FIXTURE, evaluate, read
from phase6_replay import ReplayProvider

def save(name, rows):
    (ROOT/'output/phase7'/name).write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))

def main():
    root = ROOT/'output/phase7'
    fixtures = {row['id']:row for row in read(FIXTURE)}
    oracle = {row['id']:row for row in read(ROOT/'tests/fixtures/natural-language-oracle-v2.jsonl')}
    prior = read(root/'before.jsonl')
    after = {row['id']:row for row in read(root/'after.jsonl')}
    index = Search.load()
    misses = []
    for row in prior:
        fixture = oracle[row['id']]
        for sku in row['missing_skus']:
            projections = []
            for line in row['observation']['payload']['lines']:
                query = index.product_query(line['query'])
                ranked = index.find(query,limit=len(index.products),allow_sku=False)['items']
                rank = next((i for i,item in enumerate(ranked,1) if item['sku']==sku),None)
                projections.append({'intention':line['query'],'normalized':normalize(query),
                                    'explicit_attributes':numeric_roles(query),'quantity':line['quantity'],
                                    'pending':line['pending'],'candidates':line['items'],
                                    'current_index_rank':rank})
            recovered = sku not in after[row['id']]['missing_skus']
            reason = ('recovered_in_phase7' if recovered else
                      'current_index_returns_outside_original_candidates' if any(p['current_index_rank'] for p in projections)
                      else 'oracle_semantic_review' if fixture['requires_semantic_review']
                      else 'absent_from_retrieval_for_extracted_queries')
            proposals = {'recovered_in_phase7':'Inspect revised normalized query and retained dimensions.',
                         'current_index_returns_outside_original_candidates':'Review variant ranking and positional relevance.',
                         'oracle_semantic_review':'Resolve the expected product and scope with a catalogue reviewer.',
                         'absent_from_retrieval_for_extracted_queries':'Compare normalized tokens, explicit constraints and catalogue wording.'}
            misses.append({'id':row['id'],'customer':row['input'],'expected_item':next(
                          item for item in fixture['items'] if item['sku']==sku),
                          'human_verified':False,'oracle_has_unreviewed_directives':fixture['requires_semantic_review'],
                          'classification':reason,'proposed_improvement':proposals[reason],'lines':projections})
    save('retrieval-misses.jsonl',misses)
    live = read(ROOT/'output/phase6/live-20261126-153242.jsonl')
    summary = defaultdict(Counter)
    audit = []
    with closing(connect()) as db:
        for row in live:
            config = row['config']
            result = row['result']
            stats = summary[config]
            stats.update(attempts=len(row['attempts']),exact=int(row['end_to_end'][1]),
                         intent=int(row['end_to_end'][0]),fallback=int(result['route']!='ai'),
                         model_exact=int(bool(row['model_scores'] and row['model_scores'][1])),
                         microusd=sum(attempt['cost_microusd'] or 0 for attempt in row['attempts']))
            session = db.execute('SELECT model,effort,proposal FROM ai_sessions WHERE id=?',
                                 (result.get('ai_session_id'),)).fetchone()
            saved = json.loads(session['proposal']) if session and session['proposal'] else None
            case = fixtures.get(row['case'],oracle.get(row['case']))
            if row['case']=='P601':
                case = {'input':'Bghit 5 dyal dak gel CeraVe li khder, la dir ghi 3, w zid lia 7 lotion Cystiphane.'}
            replay = None
            if saved:
                replay = route_interpretation(index,case['input'],ProviderConfig(
                    'ai',session['model'],effort=session['effort'],schema_version=2 if config=='terra_schema' else 1),
                    ReplayProvider(saved,result['ai_session_id']))
            audit.append({'config':config,'case':row['case'],'original_case':case,'observed':row,
                          'saved_operations':saved['operations'] if saved else None,'replay':replay})
    save('live-audit.jsonl',audit)
    print(json.dumps({**summary,'miss_categories':Counter(row['classification'] for row in misses)},indent=2))

if __name__=='__main__':
    main()
