"""Offline WooCommerce metadata and reviewed local photograph associations."""
from collections import Counter
from contextlib import closing
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from catalogue import ROOT, Search, normalize, SOURCE_BRANDS
from order_language import fold
from catalogue_image_formats import open_raster

DIRECTORY = ROOT / 'data' / 'imports' / 'phase10'
STORE = ROOT / 'data' / 'phase10-visual.sqlite3'
OBJECTS = ROOT / 'data' / 'phase10-images'
MAX_BYTES = 12 * 1024 * 1024
DIGEST = re.compile(r'[0-9a-f]{64}')
COLORS = {
    'green':'khder lkhdar akhdar khdar vert verte أخضر خضر',
    'blue':'zreq zra9 bleu bleue أزرق زرق',
    'red':'hmer 7mer rouge أحمر حمر',
    'white':'byed lbyed blanc blanche أبيض بيض',
    'black':'k7el noir noire أسود كحل',
    'yellow':'sfer jaune أصفر صفر',
    'pink':'rose وردي',
    'orange':'orange برتقالي',
}
COLOR_WORDS = {fold(word): color for color, words in COLORS.items() for word in words.split()}
TOKEN = re.compile(r'(?<!\w)[^\W_]+(?!\w)')
SCHEMA = """
CREATE TABLE IF NOT EXISTS exports (
    sha TEXT PRIMARY KEY, filename TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS enrichment (
    sha TEXT NOT NULL REFERENCES exports(sha), source_line INTEGER NOT NULL,
    sku TEXT NOT NULL, catalogue_name TEXT NOT NULL, evidence TEXT NOT NULL,
    PRIMARY KEY(sha, source_line)
);
CREATE TABLE IF NOT EXISTS photos (
    sku TEXT NOT NULL, title_hash TEXT NOT NULL, digest TEXT NOT NULL, source_hash TEXT NOT NULL,
    source TEXT NOT NULL, reviewer TEXT NOT NULL, verification TEXT NOT NULL,
    width INTEGER NOT NULL, height INTEGER NOT NULL, verified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(sku, title_hash, digest)
);
CREATE TABLE IF NOT EXISTS photo_revocations (
    sku TEXT NOT NULL, digest TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(sku,digest)
);
CREATE TABLE IF NOT EXISTS analyses (
    source_hash TEXT NOT NULL, method TEXT NOT NULL, evidence TEXT NOT NULL,
    verification TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(source_hash, method)
);
"""


def open_store(path=STORE):
    db = sqlite3.connect(path)
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    return db


def image_refs(row):
    values = ','.join(row.get(key,'') or '' for key in ('Images','Featured image','Gallery images'))
    return list(dict.fromkeys(value.strip() for value in values.split(',') if value.strip()))


def title_hash(name):
    return sha256(name.encode()).hexdigest()


