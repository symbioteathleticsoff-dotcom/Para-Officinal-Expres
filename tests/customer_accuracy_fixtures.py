"""Author synthetic customer requests from the catalogue without consulting retrieval."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import re

from catalogue import Search

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT/'fixtures'/'customer-orders-v1.jsonl'
SIZES = [1]*44 + [3]*24 + [5]*15 + [10]*8 + [20]*5 + [50]*2 + [100]*2
BRANDS = ('cerave','bioderma','eucerin','uriage','vichy','isdin','avene','ducray','mustela',
          'nuxe','svr','filorga','embryolisse','rogé cavaillès','la roche-posay',' topicrem',
          'klorane','phyto','neutrogena','novobac','cystiphane','acm','noreva','dermagor',
          'ladrôme','vitry','gilbert','mavala','dentifrice','seringue','urgo','hartmann')
FRENCH = {1:'un',2:'deux',3:'trois',4:'quatre',5:'cinq',6:'six',7:'sept',8:'huit',9:'neuf',10:'dix'}
DARIJA = {1:'wahed',2:'jouj',3:'tlata',4:'reb3a',5:'khamsa',6:'setta',7:'seb3a',8:'temnya',9:'tes3a',10:'3echra'}
ARABIC = str.maketrans('0123456789','٠١٢٣٤٥٦٧٨٩')


def names(index):
    active = []
    for sku, row in sorted(index.products.items()):
        original = row['name'].strip()
        name = re.sub(r'\s+', ' ', original.lower())
        if not (3 <= len(name.split()) <= 13 and len(name) <= 105 and
                any(brand in name for brand in BRANDS) and
                not re.search(r'[,;\n]|\b(?:promo|test|supp|gratuit|offert)\b',name) and
                not row['duplicate']):
            continue
        expression = re.sub(r'\s+(?:png|anc\.?|nv\.?)$', '', name)
        if not any(len(word)>3 and word.isalpha() for word in expression.split()):
            continue
        active.append((sku,expression))
    by_expression = defaultdict(list)
    for sku, caption in active:
        by_expression[caption].append(sku)
    return [(sku,caption) for sku,caption in active if len(by_expression[caption]) == 1]


def ambiguous_names(index):
    groups = defaultdict(list)
    for sku,row in sorted(index.products.items()):
        title = ' '.join(row['name'].lower().split())
        match = re.fullmatch(r'(.+?)\s+(\d+)\s*ml(?:\s+png)?',title)
        if match and len(match[1].split())>=3 and any(brand in title for brand in BRANDS):
            groups[match[1]].append((sku,int(match[2])))
    return [(name,[sku for sku,_ in items]) for name,items in groups.items()
            if 2 <= len(items) <= 6 and len({ml for _,ml in items}) >= 2]


def count_word(quantity, language, mode):
    if mode % 5 == 0 and language=='darija':
        return str(quantity).translate(ARABIC)
    if mode % 3 == 0:
        return (DARIJA if language=='darija' else FRENCH).get(quantity,str(quantity))
    return str(quantity)


def wording(name, language, mode):
    if mode % 5 == 0:
        name = re.sub(r'(\d+)\s+ml\b',r'\1ml',name)
    if mode % 7 == 0:
        name = re.sub(r'\bsavon\b','sabon',name) if language != 'french' else name
        name = name.replace('la roche-posay','la roche posay').replace('cera ve','cerave')
    if mode % 11 == 0:
        name = re.sub(r'\b(?:moussant|hydratant|nettoyant)\b',
                      lambda matched:matched[0][:-1],name,count=1)
    return name


def phrase(name, quantity, language, mode):
    q = count_word(quantity,language,mode)
    if mode % 6 == 1:
        return f'{name} : {q}'
    if mode % 6 == 2:
        unit = 'pièces de' if language=='french' else 'dyal'
        return f'{q} {unit} {name}'
    return f'{q} {name}'


def generate(index):
    rng = Random(691013)
    catalogue = names(index)
    ambiguous = ambiguous_names(index)
    assert len(catalogue)>600 and len(ambiguous)>=20
    used = set()
    for category in ('french','darija','mixed','complex','difficult'):
        for ordinal,size in enumerate(SIZES,1):
            products = rng.sample(catalogue,size)
            spoken = category if category in ('french','darija') else ('darija' if ordinal%2 else 'french')
            reference_dict = dict(products)
            quantities = [rng.randint(1,16) for _ in products]
            captions, intents, parts = [], [], []
            for position,((sku,description),quantity) in enumerate(zip(products,quantities)):
                style = spoken if category in ('french','darija') or position%2 == 0 else (
                    'french' if spoken=='darija' else 'darija')
                caption = wording(description,style,ordinal+position)
                captions.append(caption)
                intents.append({'expression':caption,'skus':[sku],'quantity':quantity,
                                'clarify':False,'expected_name':index.products[sku]['name']})
                parts.append(phrase(caption,quantity,style,ordinal+position))
            intro = {'french':('Bonjour, je voudrais ','Il me faut ','Merci de préparer ',''),
                     'darija':('Salam bghit ','3tini ','بغيت ',''),
                     'mixed':('Salam, je voudrais ','Bghit commander ','Bonjour, 3tini ','Salam, il me faut '),
                     'complex':('Je voudrais ','Bghit ','3tini ',''),
                     'difficult':('Je voudrais ','Bghit ','Merci de préparer ','')}[category][ordinal%4]
            if category=='difficult':
                pos=0
                if ordinal%3==0:
                    description,possible = ambiguous[(ordinal//3)%len(ambiguous)]
                    assert all(sku in index.products for sku in possible)
                    if any(sku in reference_dict for sku in possible):
                        # Keep the ambiguity independent of the other order lines.
                        description,possible = next((name,skus) for name,skus in ambiguous
                                                    if not reference_dict.keys() & set(skus))
                    parts[pos] = f'{quantities[pos]} {description}'
                    intents[pos].update(expression=description,skus=possible,clarify=True,expected_name=None)
                elif ordinal%3==1:
                    caption = re.sub(r'\b([a-z]{5,})\b',lambda m:m[1][:2]+m[1][3:],captions[pos],count=1)
                    parts[pos] = f'{quantities[pos]} {caption}'
                    intents[pos]['expression'] = caption
                else:
                    parts[pos] = ('environ cinq ' if spoken=='french' else 'entre 4 et 6 ')+captions[pos]
                    intents[pos].update(quantity=None,clarify=True)
            if size >= 10:
                separator = '\n'
            else:
                separator = ('\n',', ',' et ' if spoken=='french' else ' w ','; ')[ordinal%4]
            text = intro + separator.join(parts)
            if category=='complex':
                pos = ordinal%size
                label = captions[pos]
                if ordinal%4==0:
                    replacement = 2 + ordinal%11
                    text += f'\n{label} finalement {replacement}'
                    intents[pos]['quantity'] = replacement
                elif ordinal%4==1:
                    text += f'\n{label} dir ghi 4'
                    intents[pos]['quantity'] = 4
                elif ordinal%4==2:
                    text += f'\n{label} zid 2'
                    intents[pos]['quantity'] += 2
                else:
                    text += f'\n{label} mets 6'
                    intents[pos]['quantity'] = 6
                if size >= 3 and ordinal%5==0:
                    other = (pos+1)%size
                    text += f'\n{captions[other]} dir ghi 2'
                    intents[other]['quantity'] = 2
            text = text.strip()
            assert text not in used
            used.add(text)
            yield {'id':f'{category}-{ordinal:03}','category':category,
                   'difficulty':'complex' if category=='complex' else 'difficult' if category=='difficult' else 'ordinary',
                   'customer_language':'mixed' if category=='complex' and spoken=='darija' else spoken if category in ('complex','difficult') else category,
                   'provenance':'synthetic_catalogue_derived','employee_verified':False,
                   'reference_count':size,'input':text,'expected':intents}


if __name__ == '__main__':
    if OUTPUT.exists() and OUTPUT.stat().st_size:
        raise FileExistsError('The independent baseline is already frozen')
    with OUTPUT.open('w') as stream:
        for case in generate(Search.load()):
            print(json.dumps(case,ensure_ascii=False),file=stream)
    print(sha256(OUTPUT.read_bytes()).hexdigest(),OUTPUT)
