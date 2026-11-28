"""Build a reproducible, unlabeled visual benchmark packet from Phase 12."""
from collections import Counter
from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from catalogue import Search
from visual_catalogue import open_store, photo_index

STRATA = {
    'CeraVe':r'\bcerave\b',
    'Bioderma ranges':r'\b(?:sensibio|atoderm|sebium|photoderm)\b',
    'La Roche-Posay ranges':r'\b(?:effaclar|anthelios|cicaplast|toleriane)\b',
    'Eucerin':r'\beucerin\b',
    'ISDIN':r'\bisdin\b',
    'Vichy':r'\bvichy\b',
    'medical and supplies':r'\b(?:seringue|aiguille|sonde|bande|compresse|masque)\b',
    'size-sensitive titles':r'\b(?:236|473|500|1000)ml\b',
    'shared photos pending review':'',
    'promotions or low-quality photos pending review':'',
}


def select(index,photos,held,limit=5):
    used = set()
    for stratum,pattern in STRATA.items():
        if pattern:
            population = [(sku,digest,'published') for sku,digest in photos.items()
                          if re.search(pattern,index.names[sku])]
        else:
            shared = stratum.startswith('shared')
            population = [(sku,digest,'held') for sku,digest,item in held
                          if bool(item.get('related'))==shared and item.get('previewable',True)]
        ordered = sorted(population,key=lambda entry:sha256(('/'.join(entry[:2])).encode()).digest())
        for sku,digest,status in [entry for entry in ordered if entry[0] not in used][:limit]:
            used.add(sku)
            yield stratum,sku,digest,status


if __name__=='__main__':
    index = Search.load()
    photos = photo_index(index)
    with closing(open_store()) as db:
        held = [(sku,digest,json.loads(item)) for sku,digest,item in db.execute(
            'SELECT sku,source_hash,item FROM phase12_image_queue') if sku in index.products]
    path = Path('output/phase12/visual-independent-review-template.csv')
    counts = Counter()
    with path.open('w',newline='',encoding='utf-8') as output:
        writer = csv.writer(output)
        writer.writerow(['stratum','sku','reference_name','digest','publication','packaging_colors',
                         'label_colors','cap_colors','packaging_type','visible_size','mapping_correct',
                         'evidence','reviewer'])
        for stratum,sku,digest,status in select(index,photos,held):
            counts[stratum] += 1
            writer.writerow([stratum,sku,index.products[sku]['name'],digest,status,*['']*8])
    print(json.dumps({'total':sum(counts.values()),'strata':counts,'reviews':0},indent=2))