def inspect_export(source, index, db=None):
    counts = Counter(active_catalogue=len(index.products))
    if not source.is_file():
        return {'status':'missing_export','source':str(source),**counts}
    with source.open(newline='', encoding='utf-8-sig') as stream:
        rows = csv.DictReader(stream, strict=True)
        if not rows.fieldnames or 'SKU' not in rows.fieldnames or len(rows.fieldnames)!=len(set(rows.fieldnames)):
            raise ValueError('Expected one exact SKU column and distinct column names')
        counts['exported'] = 0
        material = list(rows)
    counts['exported'] = len(material)
    skus = Counter(row.get('SKU') or '' for row in material)
    names = Counter(row.get('Name') for row in material if row.get('Name'))
    counts['duplicate_name_groups'] = sum(count>1 for count in names.values())
    counts['duplicate_sku_groups'] = sum(count>1 for sku,count in skus.items() if sku)
    checksum = sha256(source.read_bytes()).hexdigest()
    columns = [field for field in rows.fieldnames if field in {
        'ID','Type','Name','Published','Parent','Categories','Tags','Brands','Brand',
        'Short description','Description','GTIN, UPC, EAN, or ISBN'
    } or re.fullmatch(r'Attribute \d+ (?:name|value\(s\))', field)]
    if db is not None:
        db.execute('INSERT OR IGNORE INTO exports VALUES (?,?)',(checksum,source.name))
    linked = set()
    mappings = {}
    for number, row in enumerate(material,2):
        sku = row.get('SKU') or ''
        images = image_refs(row)
        counts['rows_with_images'] += bool(images)
        counts['rows_without_images'] += not images
        counts['rows_with_multiple_images'] += len(images)>1
        counts['rows_with_descriptions'] += bool(row.get('Description') or row.get('Short description'))
        counts['rows_with_attributes'] += any(row.get(key) for key in columns if 'value(s)' in key)
        if not sku or sku not in index.products or skus[sku]!=1 or None in row:
            counts['unmatched_or_ambiguous_image_rows'] += bool(images)
            counts['unmatched_or_ambiguous_rows'] += 1
            continue
        linked.add(sku)
        name = index.products[sku]['name']
        conflict = bool(row.get('Name') and normalize(row['Name']) != normalize(name))
        counts['name_conflicts'] += conflict
        counts['variant_image_rows'] += bool(images and (row.get('Parent') or row.get('Type')=='variation'))
        counts['linked_image_rows'] += bool(images)
        for image in images:
            mappings.setdefault(image,set()).add(sku)
        payload = {key:row[key] for key in columns if row.get(key)}
        payload.update(image_references=images,name_conflict=conflict,verified=False)
        if db is not None:
            db.execute('INSERT OR REPLACE INTO enrichment VALUES (?,?,?,?,?)',
                       (checksum,number,sku,name,json.dumps(payload,ensure_ascii=False)))
    counts['shared_image_references'] = sum(len(skus)>1 for skus in mappings.values())
    counts['sku_image_references_requiring_review'] = sum(len(skus) for skus in mappings.values() if len(skus)>1)
    counts['exact_unique_sku_matches'] = len(linked)
    counts['active_without_unique_match'] = len(index.products.keys() - linked)
    return {'status':'inspected','source':source.name,'sha256':checksum,'columns':rows.fieldnames,**counts}


def propose_colors(image):
    """Estimate saturated colors inside the image, as review evidence only."""
    sample = image.copy()
    sample.thumbnail((128,128))
    width,height = sample.size
    hsv = sample.convert('HSV')
    bins = Counter()
    for y in range(height//8,height-height//8):
        for x in range(width//8,width-width//8):
            hue,saturation,value = hsv.getpixel((x,y))
            if saturation < 80 or value < 50:
                continue
            degrees = hue * 360 / 255
            color = ('red' if degrees < 15 or degrees >= 345 else 'orange' if degrees < 45
                     else 'yellow' if degrees < 70 else 'green' if degrees < 170
                     else 'blue' if degrees < 260 else 'pink')
            bins[color] += 1
    area = (width-2*(width//8))*(height-2*(height//8))
    return [{'color':color,'image_fraction':round(count/area,3)}
            for color,count in bins.most_common(3) if count/area >= .02]


def review_color(db, sku, digest, part, color, evidence, reviewer):
    if (part not in {'packaging','label','cap','logo','product'} or color not in COLORS
            or not evidence.strip() or len(evidence)>300 or not reviewer.strip()):
        raise ValueError('Specify the observed part, color and evidence')
    row = db.execute("SELECT source_hash FROM photos WHERE sku=? AND digest=? AND verification='verified'",
                     (sku,digest)).fetchone()
    if not row:
        raise ValueError('Photo mapping must be verified for that exact SKU')
    payload = json.dumps({'sku':sku,'part':part,'color':color,'evidence':evidence,'reviewer':reviewer})
    method = f'employee-color-v1:{sku}:{part}:{color}'
    db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,?,?,'verified')",
               (row[0],method,payload))


def review_package(db, sku, digest, kind, evidence, reviewer):
    if (kind not in set(PACKAGE_WORDS.values()) or not evidence.strip() or len(evidence)>300
            or not reviewer.strip()):
        raise ValueError('Specify the observed packaging type and evidence')
    row = db.execute("SELECT source_hash FROM photos WHERE sku=? AND digest=? AND verification='verified'",
                     (sku,digest)).fetchone()
    if not row:
        raise ValueError('Photo mapping must be verified for that exact SKU')
    payload = json.dumps({'sku':sku,'part':'type','color':kind,'evidence':evidence,'reviewer':reviewer})
    db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,?,?,'verified')",
               (row[0],f'employee-package-v1:{sku}:{kind}',payload))


