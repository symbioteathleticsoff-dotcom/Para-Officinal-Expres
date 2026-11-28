"""Run the pilot shortlist against the existing local media and catalogue."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from catalogue import Search
from conversation import turn
from visual_catalogue import photo_index,indexed_colors


CASES = (
    ('CeraVe khder','108393','label','green'),
    ('CeraVe zreq lkbir','108392','cap','blue'),
    ('Bioderma bouchon rose','228','cap','pink'),
    ('Eucerin li fih pompe','106057','type','pump'),
    ('La Roche-Posay li b orange','108701','label','orange'),
    ('ISDIN stick','114907','type','stick'),
    ('Vichy lbyed','114955','packaging','white'),
    ('Je voudrais 3 CeraVe vert','108393','label','green'),
    ('3tini 5 Bioderma bouchon rose','228','cap','pink'),
    ('عطيني ٣ ديال CeraVe أخضر','108393','label','green'),
)

if __name__=='__main__':
    index = Search.load()
    index.visual_photos = photo_index(index)
    index.visual_colors = indexed_colors(index.visual_photos)
    samples = []
    with Path('output/phase11/visual-requests.jsonl').open('w') as output:
        for text,expected,part,value in CASES:
            state = {'cart':{}}
            started = perf_counter()
            _,reply,event = turn(index,state,text)
            samples.append((perf_counter()-started)*1000)
            row, = state['intentions']
            assert len(row['skus'])>1 and row['review_required'] and not state['cart']
            assert (part,value) in index.visual_colors[expected] and expected in row['skus']
            print(json.dumps({'input':text,'quantity':row['quantity'],'candidate_set_size':row['total'],
                              'displayed':row['skus'],'photos':sum(sku in index.visual_photos for sku in row['skus']),
                              'reviewed_reference':expected,'candidate_rank':row['skus'].index(expected)+1,
                              'reply':reply,'external_ai_calls':0},ensure_ascii=False),file=output)
    print(json.dumps({'cases':len(samples),'p50_ms':round(median(samples),2),
                      'local_photo_coverage':len(index.visual_photos),'external_ai_calls':0},indent=2))
