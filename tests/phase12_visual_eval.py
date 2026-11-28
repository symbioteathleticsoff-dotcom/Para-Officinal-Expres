"""Diagnostic comparison on existing pilot observations, with no promoted facts."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path

from catalogue import Search
from visual_catalogue import indexed_colors, open_store, photo_index

PARTS = {'packaging':'packaging_colors','label':'label_region_colors','cap':'cap_region_colors','type':'silhouette'}
out = Path('output/phase12')
index = Search.load()
photos = photo_index(index)
reviewed = indexed_colors(photos)
counts = Counter()
with closing(open_store()) as db, (out/'visual-attribute-probes.jsonl').open('w') as stream:
    for sku,observations in sorted(reviewed.items()):
        row = db.execute("""SELECT a.evidence FROM photos p JOIN analyses a USING(source_hash)
              WHERE p.sku=? AND p.digest=? AND a.method='phase11-regions-v2'""",(sku,photos[sku])).fetchone()
        for part,value in sorted(observations):
            evidence = json.loads(row[0]) if row else {}
            field = evidence.get(PARTS.get(part),[])
            proposed = (field.get('possible_types',[]) if isinstance(field,dict)
                        else [entry['color'] for entry in field])
            counts['reviewed_observations'] += 1
            counts[part+'_observations'] += 1
            counts['covered'] += bool(proposed)
            counts['present_anywhere'] += value in proposed
            counts['rank_one'] += bool(proposed and value==proposed[0])
            print(json.dumps({'sku':sku,'part':part,'reviewed':value,'proposed':proposed,
                              'method':'phase11-regions-v2','promoted':False}),file=stream)
print(json.dumps(counts,indent=2))
