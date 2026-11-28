"""Replay saved proposals through Phase 6 without making provider requests."""
import json
from pathlib import Path
from time import perf_counter

from catalogue import ROOT, Search, connect
from interpretation_provider import ProviderConfig, route_interpretation
from phase4_benchmark import evaluate, read

class ReplayProvider:
    def __init__(self, saved, identifier):
        self.saved, self.session_id = saved, identifier

    def propose(self, _fragments):
        return self.saved['operations'], self.saved['usage']

def main():
    index = Search.load()
    source = read(ROOT/'output/phase5/case-matrix.jsonl')
    output = ROOT/'output/phase6'
    replay, baseline = [], []
    with connect() as db:
        for case in source:
            fixture = case['oracle']
            start = perf_counter()
            local = index.interpret(fixture['input'])
            baseline.append({'case':case['case'],'scores':evaluate(fixture,{'lines':local}),
                             'ms':(perf_counter()-start)*1000,'lines':local})
            for model, record in case['engines'].items():
                if model == 'deterministic':
                    continue
                row = db.execute('SELECT proposal FROM ai_sessions WHERE id=?',(record['session_id'],)).fetchone()
                if not row or not row[0]:
                    continue
                proposal = json.loads(row[0])
                result = route_interpretation(index,fixture['input'],ProviderConfig('ai',model),
                                              ReplayProvider(proposal, record['session_id']))
                replay.append({'case':case['case'],'model':model,'input':fixture['input'],'expected':fixture,
                               'operations':proposal['operations'],'old_route':record['route'],
                               'old_scores':record['end_to_end'],
                               'old_diagnostic':{k:v for k,v in record['diagnosis'].items() if k!='validated_operations'},
                               'new_scores':evaluate(fixture,result),'new_result':result})
    for file, rows in [('replayed-proposals.jsonl',replay),('deterministic-40.jsonl',baseline)]:
        (output/file).write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))
    print('local scores',*[sum(row['scores'][i] for row in baseline) for i in (0,1)])
    for model in sorted({row['model'] for row in replay}):
        rows = [row for row in replay if row['model']==model]
        print(model, len(rows),'old/new exact',
              sum(row['old_scores'][1] for row in rows),sum(row['new_scores'][1] for row in rows),
              'old/new quantity and intent',
              sum(row['old_scores'][0] for row in rows),sum(row['new_scores'][0] for row in rows),
              'old/new executed',sum(row['old_route']=='ai' for row in rows),
              sum(row['new_result']['route']=='ai' for row in rows))

if __name__ == '__main__':
    main()
