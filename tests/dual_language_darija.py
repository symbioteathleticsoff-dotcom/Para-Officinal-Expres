"""Offline Moroccan wording controls and post-diagnostic regression replay."""
from collections import Counter,defaultdict
import json

from catalogue import Search
from customer_accuracy import evaluate
from dual_language import DarijaDecoder, darija_interpret, eligible, grounded
from experimental_language import Decoder
from language_qa import read
from dual_language_eval import OUT,SRC,add_summary,known_cases,selection

# Distinct constructions authored separately from the 500-case regression set.
CONTROLS = [
    ('arabic-count','عطيني ٣ savon novobac (comed)؛ ٢ huile lavante 1L uriage',
     [('savon novobac (comed)','2102',3),('huile lavante 1L uriage','113651',2)]),
    ('regional-eight','Salam, temnya cystiphane biorga lotion anti chute 125 ml',
     [('cystiphane biorga lotion anti chute 125 ml','630',8)]),
    ('regional-ten','3tini 3echra seringue insuline BD 1 ml',
     [('seringue insuline BD 1 ml','4581',10)]),
    ('regional-set','4 huile lavante 1L uriage\n8 savon novobac (comed)\nhuile lavante 1L uriage khli fih jouj',
     [('huile lavante 1L uriage','113651',2),('savon novobac (comed)','2102',8)]),
    ('arabic-set','5 savon novobac (comed)\n7 seringue insuline BD 1 ml\nsavon novobac (comed) خلي فيه ثلاثة',
     [('savon novobac (comed)','2102',3),('seringue insuline BD 1 ml','4581',7)]),
    ('dimension-title','9 urgo tul ag 10 x 12',
     [('urgo tul ag 10 x 12','8589',9)]),
    ('mixed-product-title','Bghit tlata minoxidil 2% 60 ml minoxipharm solution spray w deux huile lavante 1L uriage',
     [('minoxidil 2% 60 ml minoxipharm solution spray','115315',3),
      ('huile lavante 1L uriage','113651',2)]),
    ('elliptical-volume','2 huile lavante 1L uriage\nw zid tlata men nafs no3 500 ml',
     [('huile lavante 1L uriage','113651',2),('nafs no3 500 ml','108336',3)]),
    ('contextual-variant','4 seringue insuline BD 1 ml\nbeddel liya b 0.5 ml, nafs lquantité',
     [('0.5 ml','4579',4)]),
]


def control_cases():
    for identifier,text,answers in CONTROLS:
        yield {'id':identifier,'input':text,'expected':[
            {'expression':description,'skus':[sku],'quantity':qty,'clarify':False}
            for description,sku,qty in answers]}


def main():
    index=Search.load()
    decoder=DarijaDecoder(index,'lattice')
    lattice=Decoder(index,'lattice')
    controls=[]
    for case in control_cases():
        engines={'v1':index.interpret(case['input']),'lattice':lattice.interpret(case['input']),
                 'darija':darija_interpret(decoder,case['input'])}
        controls.append({'id':case['id'],'input':case['input'],'expected':case['expected'],
                         'arms':{arm:{'metrics':evaluate(case,rows)[0],'lines':rows}
                                 for arm,rows in engines.items()}})
    (OUT/'darija-controls.json').write_text(json.dumps(controls,ensure_ascii=False,indent=2)+'\n')
    original=defaultdict(dict)
    for row in read(SRC/'customer-paired.jsonl'):
        if row['engine'] in ('v1','lattice'):
            original[row['id']][row['engine']]=row['lines']
    from dual_language import DIALECT_COUNT,DAR_SET,DIMENSION_END
    totals=defaultdict(Counter)
    coverage=defaultdict(Counter)
    cases,_=known_cases('customer')
    with (OUT/'darija-regression.jsonl').open('w') as detail:
        for case in cases:
            source=case['input']
            old=original[case['id']]['lattice']
            changed=bool(DIALECT_COUNT.search(source) or any(DAR_SET.fullmatch(line) or DIMENSION_END.search(line) for line in source.splitlines()))
            new=darija_interpret(decoder,source) if changed else old
            baseline=original[case['id']]['v1']
            expected_selections={(item['skus'][0],item['quantity']) for item in case['expected'] if not item['clarify']}
            stable=set(selection(baseline))
            for label,condition in [('lattice_all', lambda row: True),
                                    ('source_grounded',lambda row:grounded(source,row)),
                                    ('v1_agreement',lambda row:(row['items'][0]['sku'],row['quantity']) in stable)]:
                for row in old:
                    if eligible(row) and condition(row):
                        coverage[label]['selected']+=1
                        coverage[label]['supported_by_oracle']+=(row['items'][0]['sku'],row['quantity']) in expected_selections
            for arm,rows in [('lattice',old),('darija',new)]:
                metrics=evaluate(case,rows)[0]
                add_summary(totals[arm+':all'],metrics,rows)
                add_summary(totals[arm+':'+case['category']],metrics,rows)
                if case['reference_count']>=20:
                    add_summary(totals[arm+':long'],metrics,rows)
            if changed:
                print(json.dumps({'id':case['id'],'baseline':evaluate(case,old)[0],
                                  'experimental':evaluate(case,new)[0]},ensure_ascii=False),file=detail)
    (OUT/'darija-summary.json').write_text(json.dumps({'regression_totals':totals,
                                                       'coverage_precision':coverage},indent=2)+'\n')


if __name__=='__main__':
    main()
