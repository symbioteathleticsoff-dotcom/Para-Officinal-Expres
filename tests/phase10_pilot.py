"""Plan a deterministic catalogue photo stratification and audit Phase 9 misses."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from catalogue import Search
from candidate_retrieval import Retrieval
from contextlib import closing

OUT = Path('output/phase10')
GROUPS = {
    'CeraVe':r'\bcerave\b','Bioderma range candidates':r'\b(?:bioderma|sensibio|atoderm|sebium)\b',
    'La Roche-Posay range candidates':r'\b(?:roche pos[ae]y|effaclar|lipikar|anthelios)\b',
    'Eucerin':r'\beucerin\b','ISDIN':r'\bisdin\b','Vichy':r'\bvichy\b',
    'haircare':r'\b(?:lotion|shampooing)\b','cleansers':r'\b(?:nettoyant|moussant)\b',
    'sunscreens':r'\b(?:solaire|spf\d+)\b','medical supplies':r'\b(?:seringue|sonde)\b',
    'promotional packs':r'\bp(?:romo|ack)\b', 'format variants':r'\b(?:236|473|500)ml\b',
}


if __name__=='__main__':
    index = Search.load()
    used = set()
    with (OUT/'visual-pilot-plan.jsonl').open('w') as output:
        for group,expression in GROUPS.items():
            chosen = sorted((sku for sku,name in index.names.items() if re.search(expression,name)
                             and sku not in used),key=lambda sku:sha256(sku.encode()).digest())[:12]
            for sku in chosen:
                used.add(sku)
                print(json.dumps({'stratum':group,'sku':sku,'catalogue_name':index.products[sku]['name'],
                                  'photo_validation':'awaiting_owner_media',
                                  'brand_review_required':group.endswith('range candidates')},ensure_ascii=False),file=output)
    large = next(row for row in map(json.loads,Path('tests/fixtures/natural-language-oracle-v2.jsonl')
                                   .read_text().splitlines()) if row['id']=='H098')
    text = '\n'.join(large['input'].splitlines()[1:101])
    result = index.interpret(text)
    missed = {row['expected']['sku']:row for row in map(json.loads,
                 Path('output/phase9/large-order-misses.jsonl').read_text().splitlines()) if not row['now_displayed']}
    counts = Counter(pilot_size=len(used))
    with closing(Retrieval(index)) as retrieval, (OUT/'large-order-audit.jsonl').open('w') as output:
        for line,expected in zip(result,large['items']):
            sku = expected['sku']
            counts['lines'] += 1
            counts['units'] += line['quantity']
            counts['exact_quantity'] += line['quantity']==expected['quantity']
            found = next((i for i,p in enumerate(line['items'],1) if p['sku']==sku),None)
            counts['displayed'] += bool(found)
            if sku in missed:
                counts['newly_recovered'] += bool(found)
                groups = retrieval.retrieve(line['query'])
                details = {label:next((i for i,p in enumerate(groups[label],1) if
                                      (p['sku'] if isinstance(p,dict) else p)==sku),None)
                           for label in ('lexical','bm25','eligible','unknown','contradictory')}
                print(json.dumps({'input':line['original'],'parsed':line,'expected':expected,
                                  'phase9':missed[sku], 'displayed_rank':found,'ranks':details,
                                  'classification':'review_only_notation_recovery' if found else
                                  'retrieval_or_title_vocabulary' if details['eligible'] else
                                  'metadata_constraint_or_ambiguity'},ensure_ascii=False),file=output)
    print(json.dumps(counts,indent=2))