def indexed_colors(photos, store=STORE):
    result = {}
    if photos:
        with closing(sqlite3.connect(store.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            for sku,digest,raw in db.execute("""SELECT p.sku,p.digest,a.evidence FROM photos p
                    JOIN analyses a ON a.source_hash=p.source_hash
                    WHERE p.verification='verified' AND a.verification='verified'
                    AND (a.method LIKE 'employee-color-v1:%' OR a.method LIKE 'employee-package-v1:%')"""):
                if photos.get(sku)==digest:
                    entry = json.loads(raw)
                    if entry.get('sku')==sku:
                        result.setdefault(sku,set()).add((entry['part'],entry['color']))
    return result



def import_photo(db, index, media_root, sku, relative, reviewer, objects=OBJECTS):
    """Associate only a manifest-listed, explicitly reviewed local file."""
    from io import BytesIO
    from PIL import Image, ImageOps

    if sku not in index.products or not reviewer.strip() or len(reviewer)>80:
        raise ValueError('Photo requires an exact active SKU and reviewer')
    root = media_root.resolve(strict=True)
    supplied = Path(relative)
    source = (root / supplied).resolve(strict=True)
    if supplied.is_absolute() or root not in source.parents or not source.is_file():
        raise ValueError('Photo must be a regular file inside the local media root')
    with source.open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not raw or len(raw)>MAX_BYTES:
        raise ValueError('Photo exceeds the local size limit')
    decoded, _ = open_raster(raw)
    with decoded as image:
        width,height = image.size
        image = ImageOps.exif_transpose(image).convert('RGB')
        image.thumbnail((480,480))
        thumb = BytesIO()
        image.save(thumb, format='JPEG',quality=84)
    data = thumb.getvalue()
    source_digest = sha256(raw).hexdigest()
    digest = sha256(data).hexdigest()
    objects.mkdir(parents=True,exist_ok=True)
    target = objects / (digest+'.jpg')
    if not target.exists():
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile(dir=objects,delete=False) as temporary:
            temporary.write(data)
        Path(temporary.name).replace(target)
    db.execute('INSERT OR IGNORE INTO photos(sku,title_hash,digest,source_hash,source,reviewer,verification,width,height) '
               'VALUES (?,?,?,?,?,?,?,?,?)',
               (sku,title_hash(index.products[sku]['name']),digest,sha256(raw).hexdigest(),
                str(supplied),reviewer,'verified',width,height))
    if not db.execute("SELECT 1 FROM analyses WHERE source_hash=? AND method='center-hsv-v1'",
                      (source_digest,)).fetchone():
        db.execute("INSERT INTO analyses(source_hash,method,evidence,verification) VALUES (?,'center-hsv-v1',?,'proposed')",
                   (source_digest,json.dumps(propose_colors(image))))
    return digest


def revoke_photo(db, sku, digest, reviewer, reason):
    if (not DIGEST.fullmatch(digest) or not reviewer.strip() or len(reviewer)>80
            or not reason.strip() or len(reason)>300):
        raise ValueError('A valid digest, reviewer and reason are required')
    if not db.execute('SELECT 1 FROM photos WHERE sku=? AND digest=?',(sku,digest)).fetchone():
        raise ValueError('That local photo association does not exist')
    db.execute('INSERT OR IGNORE INTO photo_revocations(sku,digest,reviewer,reason) VALUES (?,?,?,?)',
               (sku,digest,reviewer,reason))


def photo_index(index, store=STORE, objects=OBJECTS):
    if not store.is_file():
        return {}
    result = {}
    with closing(sqlite3.connect(store.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        has_revocations = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='photo_revocations'").fetchone()
        removed = set(db.execute('SELECT sku,digest FROM photo_revocations')) if has_revocations else set()
        for sku, expected_name, digest in db.execute(
            "SELECT sku,title_hash,digest FROM photos WHERE verification='verified' ORDER BY verified_at DESC,rowid DESC"
        ):
            if ((sku,digest) not in removed and sku not in result and sku in index.products and DIGEST.fullmatch(digest)
                and expected_name==title_hash(index.products[sku]['name']) and (objects/(digest+'.jpg')).is_file()):
                result[sku] = digest
    return result


VISUAL_BRANDS = SOURCE_BRANDS | {'vichy','la roche posay'}
BRAND_RANGES = {
    'bioderma': {'sensibio','photoderm','atoderm','sebium','cicabio','hydrabio'},
    'la roche posay': {'anthelios','lipikar','toleriane','effaclar','cicaplast','lrp'},
}
VISUAL_TYPES = {'pompe':'pump','stick':'stick'}
PACKAGE_ALIASES = {'pompa':'pompe','bomba':'pompe','قرعة':'flacon','تيوب':'tube'}
PACKAGE_WORDS = {**VISUAL_TYPES,'flacon':'bottle','tube':'tube','pot':'jar',
                 'boite':'box','spray':'spray','coffret':'pack'}
DEMONSTRATIVE_PACKAGE = re.compile(
    r'^\s*(?:dak|dik|had|ce|cette)\s+(tube|coffret|flacon|pot|boite|spray|stick)\b',re.I
)


def visual_query(expression, strict=False):
    folded = fold(expression)
    if re.search(r'\b(?:sans|pas|machi|ماشي|bla|بلا|sauf)\b',folded):
        return None
    normalized = normalize(expression)
    brand_text = re.search(r'\bla[ -]+roche[ -]+posay\b',folded)
    anchors = set(VISUAL_BRANDS.intersection(normalized.split()))
    if brand_text:
        anchors.add('la roche posay')
    if len(anchors)!=1:
        return None
    brand = next(iter(anchors))
    words = list(TOKEN.finditer(expression))
    colors = [(match,COLOR_WORDS[fold(match[0])]) for match in words if fold(match[0]) in COLOR_WORDS]
    if not colors:
        kind = next((match for match in words if PACKAGE_ALIASES.get(fold(match[0]),fold(match[0])) in PACKAGE_WORDS),None)
        if not kind:
            return None
        prefix = fold(expression[:kind.start()]).strip()
        brand_prefix = fold(brand_text[0]) if brand_text else brand
        connector = prefix[len(brand_prefix):].strip() if prefix.startswith(brand_prefix) else None
        marked = connector in {'li fih','li fiha','avec','avec un','avec une','en'}
        spelling = PACKAGE_ALIASES.get(fold(kind[0]),fold(kind[0]))
        simple = connector == '' and (strict or spelling in VISUAL_TYPES)
        if not (marked or simple):
            return None
        part = 'type_constrained' if expression[kind.end():].strip(' .!?') else 'type'
        return brand,brand,PACKAGE_WORDS[spelling],kind[0],part
    if len(colors)!=1:
        return None
    evidence,color = colors[0]
    color_end = evidence.end()
    label = evidence[0]
    sky = re.match(r'\s+ciel\b', expression[color_end:], re.I) if fold(label) == 'bleu' else None
    if sky:
        color_end += sky.end()
        label = expression[evidence.start():color_end]
    before = expression[:evidence.start()]
    part_match = re.search(r'\b(bouchon|capuchon|etiquette|étiquette|logo|emballage)\s*$',before,re.I)
    part = {'bouchon':'cap','capuchon':'cap','etiquette':'label','logo':'logo','emballage':'packaging'}.get(
        fold(part_match[1])) if part_match else None
    if part:
        before = before[:part_match.start()]
    tail = re.sub(r'^\s*(?:lkbir|lekbir|sghir|lkeber)\b','',expression[color_end:],flags=re.I)
    base = (before + tail).strip()
    base = re.sub(r'\s+(?:li\s+b|li|l[ea]|couleur)\s*$', '',base,flags=re.I).strip()
    if brand_text and re.fullmatch(r'la[ -]+roche[ -]+posay',fold(base).strip('.!? ')):
        base = brand
    return base,brand,color,label,part


def add_visual_candidates(index, line, strict=False):
    if line.get('pending') or line.get('intention_kind')!='product':
        return
    request = visual_query(line['query'], strict=strict)
    if not request:
        reference = DEMONSTRATIVE_PACKAGE.match(fold(line['query']))
        if reference:
            # A demonstrative without a grounded reference is an intention,
            # even when its package description happens to match a title.
            line.update(status='none',items=[],total=0,review_required=True,
                        visual={'brand':None,'color':None,'type':PACKAGE_WORDS[reference[1]],
                                'source':line['query'],'part':'type'})
        return
    base,brand,value,evidence,part = request
    pump = part != 'type' and re.search(
        r'\b(?:b|avec(?: une)?|li fih)\s+(?:pompe|pompa)\b', fold(base))
    if pump:
        base = re.sub(r'\b(?:b|avec(?: une)?|li fih)\s+(?:pompe|pompa)\b|\bflacon\b',
                      '', base, flags=re.I).strip()
        strict = True
    if part=='type_constrained':
        if not strict:
            return
        base = re.sub(r'\b(?:li fiha?|avec(?: un| une)?|en)?\s*'+re.escape(evidence)+r'\b',
                      '',line['query'],count=1,flags=re.I).strip()
        part = 'type'
    catalogue = getattr(index,'index',index)
    ranges = BRAND_RANGES.get(brand, set())
    brand_set = set(index.tokens.get(brand, ()))
    for label in ranges:
        brand_set.update(index.tokens.get(label, ()))
    normalized_base = normalize(base)
    brand_only = normalized_base in (brand,normalize(brand))
    if strict and normalized_base.startswith(normalize(brand)+' '):
        remainder = normalized_base[len(normalize(brand)):].strip()
        # Range titles can omit their parent brand. Search verified range
        # membership before validating a standalone size against each SKU.
        brand_only |= bool(re.fullmatch(r'\d+(?:\.\d+)?(?:ml|g|mg|cm|mm)',remainder))

    ordinary = index.find(base,limit=40,allow_sku=False) if not brand_only else None
    skus = sorted(brand_set) if brand_only else [item['sku'] for item in ordinary['items']
                                               if item['sku'] in brand_set]
    base_terms = set(normalized_base.split())
    if part is None and 'deo' in base_terms:
        # Deodorant variant names can state the color directly. Require the
        # full color wording and all requested catalogue tokens on one SKU.
        color_title = f' {normalize(evidence)} '
        title_matches = [sku for sku in sorted(brand_set)
                         if base_terms.issubset(index.names[sku].split())
                         and color_title in f' {index.names[sku]} ']
        if title_matches:
            line.update(items=[{**index.products[sku], 'visual_match': True,
                                'visual_compatibility': 'match'} for sku in title_matches[:8]],
                        total=len(title_matches), status='candidate' if len(title_matches)==1 else 'ambiguous',
                        review_required=True, retrieval='deodorant_color_title',
                        visual={'brand':brand,'color':value,'type':None,'source':evidence,'part':None})
            return
        skus = [sku for sku in skus if 'deo' in index.names[sku].split()]
    snapshot = getattr(catalogue,'visual_snapshot',None) if strict else None
    if snapshot is None:
        snapshot = (getattr(catalogue,'visual_photos',{}),getattr(catalogue,'visual_colors',{}),
                    getattr(catalogue,'visual_proposals',{}))
    photos,observations,proposals = snapshot

    def supports(sku):
        if part=='type':
            return any(facet=='type' and observed==value for facet,observed in observations.get(sku,())) or (
                any(token in index.names[sku].split() for token,kind in PACKAGE_WORDS.items() if kind==value)
            )
        return any(observed==value and (part is None or facet==part)
                   for facet,observed in observations.get(sku,()))

    def color_or_type_compatibility(sku):
        facts = observations.get(sku, ())
        relevant = {observed for facet, observed in facts
                    if facet == part or (part is None and facet != 'type')}
        if strict and part == 'type' and relevant:
            return 'match' if value in relevant else 'incompatible'
        if supports(sku):
            return 'match'
        # A different part's color cannot disprove a specific cap/label
        # request. For unqualified colors only explicit packaging applies.
        if part is None:
            relevant = {observed for facet,observed in facts if facet == 'packaging'}
        if relevant:
            return 'incompatible'
        if any(observed==value and (part is None or facet==part)
               for facet, observed in proposals.get(sku,())):
            return 'proposed'
        return 'unknown'

    def compatibility(sku):
        result = color_or_type_compatibility(sku)
        if not pump or result == 'incompatible':
            return result
        types = {observed for facet, observed in observations.get(sku, ()) if facet == 'type'}
        if 'pump' in types or 'pompe' in index.names[sku].split():
            return result
        if types and not types.intersection({'bottle', 'tube', 'jar', 'box', 'pack'}):
            return 'incompatible'
        if ('type', 'pump') in proposals.get(sku, ()) and result in {'match', 'proposed'}:
            return 'proposed'
        return 'unknown'

    if strict:
        from candidate_retrieval import NUMERIC, attributes, catalogue_facts, validate
        requirements = tuple(c for c in attributes(base) if c.role in NUMERIC)
        statuses = {sku:compatibility(sku) for sku in skus if not requirements or all(
            status == 'MATCH' for _,status in validate(requirements,catalogue_facts(index.products[sku]['name'])))}
        skus = [sku for sku in statuses if statuses[sku] != 'incompatible']
        rank = {'match':0, 'proposed':1, 'unknown':2}
        skus.sort(key=lambda sku:(rank[statuses[sku]],
                                  rank[color_or_type_compatibility(sku)] if pump else 0,
                                  sku not in photos,sku))
        items = [{**index.products[sku], 'visual_match':statuses[sku]=='match',
                  'visual_compatibility':statuses[sku]} for sku in skus[:8]]
    else:
        if part=='type':
            skus = [sku for sku in skus if supports(sku)]
        skus.sort(key=lambda sku:(not supports(sku),sku not in photos))
        items = [{**index.products[sku],'visual_match':supports(sku)} for sku in skus[:8]]
    line.update(status='ambiguous' if len(items)>1 else 'candidate' if items else 'none',
                items=items,total=len(skus),review_required=True,
                visual={'brand':brand,'color':value if part!='type' else None,
                        'type':value if part=='type' else 'pump' if pump else None,
                        'source':evidence,'part':part})


def observe_clarification(db, owner, before, body):
    """Private evidence of an explicit customer choice, without learning a SKU rule."""
    if body['action'] != 'add':
        return
    rows = {row['id']:row for row in before['intentions']}
    for choice in body.get('choices', ()):
        row = rows.get(choice['id'])
        if (row and row.get('candidate_set') and row.get('suggested')==choice.get('sku')
                and row.get('visual_skus')==row['skus'] and choice['sku'] in row['skus']):
            db.execute("INSERT OR IGNORE INTO visual_feedback(owner,intention,candidate_set,sku,color,evidence_kind) "
                       "VALUES (?,?,?,?,?,'confirmed_candidate')",
                       (owner,row['id'],row['candidate_set'],choice['sku'],row['visual'].get('color') or row['visual'].get('type')))



def main():
    parser = argparse.ArgumentParser()
    default_export = DIRECTORY/'woocommerce-catalogue.csv'
    if not default_export.is_file() and (ROOT/'woocommerce-catalogue.csv').is_file():
        default_export = ROOT/'woocommerce-catalogue.csv'
    parser.add_argument('export',type=Path,nargs='?',default=default_export)
    parser.add_argument('--import-metadata',action='store_true')
    parser.add_argument('--media-root',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--disable-photo',nargs=4,metavar=('SKU','DIGEST','REVIEWER','REASON'))
    args = parser.parse_args()
    if bool(args.media_root) != bool(args.manifest):
        parser.error('Supply both the local media root and the reviewed manifest')
    if args.disable_photo:
        if args.import_metadata or args.manifest:
            parser.error('Disable a photo separately from import')
        with closing(open_store()) as db, db:
            revoke_photo(db,*args.disable_photo)
        print(json.dumps({'status':'photo_association_disabled','sku':args.disable_photo[0]}))
        return
    index = Search.load()
    if not args.import_metadata and not args.manifest:
        print(json.dumps(inspect_export(args.export,index),indent=2))
        return
    with closing(open_store()) as db, db:
        result = inspect_export(args.export,index,db if args.import_metadata else None)
        if args.manifest:
            with args.manifest.open(newline='',encoding='utf-8-sig') as stream:
                result['reviewed_photos'] = 0
                for row in csv.DictReader(stream,strict=True):
                    digest = import_photo(db,index,args.media_root,row['SKU'],row['File'],row['Reviewer'])
                    if row.get('Color'):
                        review_color(db,row['SKU'],digest,row['Part'],row['Color'],row['Evidence'],row['Reviewer'])
                    result['reviewed_photos'] += 1
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
