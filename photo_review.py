"""Local image reconciliation and employee publication."""
from collections import Counter, defaultdict
from contextlib import closing
import argparse
import csv
from hashlib import sha256
from io import BytesIO
from PIL.Image import DecompressionBombError
import json
import re
import sqlite3

from catalogue import ROOT, Search, normalize
from order_language import numeric_roles
from catalogue_image_formats import open_raster
from phase11_media import HOLDS, proposals
from visual_catalogue import OBJECTS, image_refs, import_photo, indexed_colors, open_store, photo_index, review_color, review_package, revoke_photo, title_hash
from acquire_catalogue_media import check_space, validated_file, validated_vector

MEDIA = ROOT/'data/imports/phase11/media/quarantine'
NAME = re.compile(r'[0-9a-f]{64}\.(?:webp|png|jpg|avif|bmp|svg)')
EXPORT_REVIEWER = 'WooCommerce export and local image validation'
MIME = {'jpg':'image/jpeg','png':'image/png','webp':'image/webp','avif':'image/avif','bmp':'image/bmp'}
TABLES = """
CREATE TABLE IF NOT EXISTS phase12_image_associations (
  sku TEXT NOT NULL, source_hash TEXT NOT NULL, url_hash TEXT NOT NULL, original_url TEXT NOT NULL,
  status TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, bytes INTEGER NOT NULL,
  PRIMARY KEY(sku,source_hash,url_hash)
);
CREATE TABLE IF NOT EXISTS phase12_image_queue (
  sku TEXT NOT NULL, source_hash TEXT NOT NULL, item TEXT NOT NULL,
  PRIMARY KEY(sku,source_hash)
);
CREATE TABLE IF NOT EXISTS phase12_image_decisions (
  sku TEXT NOT NULL, source_hash TEXT NOT NULL, decision TEXT NOT NULL,
  reviewer TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def reconcile(index, publish=False):
    export = defaultdict(set)
    names = defaultdict(set)
    urls = {}
    primary = defaultdict(set)
    with (ROOT/'woocommerce-catalogue.csv').open(newline='',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            sku = row['SKU']
            names[sku].add(row['Name'])
            for position,url in enumerate(image_refs(row)):
                key = sha256(url.encode()).hexdigest()
                export[key].add(sku)
                urls[key] = url
                if position == 0:
                    primary[sku].add(key)
    progress = MEDIA/'progress.sqlite3'
    with closing(sqlite3.connect(progress.as_uri()+'?mode=ro',uri=True)) as db:
        acquired = {key:(file,width,height,error) for key,file,width,height,error in
                    db.execute('SELECT url_hash,file,width,height,error FROM results')}
    groups = defaultdict(list)
    for key,(file,*_) in acquired.items():
        if key in export and file and NAME.fullmatch(file):
            groups[file].append(key)
    counts = Counter(source_urls=len(export), active_products=len(index.products),
                     active_with_references=sum(sku in index.products for sku in set().union(*export.values())))
    manifest_path = ROOT/'output/phase12/full-manifest.json'
    if not manifest_path.is_file():
        manifest_path = ROOT/'output/phase11/remaining-unique-urls.json'
    manifest = json.loads(manifest_path.read_text())
    remaining_keys = {sha256(url.encode()).hexdigest() for url in manifest}
    known = {}
    counts['verified_skus'] = len(photo_index(index))
    counts['active_without_verified_photo'] = len(index.products)-counts['verified_skus']
    succeeded = set()
    with closing(open_store()) as db, db:
        db.executescript(TABLES)
        existing_table = db.execute("SELECT 1 FROM sqlite_master WHERE name='phase11_associations'").fetchone()
        if existing_table:
            for sku,_,digest,raw in db.execute('SELECT * FROM phase11_associations'):
                known[sku,digest] = json.loads(raw)
        pilot_held_skus = {sku for (sku,_),item in known.items() if item['status']=='held'}
        verified = {(sku,digest) for sku,digest in db.execute(
            'SELECT sku,source_hash FROM photos WHERE reviewer<>?',(EXPORT_REVIEWER,))}
        protected_skus = {sku for sku,_ in verified}
        previously_published = set(db.execute(
            """SELECT sku,source_hash FROM photos p WHERE reviewer=?
               AND verification='verified' AND NOT EXISTS (
                    SELECT 1 FROM photo_revocations r WHERE r.sku=p.sku AND r.digest=p.digest
               )""",(EXPORT_REVIEWER,)))
        latest = {(sku,digest):decision for sku,digest,decision in db.execute(
            'SELECT sku,source_hash,decision FROM phase12_image_decisions ORDER BY rowid')}
        for filename,keys in groups.items():
            digest = filename.split('.')[0]
            skus = set().union(*(export[key] for key in keys))
            try:
                raw = (MEDIA/filename).read_bytes()
                vector = filename.endswith('.svg')
                ext,width,height = (validated_vector(raw) if vector else validated_file(raw))
                if (sha256(raw).hexdigest()!=digest or filename!=digest+'.'+ext or
                        any(acquired[key][1:3] != (width,height) for key in keys)):
                    raise ValueError('Hash, format or dimensions mismatch')
                succeeded.update(keys)
                counts['vector_files' if vector else 'valid_raster_files'] += 1
                counts['raw_bytes'] += len(raw)
                evidence = None
                if not vector:
                    existing = db.execute("SELECT evidence FROM analyses WHERE source_hash=? AND method='phase11-regions-v2'",(digest,)).fetchone()
                    evidence = json.loads(existing[0]) if existing else proposals(raw,'')
                    db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,'phase11-regions-v2',?,'proposed')",
                               (digest,json.dumps(evidence)))
                    counts['visual_proposal_files'] += 1
            except (OSError,ValueError,DecompressionBombError):
                counts['invalid_content'] += 1
                continue
            if evidence and evidence['contrast'] < 6:
                counts['placeholder_candidates'] += 1
            active = sorted(skus & index.products.keys())
            if not active:
                counts['without_active_mapping'] += 1
                continue
            counts['shared_raster_content'] += not vector and len(active)>1
            for sku in active:
                pilot = known.get((sku,digest))
                if pilot and pilot['status']=='accepted':
                    db.executemany('INSERT OR REPLACE INTO phase12_image_associations VALUES (?,?,?,?,?,?,?,?)',
                                   ((sku,digest,key,urls[key],'pilot_reviewed',width,height,len(raw))
                                    for key in keys if sku in export[key]))
                    continue
                name = index.products[sku]['name']
                decision = latest.get((sku,digest))
                matching = [key for key in keys if sku in export[key]]
                reason = ((pilot.get('reason') if pilot else None) or HOLDS.get(sku) or
                          ('Une association pilote reste à vérifier' if sku in pilot_held_skus else None) or
                          ('Illustration SVG en quarantaine' if vector else None) or
                          ('Image partagée entre références' if len(skus)>1 else None) or
                          ('Image quasi uniforme' if evidence and evidence['contrast'] < 6 else None) or
                          ('Nom de référence non vérifié' if names[sku] != {name} or index.products[sku]['duplicate'] else None) or
                          ('Image secondaire ou principale incertaine' if
                           len(primary[sku]) != 1 or not primary[sku].intersection(matching) else None) or
                          ('Coffret ou promotion à contrôler' if re.search(r'\b(?:pack|promo|coffret|duo|trio|lot|kit)\b',name,re.I) else None))
                published = decision != 'reject' and ((sku,digest) in verified or
                            (not reason and (sku,digest) in previously_published))
                if publish and not reason and decision is None and (sku,digest) not in verified:
                    if sku not in protected_skus:
                        check_space(OBJECTS.parent)
                        try:
                            thumb = import_photo(db,index,MEDIA,sku,filename,EXPORT_REVIEWER)
                        except (ValueError,DecompressionBombError):
                            reason = 'La vignette ne peut pas être validée'
                            counts['thumbnail_validation_failures'] += 1
                        else:
                            published = not db.execute('SELECT 1 FROM photo_revocations WHERE sku=? AND digest=?',
                                                       (sku,thumb)).fetchone()
                association_status = 'verified' if published else 'rejected' if decision == 'reject' else 'pending'
                db.executemany('INSERT OR REPLACE INTO phase12_image_associations VALUES (?,?,?,?,?,?,?,?)',
                               ((sku,digest,key,urls[key],association_status,width,height,len(raw)) for key in matching))
                if reason or decision is not None or not published:
                    if reason and (publish or (sku,digest) in previously_published):
                        for (thumb,) in db.execute(
                            'SELECT digest FROM photos WHERE sku=? AND source_hash=? AND reviewer=?',
                            (sku,digest,EXPORT_REVIEWER)).fetchall():
                            revoke_photo(db,sku,thumb,EXPORT_REVIEWER,reason)
                    item = {'sku':sku,'name':name,'file':filename,'related':sorted(skus-{sku}),
                            'pilot_hold':bool(pilot),'reason':reason or 'Photo à vérifier',
                            'url_hashes':matching,'original_urls':[urls[key] for key in matching],
                            'width':width,'height':height,'bytes':len(raw),'visual_proposals':evidence,
                            'previewable':not vector}
                    db.execute('INSERT OR REPLACE INTO phase12_image_queue VALUES (?,?,?)',
                               (sku,digest,json.dumps(item,ensure_ascii=False)))
                elif publish:
                    db.execute('DELETE FROM phase12_image_queue WHERE sku=? AND source_hash=?',(sku,digest))
        counts['review_queue'] = db.execute('SELECT COUNT(*) FROM phase12_image_queue').fetchone()[0]
        for decision,count in db.execute('SELECT decision,COUNT(*) FROM phase12_image_decisions GROUP BY decision'):
            counts['review_events_'+decision] = count
        counts['pending_review'] = counts['review_queue'] - sum(
            decision is not None and bool(db.execute('SELECT 1 FROM phase12_image_queue WHERE sku=? AND source_hash=?',
                                                    pair).fetchone()) for pair,decision in latest.items())
        counts['verified_active_associations'] = sum(
            sku in index.products and expected==title_hash(index.products[sku]['name']) and
            (OBJECTS/(thumb+'.jpg')).is_file() for sku,expected,thumb in db.execute(
                """SELECT sku,title_hash,digest FROM photos p WHERE verification='verified'
                   AND NOT EXISTS (SELECT 1 FROM photo_revocations r WHERE r.sku=p.sku AND r.digest=p.digest)"""))
    photos = photo_index(index)
    counts['active_skus_with_photos'] = len(photos)
    counts['products_without_photos'] = len(index.products)-len(photos)
    observations = indexed_colors(photos)
    counts['skus_with_verified_visual_attributes'] = len(observations)
    counts['verified_visual_attributes'] = sum(map(len,observations.values()))
    counts['successful_urls'] = len(succeeded)
    counts['duplicate_downloads'] = len(succeeded)-counts['valid_raster_files']-counts['vector_files']
    counts['thumbnail_bytes'] = sum(path.stat().st_size for path in OBJECTS.glob('*.jpg'))
    counts['remaining_manifest_success'] = len(remaining_keys & succeeded)
    counts['remaining_manifest_failures'] = sum(
        key in acquired and key not in succeeded and bool(acquired[key][3]) for key in remaining_keys)
    counts['remaining_manifest_unattempted'] = len(remaining_keys)-counts['remaining_manifest_success']-counts['remaining_manifest_failures']
    return dict(counts)


CAUSES = {
    'pilot_artifact': 'Artefacts sur la photo pilote',
    'pilot_variant': 'Produit ou présentation pilote incertaine',
    'pilot_hold': 'Vérification pilote requise',
    'shared': 'Photo partagée entre références',
    'placeholder': 'Photo quasi uniforme',
    'title': 'Nom de référence à vérifier',
    'primary': 'Image secondaire ou principale incertaine',
    'pack': 'Coffret ou promotion',
    'vector': 'Illustration SVG',
    'thumbnail': 'Vignette non validée',
    'manual': 'Autre contrôle manuel',
}


def root_cause(item):
    reason = item['reason'].lower()
    if 'artifact' in reason:
        return 'pilot_artifact'
    if item.get('pilot_hold') and any(word in reason for word in ('unclear', 'groups')):
        return 'pilot_variant'
    if 'partagée' in reason or 'shared' in reason:
        return 'shared'
    if item.get('pilot_hold') or 'pilote' in reason:
        return 'pilot_hold'
    for cause, word in [('placeholder','uniforme'), ('title','nom de référence'),
                        ('primary','principale'), ('pack','promotion'),
                        ('vector','svg'), ('thumbnail','vignette')]:
        if word in reason:
            return cause
    return 'manual'


def family_name(name):
    terms = re.findall(r'[^\W\d_]+', normalize(name))
    for start in ('promo', 'coffret', 'pack', 'lot', 'duo', 'trio', 'kit'):
        if terms[:1] == [start]:
            terms = terms[1:]
    return ' '.join(terms[:3]).upper() or 'AUTRES'


def catalogue_attributes(name):
    """Extract visible comparison cues from the title without inferring attributes."""
    values = defaultdict(set)
    for item in numeric_roles(name):
        if item['role'] not in {'unspecified', 'price', 'discount'}:
            values[item['role']].add(item['text'])
    qualifiers = re.findall(
        r'\b(?:sans teinte|non teinte[e]?|teinte[e]?|invisible|matifiant[e]?|creme|gel|fluide|stick|'
        r'spray|lotion|poudre|rose|vert|bleu|clair|fonce|light|medium|dark)\b', normalize(name))
    if qualifiers:
        values['variant'].update(qualifiers)
    return {key:sorted(options) for key,options in values.items()}


def queue_records(db, status):
    return db.execute(
        """WITH newest AS (SELECT q.source_hash,q.sku,q.item,(SELECT d.decision FROM phase12_image_decisions d
           WHERE d.sku=q.sku AND d.source_hash=q.source_hash ORDER BY d.rowid DESC LIMIT 1)
           AS decision FROM phase12_image_queue q)
           SELECT source_hash,item,decision FROM newest
           WHERE ?='all' OR (?='pending' AND decision IS NULL) OR decision=?
           ORDER BY json_extract(item,'$.pilot_hold') DESC,sku,source_hash""",(status,status,status))


def read_queue(offset=0, status='all', grouped=False, cause='all', query='', index=None, photos=None):
    if status == 'visual':
        return visual_queue(offset, query, index, photos)
    if status not in {'all','pending','approve','reject'} or cause not in {'all', *CAUSES}:
        raise ValueError('Filtre de revue invalide.')
    with closing(open_store()) as db:
        db.executescript(TABLES)
        records = [{**json.loads(item),'hash':digest,'decision':decision}
                   for digest,item,decision in queue_records(db,status)]
        if grouped:
            families = defaultdict(list)
            for item in records:
                item.update(family=family_name(item['name']), cause=root_cause(item))
                families[item['family']].append(item)
            search = normalize(query)
            records = [item for item in records if (cause=='all' or item['cause']==cause)
                       and (not search or search in normalize(item['name']) or query.strip()==item['sku'])]
            first = {name: not any(item.get('pilot_hold') for item in items)
                     for name,items in families.items()}
            records.sort(key=lambda item:(first[item['family']],item['family'],item['sku'],item['hash']))
        page = records[offset:offset+100]
        published_families = defaultdict(list)
        if grouped and photos:
            requested_families = {item['family'] for item in page}
            for sku in photos:
                title = index.products.get(sku, {}).get('name')
                if title and (family := family_name(title)) in requested_families:
                    published_families[family].append(sku)
        for item in page:
            ocr = db.execute("SELECT evidence FROM analyses WHERE source_hash=? AND method='tesseract-sparse-v1'",
                             (item['hash'],)).fetchone()
            item['ocr_proposals'] = json.loads(ocr[0]) if ocr else []
            if grouped:
                item['cause_label'] = CAUSES[item['cause']]
                item['attributes'] = catalogue_attributes(item['name'])
                sources = {item['sku']:[item['hash']] if item.get('previewable',True) else []}
                for sku in item.get('related',[]):
                    if sku in index.products:
                        sources[sku] = [item['hash']] if item.get('previewable',True) else []
                for sibling in families[item['family']]:
                    if sibling['sku'] not in index.products or not sibling.get('previewable',True):
                        continue
                    sources.setdefault(sibling['sku'], []).append(sibling['hash'])
                for sku in published_families[item['family']]:
                    sources.setdefault(sku, [])
                comparisons = []
                for sku, hashes in list(sources.items())[:5]:
                    if sku not in index.products:
                        continue
                    title = index.products[sku]['name']
                    alternatives = [key for key in dict.fromkeys(hashes) if key!=item['hash']]
                    photo = (photos or {}).get(sku)
                    if sku==item['sku'] and not photo and not alternatives:
                        continue
                    comparisons.append({'sku':sku,'name':title,'attributes':catalogue_attributes(title),
                                        'photo':photo,'evidence':alternatives[:1],
                                        'shared':sku in item.get('related',[])})
                item['comparisons'] = comparisons
        return page


def visual_queue(offset, query, index, photos):
    if not photos or index is None:
        return []
    search = normalize(query)
    families = defaultdict(list)
    rows = []
    with closing(open_store()) as db:
        seen = set()
        for sku,digest,source in db.execute(
                "SELECT sku,digest,source_hash FROM photos WHERE verification='verified' "
                "ORDER BY verified_at DESC,rowid DESC"):
            if photos.get(sku)!=digest or sku in seen:
                continue
            seen.add(sku)
            name = index.products[sku]['name']
            family = family_name(name)
            families[family].append((sku,name,digest))
            if search and search not in normalize(name) and query.strip()!=sku:
                continue
            rows.append((family,sku,name,digest,source))
        rows.sort(key=lambda row:(row[0],row[1]))
        page = []
        for family,sku,name,digest,source in rows[offset:offset+100]:
            raw = dict(db.execute("""SELECT method,evidence FROM analyses WHERE source_hash=? AND method IN
                     ('phase11-regions-v2','phase12-regions-v1','tesseract-sparse-v1')""",(source,)))
            visual = raw.get('phase12-regions-v1') or raw.get('phase11-regions-v2')
            page.append(dict(sku=sku,name=name,hash=source,photo=digest,family=family,related=[],
                      reason='Photo publiée · vérifier les attributs',cause_label='Attributs visuels',
                      attributes=catalogue_attributes(name),visual_proposals=json.loads(visual) if visual else None,
                      ocr_proposals=json.loads(raw.get('tesseract-sparse-v1','[]')),
                      comparisons=[dict(sku=other,name=title,photo=image,attributes=catalogue_attributes(title))
                                   for other,title,image in families[family] if other!=sku][:4]))
    return page


def photo_bytes(digest):
    with closing(open_store()) as db:
        db.executescript(TABLES)
        row = db.execute('SELECT item FROM phase12_image_queue WHERE source_hash=?',(digest,)).fetchone()
    if not row:
        raise FileNotFoundError
    file = json.loads(row[0])['file']
    if not NAME.fullmatch(file) or file.endswith('.svg'):
        raise FileNotFoundError
    payload = (MEDIA/file).read_bytes()
    if sha256(payload).hexdigest()!=digest:
        raise FileNotFoundError
    decoded, _ = open_raster(payload)
    with decoded as source:
        image = source.convert('RGB')
        image.thumbnail((960,960))
        output = BytesIO()
        image.save(output,format='JPEG',quality=85)
    return output.getvalue(),'image/jpeg'


def decide(index, body, reviewer):
    sku,digest,decision = (body[key] for key in ('sku','hash','decision'))
    reason = body['reason'].strip()
    if decision not in {'approve','reject','attribute'} or not 4<=len(reason)<=300:
        raise ValueError('Indiquez la décision et sa justification.')
    with closing(open_store()) as db, db:
        db.executescript(TABLES)
        item = db.execute('SELECT item FROM phase12_image_queue WHERE sku=? AND source_hash=?',(sku,digest)).fetchone()
        if not item and decision=='attribute':
            item = db.execute('SELECT 1 FROM photos WHERE sku=? AND source_hash=?',(sku,digest)).fetchone()
        if not item:
            raise ValueError('Association introuvable.')
        if decision=='attribute':
            photo = photo_index(index).get(sku)
            if not db.execute('SELECT 1 FROM photos WHERE sku=? AND source_hash=? AND digest=?',
                              (sku,digest,photo)).fetchone():
                raise ValueError('Vérifiez et publiez cette photo avant de valider un attribut.')
            if body['part']=='type':
                review_package(db,sku,photo,body['value'],reason,reviewer)
            else:
                review_color(db,sku,photo,body['part'],body['value'],reason,reviewer)
            return {'status':decision}
        if decision=='approve':
            photo_bytes(digest)
            thumb = import_photo(db,index,MEDIA,sku,json.loads(item[0])['file'],reviewer)
            db.execute('DELETE FROM photo_revocations WHERE sku=? AND digest=?',(sku,thumb))
        else:
            for (thumb,) in db.execute('SELECT digest FROM photos WHERE sku=? AND source_hash=?',
                                       (sku,digest)).fetchall():
                revoke_photo(db,sku,thumb,reviewer,reason)
        db.execute('INSERT INTO phase12_image_decisions(sku,source_hash,decision,reviewer,reason) VALUES (?,?,?,?,?)',
                   (sku,digest,decision,reviewer,reason))
    return {'status':decision}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish-export-verified',action='store_true')
    print(json.dumps(reconcile(Search.load(),parser.parse_args().publish_export_verified),indent=2))
