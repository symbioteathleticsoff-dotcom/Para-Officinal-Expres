"""Reconcile the catalogue photo acquisition and write local closeout evidence."""
from collections import Counter, defaultdict
from contextlib import closing
import csv
import fcntl
from hashlib import sha256
import json
import shutil
import sqlite3

from acquire_catalogue_media import check_space
from catalogue import ROOT, Search
from photo_review import EXPORT_REVIEWER, MEDIA, NAME, reconcile, root_cause, queue_records
from visual_catalogue import OBJECTS, STORE, image_refs, indexed_colors, open_store, photo_index

OUTPUT = ROOT/'output/phase12'


def ledger_rows():
    with closing(sqlite3.connect((MEDIA/'progress.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        return {row[0]:row[1:] for row in db.execute('''
            SELECT r.url_hash,r.file,r.width,r.height,r.error,m.outcome,m.bytes,m.content_hash,m.original_url
            FROM results r LEFT JOIN acquisition_metadata m USING(url_hash)
        ''')}


def failure_reason(error):
    text = (error or '').lower()
    if 'avif' in text or 'cannot identify image' in text:
        return 'decoder_or_corrupt_image'
    if text.startswith('http 4'):
        return 'origin_client_response'
    if 'transport' in text or 'http 5' in text:
        return 'origin_or_transport'
    if 'size' in text or 'length' in text or 'dimension' in text:
        return 'size_or_dimensions'
    if 'storage' in text or 'space' in text:
        return 'disk_reserve'
    if 'non-image' in text or 'html' in text or 'svg' in text:
        return 'unexpected_content'
    return 'other_validation_failure'


def photo_coverage(index):
    photos = photo_index(index)
    observations = indexed_colors(photos)
    with closing(open_store()) as db:
        source_digests = defaultdict(set)
        provenance = defaultdict(set)
        for sku,digest,source,reviewer in db.execute('SELECT sku,digest,source_hash,reviewer FROM photos'):
            if photos.get(sku)==digest:
                source_digests[source].add(sku)
                classification = 'export_and_integrity' if reviewer==EXPORT_REVIEWER else 'recorded_review'
                provenance[sku].add(classification)
        proposals = Counter()
        covered_skus = defaultdict(set)
        for source,method,raw in db.execute('''
            SELECT source_hash,method,evidence FROM analyses
            WHERE method IN ('tesseract-sparse-v1','phase11-regions-v2') AND verification='proposed'
        '''):
            evidence = json.loads(raw)
            proposals[method+'_files'] += 1
            covered_skus[method].update(source_digests[source])
            if method=='tesseract-sparse-v1':
                proposals['ocr_with_text'] += bool(evidence)
            else:
                proposals['silhouette_proposed'] += evidence['silhouette']['status']=='proposed'
        proposals.update({method+'_published_skus':len(skus) for method,skus in covered_skus.items()})
        causes = Counter()
        with (OUTPUT/'pending-photo-associations.jsonl').open('w') as output:
            for digest,raw,_ in queue_records(db,'pending'):
                item = json.loads(raw)
                cause = root_cause(item)
                causes[cause] += 1
                print(json.dumps({'sku':item['sku'],'name':item['name'],'hash':digest,
                                  'cause':cause,'reason':item['reason'],
                                  'related':item['related']},ensure_ascii=False),file=output)
    unique_thumbs = set(photos.values())
    bad = [digest for digest in unique_thumbs
           if sha256((OBJECTS/(digest+'.jpg')).read_bytes()).hexdigest()!=digest]
    mapped_by_evidence = Counter(
        'recorded_review' if 'recorded_review' in types else 'export_and_integrity'
        for types in provenance.values())
    return {'active_skus_with_photos':len(photos),'unique_live_thumbnails':len(unique_thumbs),
            'active_sku_photo_coverage_pct':round(100*len(photos)/max(1,len(index.products)),2),
            'photo_mapping_provenance':dict(mapped_by_evidence),
            'live_thumbnail_hash_mismatches':bad,'verified_attribute_skus':len(observations),
            'verified_attribute_count':sum(map(len,observations.values())),
            'attribute_extraction':dict(proposals),'pending_associations_by_cause':dict(causes),
            'pending_association_count':sum(causes.values())}


def audit(index):
    manifest = json.loads((OUTPUT/'full-manifest.json').read_text())
    expected = {sha256(url.encode()).hexdigest():url for url in manifest}
    if len(expected)!=11099:
        raise ValueError('Unexpected authorized manifest size')
    with (ROOT/'woocommerce-catalogue.csv').open(encoding='utf-8-sig',newline='') as stream:
        all_urls = {sha256(url.encode()).hexdigest():url for row in csv.DictReader(stream)
                    for url in image_refs(row)}
    if not expected.keys() <= all_urls.keys():
        raise ValueError('Manifest includes URLs outside the catalogue export')
    ledger = ledger_rows()
    inventory = {path.name for path in MEDIA.iterdir() if NAME.fullmatch(path.name) and path.is_file()}
    referenced = {row[0] for row in ledger.values() if row[0]}
    bad_links = []
    for key,row in ledger.items():
        filename,_,_,error,_,length,digest,original = row
        if filename and (key not in all_urls or not NAME.fullmatch(filename) or filename not in inventory or
                         error or (length is not None and (MEDIA/filename).stat().st_size!=length) or
                         (digest is not None and digest!=filename.split('.')[0]) or
                         (original is not None and original!=all_urls[key])):
            bad_links.append(key)
    errors = Counter()
    with (OUTPUT/'image-acquisition-failures.jsonl').open('w') as output:
        for key,url in expected.items():
            if key not in ledger:
                continue
            row = ledger[key]
            if row[3]:
                category = failure_reason(row[3])
                errors[category] += 1
                print(json.dumps({'url':url,'url_hash':key,'failure':row[3],'category':category,
                                  'outcome':row[4]},ensure_ascii=False),file=output)
    report = reconcile(index,publish=True)
    report.update(photo_coverage(index))
    report.update(authorized_urls=len(expected),export_urls=len(all_urls),attempted_urls=len(expected.keys() & ledger.keys()),
                  unattempted_urls=len(expected.keys()-ledger.keys()),catalogue_urls_missing_ledger=len(all_urls.keys()-ledger.keys()),
                  failure_breakdown=dict(errors),differing_ledger_entries=bad_links,orphan_source_files=sorted(inventory-referenced),
                  missing_source_files=sorted(referenced-inventory),free_bytes=shutil.disk_usage(MEDIA).free)
    report['total_storage_bytes'] = (sum(path.stat().st_size for path in MEDIA.iterdir() if path.is_file()) +
            sum(path.stat().st_size for path in OBJECTS.glob('*.jpg')) + STORE.stat().st_size)
    return report


if __name__=='__main__':
    with (MEDIA/'acquisition.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check_space(MEDIA)
        summary = audit(Search.load())
    target = OUTPUT/'image-acquisition-closeout.json'
    temporary = target.with_suffix('.next')
    temporary.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    temporary.replace(target)
    print(json.dumps(summary,indent=2,ensure_ascii=False))
