"""Author transfer controls from catalogue identity and explicit source spans."""
import json
from pathlib import Path
from random import Random
import re

from catalogue import Search

OUT = Path(__file__).parent/'fixtures/engine-v2-transfer.jsonl'
MANUAL = [
    ('french','Merci de préparer 2 cystiphane biorga lotion anti chute 125 ml, et 7 savon novobac (comed).',
     [('cystiphane biorga lotion anti chute 125 ml','630','2',2,2),
      ('savon novobac (comed)','2102','7',7,7)]),
    ('darija','Salam 3tini jouj huile lavante 1L uriage w tlata seringue insuline BD 1 ml',
     [('huile lavante 1L uriage','113651','jouj',2,2),('seringue insuline BD 1 ml','4581','tlata',3,3)]),
    ('darija','عطيني ٤ savon novobac (comed)؛ ٣ seringue insuline BD 1 ml',
     [('savon novobac (comed)','2102','٤',4,4),('seringue insuline BD 1 ml','4581','٣',3,3)]),
    ('mixed','Bghit 5 minoxidil 2% 60 ml minoxipharm solution spray ; merci de préparer 2 savon novobac (comed)',
     [('minoxidil 2% 60 ml minoxipharm solution spray','115315','5',5,5),
      ('savon novobac (comed)','2102','2',2,2)]),
    ('mixed','3tini 4 huile lavante 1L uriage\n8 savon novobac (comed)\nhuile lavante 1L uriage dir ghi deux',
     [('huile lavante 1L uriage','113651','4',4,2),('savon novobac (comed)','2102','8',8,8)]),
    ('french','3 de chaque : cystiphane biorga lotion anti chute 125 ml ; seringue insuline BD 1 ml',
     [('cystiphane biorga lotion anti chute 125 ml','630','3',3,3),('seringue insuline BD 1 ml','4581','3',3,3)]),
    ('french','9 sediplast perfore 1m x 10 cm blanc ; 4 huile lavante 1L uriage',
     [('sediplast perfore 1m x 10 cm blanc','0453','9',9,9),('huile lavante 1L uriage','113651','4',4,4)]),
    ('french','seringue insuline BD 1 ml : 15\nsavon novobac (comed) : 7',
     [('seringue insuline BD 1 ml','4581','15',15,15),('savon novobac (comed)','2102','7',7,7)]),
]


def build():
    index = Search.load()
    pool = [(sku,product['name'].lower()) for sku,product in sorted(index.products.items())
            if len(product['name'].split())>=4 and 15<=len(product['name'])<=80 and
            not product['duplicate'] and not re.search(r'[,:;\n]|\b(?:promo|offert|supp|test)\b',product['name'],re.I)]
    rng = Random(120701)
    records = list(MANUAL)
    for size,language in [(20,'french'),(20,'mixed'),(50,'french'),(100,'darija')]:
        chosen = rng.sample(pool,size)
        counts = [rng.randint(2,17) for _ in chosen]
        digits = str.maketrans('0123456789','٠١٢٣٤٥٦٧٨٩')
        amounts = [str(n).translate(digits) if language=='darija' else str(n) for n in counts]
        if language=='mixed':
            inputs = [f'{amount} {name}' for (_,name),amount in zip(chosen,amounts)]
            text = '\n'.join(' w '.join(inputs[i:i+2]) for i in range(0,size,2))
        else:
            text = '\n'.join(f'{name} : {amount}' for (_,name),amount in zip(chosen,amounts))
        intents = [(name,sku,value,n,n) for (sku,name),value,n in zip(chosen,amounts,counts)]
        records.append((language,text,intents))
    for number,(language,text,answers) in enumerate(records,1):
        expected = []
        cursor = 0
        for expression,sku,word,initial,final in answers:
            begin = text.index(expression,cursor)
            end = begin+len(expression)
            before = list(re.finditer(r'(?<!\w)'+re.escape(word)+r'(?!\w)',text[cursor:begin]))
            after = re.match(r'\s*:\s*('+re.escape(word)+r')(?!\w)',text[end:])
            start = cursor+before[-1].start() if before else None
            if after:
                start = end+after.start(1)
            if start is None and 'de chaque' in text:
                start = 0
            assert start is not None
            cursor = max(end,start+len(word))
            expected.append({'expression':expression,'skus':[sku],'quantity':final,'clarify':False,
                             'product_span':[begin,end],'quantity_span':[start,start+len(word)],
                             'initial_quantity':initial,'edited':initial!=final})
        yield {'id':f'transfer-{number:02}','customer_language':language,
               'difficulty':'ordinary' if all(row['initial_quantity']==row['quantity'] for row in expected) else 'complex',
               'category':language,'reference_count':len(expected),'input':text,'expected':expected,
               'provenance':'synthetic_source_span_annotations','employee_verified':False}


if __name__=='__main__':
    rows = list(build())
    with OUT.open('x') as stream:
        for row in rows:
            print(json.dumps(row,ensure_ascii=False),file=stream)
