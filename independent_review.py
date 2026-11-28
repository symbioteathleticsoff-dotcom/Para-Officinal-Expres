"""Validate and freeze employee-reviewed benchmark records outside active learning."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from catalogue import Search
from order_language import redact

FIELDS = ('case_id','anonymized_request','sku','quantity','outcome','clarification',
          'reviewer','evidence')


def freeze(path,index):
    cases = {}
    with path.open(newline='',encoding='utf-8-sig') as stream:
        rows = csv.DictReader(stream)
        if tuple(rows.fieldnames or ())!=FIELDS:
            raise ValueError('Use the independent benchmark template columns')
        for row in rows:
            case_id,text,sku,quantity,outcome,clarification,reviewer,evidence = [row[key].strip() for key in FIELDS]
            if (not re.fullmatch(r'IND-[0-9]{3,6}',case_id) or not text or redact(text)!=text
                    or re.search(r'\b\S+@\S+\.',text) or not reviewer or not evidence
                    or outcome not in {'order','ambiguous','information','unavailable'}
                    or clarification not in {'yes','no'}):
                raise ValueError('Invalid, incomplete or potentially identifying review row: '+case_id)
            if outcome=='order' and (sku not in index.products or not quantity.isdecimal()
                                      or not 1<=int(quantity)<=9999):
                raise ValueError('Invalid exact SKU or quantity: '+case_id)
            if outcome!='order' and (sku or quantity):
                raise ValueError('Non-order rows require empty SKU and quantity: '+case_id)
            metadata = {'id':case_id,'input':text,'outcome':outcome,'clarification':clarification,
                        'reviewer':reviewer,'evidence':evidence}
            case = cases.setdefault(case_id,{**metadata,'items':[]})
            if any(case[key]!=value for key,value in metadata.items()):
                raise ValueError('Conflicting scenario metadata: '+case_id)
            if sku:
                if any(item['sku']==sku for item in case['items']):
                    raise ValueError('Group duplicate SKU quantities before review: '+case_id)
                case['items'].append({'sku':sku,'quantity':int(quantity)})
    return list(cases.values())


def evaluate_case(case,index):
    """Score a sealed case without passing reviewer labels into interpretation."""
    lines = index.interpret(case['input'])
    selected = {}
    for row in lines:
        if (row['pending'] or row.get('review_required') or row['total']!=1
                or len(row['items'])!=1 or type(row['quantity']) is not int
                or not 1<=row['quantity']<=9999):
            continue
        sku = row['items'][0]['sku']
        selected[sku] = selected.get(sku,0) + row['quantity']
    targets = {item['sku']:item['quantity'] for item in case['items']}
    candidates = {product['sku'] for row in lines for product in row['items']}
    active = [row for row in lines if row['pending']!='cancelled']
    strict = (case['outcome']=='order' and case['clarification']=='no'
              and selected==targets and bool(targets) and all(
                  not row['pending'] and not row.get('review_required') and row['total']==1
                  and len(row['items'])==1 and row['items'][0]['sku'] in targets
                  and type(row['quantity']) is int and 1<=row['quantity']<=9999 for row in active))
    if case['outcome']=='information':
        strict = bool(active) and not selected and all(row['pending']=='information' for row in active)
    return {'id':case['id'],'strict':strict,'expected_candidates':len(targets),
            'retrieved_expected_candidates':len(targets.keys() & candidates),
            'clarification_expected':case['clarification']=='yes',
            'clarification_observed':any(row['total']>1 or row.get('review_required')
                or (row.get('intention_kind')=='product' and (row['pending'] or not row['items']
                    or row['quantity'] is None)) for row in active),
            'wrong_selections':sum(targets.get(sku)!=quantity for sku,quantity in selected.items())}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--evaluate',action='store_true')
    parser.add_argument('--sha256',help='Expected digest of the sealed evaluation dataset')
    args = parser.parse_args()
    index = Search.load()
    if args.evaluate:
        raw = args.source.read_bytes()
        if not args.sha256 or sha256(raw).hexdigest() != args.sha256:
            parser.error('The sealed evaluation dataset must match its recorded SHA-256')
        items = [json.loads(line) for line in raw.splitlines()]
    else:
        items = freeze(args.source,index)
    if len(items)<50:
        parser.error('Collect at least 50 independently reviewed requests')
    if args.evaluate:
        items = [evaluate_case(case,index) for case in items]
    payload = ''.join(json.dumps(case,ensure_ascii=False)+'\n' for case in items).encode()
    args.destination.parent.mkdir(parents=True,exist_ok=True)
    with args.destination.open('xb') as stream:
        stream.write(payload)
    print(json.dumps({'cases':len(items),'sha256':sha256(payload).hexdigest()}))
