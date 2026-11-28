"""Build a versioned oracle while preserving the supplied fixture byte-for-byte."""
import hashlib
import json
from pathlib import Path
import re

from catalogue import connect
from language_qa import FIXTURES, SKU, read, split_oracle

def build(source=FIXTURES):
    with connect() as db:
        catalogue = {row['sku']: dict(row) for row in db.execute('SELECT sku,name,visible FROM products')}
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    for fixture in read(source):
        items, directives, issues = [], [], []
        for clause in split_oracle(fixture['expected']):
            match = SKU.fullmatch(clause)
            if match:
                quantity = None if match[2] == '?' else int(match[2])
                items.append({'sku':match[1], 'quantity':quantity,
                              'state':'absent' if quantity == 0 else 'quantity_required' if quantity is None else 'requested'})
            elif clause:
                kind = re.match(r'[A-Z][A-Z_0-9]*', clause)
                directive = {'kind':kind[0] if kind else 'REVIEW',
                             'source':clause,'catalogue_references':re.findall(r'\bSKU (\d+)',clause)}
                if directive['kind'] == 'AMB' and len(directive['catalogue_references']) > 1:
                    directive['acceptable_candidates'] = sorted(set(directive['catalogue_references']))
                directives.append(directive)
        for item in items:
            product = catalogue.get(item['sku'])
            item['catalogue_name'] = product['name'] if product else None
        mentioned = {item['sku'] for item in items} | {sku for d in directives for sku in d['catalogue_references']}
        unavailable = sorted(sku for sku in mentioned if sku not in catalogue or not catalogue[sku]['visible'])
        if unavailable:
            issues.append({'code':'unavailable_expected_sku','skus':unavailable})
        if 'expected_items' in fixture:
            textual = [(item['sku'],item['quantity']) for item in items]
            legacy = [(item['sku'],item['quantity']) for item in fixture['expected_items']]
            mismatches = [{'line':i+1,'old':old,'new':new,
                           'old_catalogue_name':catalogue.get(old[0],{}).get('name'),
                           'new_catalogue_name':catalogue.get(new[0],{}).get('name')}
                          for i,(old,new) in enumerate(zip(legacy,textual)) if old != new]
            if mismatches or len(textual) != len(legacy):
                issues.append({'code':'structured_text_conflict','mismatches':mismatches,
                               'old_length':len(legacy),'new_length':len(textual)})
        yield {'schema_version':2,'source_sha256':digest,'id':fixture['id'],'split':fixture['split'],
               'group':fixture['group'],'input':fixture['input'],'items':items,'directives':directives,
               'issues':issues,'requires_semantic_review':bool(directives or unavailable)}

if __name__ == '__main__':
    target = FIXTURES.with_name('natural-language-oracle-v2.jsonl')
    rows = list(build())
    target.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))
    from collections import Counter
    print(len(rows),Counter(issue['code'] for row in rows for issue in row['issues']),
          'semantic review',sum(row['requires_semantic_review'] for row in rows))
