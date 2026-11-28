"""Reconcile existing local downloads against the owner export. No network access."""
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import argparse
import csv
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from PIL import Image, ImageChops, ImageOps, ImageStat
from acquire_catalogue_media import validated_file
from catalogue_image_formats import open_raster
from catalogue import ROOT, Search, normalize
from visual_catalogue import OBJECTS, STORE, image_refs, import_photo, open_store, propose_colors, review_color, revoke_photo

QUARANTINE = ROOT/'data/imports/phase11/media/quarantine'
OUTPUT = ROOT/'output/phase11'
HOLDS = {
    '226':'Photo groups two different Sébium items; the listing is for one.',
    '5420':'Photo includes another pack or presentation and the exact size is unclear.',
    '112865':'Image contains horizontal artifacts obscuring the presentation.',
    '106562':'Image contains horizontal artifacts.',
    '114420':'Image contains horizontal artifacts.',
    '3257':'Image contains horizontal artifacts.',
}
# Manually inspected positive impressions from actual pilot photos.
# These describe visible parts, not the formula, variant or complete colour palette.
REVIEWED_TYPES = {'9857':'pump','106057':'pump','112507':'pump','114907':'stick','116537':'stick','115718':'stick'}
REVIEWED = {
    '108393':('label','green'), '108403':('label','green'), '108394':('cap','green'),
    '108829':('label','green'), '112081':('cap','green'), '112080':('cap','green'),
    '108392':('cap','blue'), '110356':('label','blue'), '112507':('label','blue'),
    '107310':('cap','pink'), '228':('cap','pink'), '114419':('cap','pink'),
    '108701':('label','orange'), '107227':('label','orange'), '105':('label','orange'),
    '107602':('cap','blue'), '114955':('packaging','white'), '114979':('packaging','white'),
    '115718':('packaging','white'), '116537':('label','blue'),
}


def proposals(raw, title):
    decoded, _ = open_raster(raw)
    with decoded as source:
        source = ImageOps.exif_transpose(source).convert('RGB')
        source.thumbnail((128,128))
        w,h = source.size
        crop = source.crop((w//8,h//12,w-w//8,h-h//12))
        contrast = max(ImageStat.Stat(crop).stddev)
        dimensions = (w,h)
        corners = [source.getpixel(point) for point in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
        shape = {'status':'unknown'}
        if all(max(abs(x-y) for x,y in zip(corners[0],corner)) <= 24 for corner in corners):
            difference = ImageChops.difference(source, Image.new('RGB',(w,h),corners[0]))
            mask = difference.convert('L').point(lambda channel:255 if channel>30 else 0)
            bounds = mask.getbbox()
            if bounds:
                x1,y1,x2,y2 = bounds
                ratio = (y2-y1)/max(1,x2-x1)
                shape = {'status':'proposed','foreground_bounds':bounds,'height_width':round(ratio,2),
                         'possible_types':(['spray','stick','bottle'] if ratio>2.7 else
                                           ['jar','box'] if ratio<.8 else ['tube','bottle','box'])}
        # Position-based hypotheses are intentionally weak and remain unapproved.
        cap = crop.crop((0,0,crop.width,max(1,crop.height//3)))
        label = crop.crop((0,crop.height//4,crop.width,max(crop.height//4+1,3*crop.height//4)))
        packaging = re.findall(r'\b(?:pompe|spray|stick|flacon|tube|coffret|bille|aerosol)\b', normalize(title))
        return {'dimensions_sample':dimensions,'contrast':round(contrast,2),
                'packaging_colors':propose_colors(crop),'label_region_colors':propose_colors(label),
                'cap_region_colors':propose_colors(cap),'type_title_hints':packaging,'silhouette':shape,
                'status':'proposed_only'}


def main(apply):
    index = Search.load()
    paths = [ROOT/'paraofficinal-pilot-10.json', ROOT/'paraofficinal-pilot-next-190.json']
    batches = [json.loads(path.read_text()) for path in paths]
    manifests = {url:n for n,batch in enumerate(batches,1) for url in batch}
    export = defaultdict(list)
    with (ROOT/'woocommerce-catalogue.csv').open(encoding='utf-8-sig',newline='') as source:
        for row in csv.DictReader(source):
            for url in image_refs(row):
                export[url].append(row)
    with closing(sqlite3.connect((QUARANTINE/'progress.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        progress = {h:(f,w,t,e) for h,f,w,t,e in db.execute('SELECT url_hash,file,width,height,error FROM results')}
    associations = defaultdict(list)
    counts = Counter()
    batch_counts = defaultdict(Counter)
    missing = []
    for url,batch in manifests.items():
        h = sha256(url.encode()).hexdigest()
        file,w,t,error = progress.get(h,(None,None,None,'missing'))
        batch_counts[batch]['urls'] += 1
        if (file and not error and re.fullmatch(r'[0-9a-f]{64}\.(?:webp|jpg|png)',file)
                and (QUARANTINE/file).is_file()):
            batch_counts[batch]['success'] += 1
            for row in export[url]:
                associations[file].append((row,h,w,t))
        else:
            missing.append({'url_hash':h,'error':error})
    expected_files = {record[0] for record in progress.values() if record[0]}
    paths_on_disk = {p.name for p in QUARANTINE.iterdir()
                     if p.is_file() and re.fullmatch(r'[0-9a-f]{64}\.(?:webp|jpg|png)',p.name)}
    audit = []
    with closing(open_store() if apply else sqlite3.connect(':memory:')) as db, db:
        if apply:
            db.execute('''CREATE TABLE IF NOT EXISTS phase11_associations(
                sku TEXT NOT NULL,url_hash TEXT NOT NULL,source_hash TEXT NOT NULL,
                evidence TEXT NOT NULL, PRIMARY KEY(sku,url_hash,source_hash))''')
        for filename, records in associations.items():
            raw = (QUARANTINE/filename).read_bytes()
            content = sha256(raw).hexdigest()
            try:
                extension,w,h = validated_file(raw)
                if filename != content+'.'+extension or any((w,h)!=(rw,rh) for _,_,rw,rh in records):
                    raise ValueError('Acquisition data does not match local content')
                # Decode pixels too, since container verification can miss truncation.
                with Image.open(BytesIO(raw)) as decoded:
                    decoded.load()
            except (ValueError,OSError) as error:
                counts['invalid_files'] += 1
                audit.extend({'sku':row['SKU'],'url_hash':source,'file':filename,'status':'invalid',
                              'reason':str(error)} for row,source,_,_ in records)
                continue
            counts['valid_files'] += 1
            counts['raw_bytes'] += len(raw)
            shared = len({row['SKU'] for row,_,_,_ in records})>1
            for row,source,_,_ in records:
                sku = row['SKU']
                evidence = proposals(raw,row['Name'])
                reason = HOLDS.get(sku)
                if not reason and sku not in index.products:
                    reason = 'Exact SKU absent from active catalogue'
                if not reason and normalize(row['Name']) != normalize(index.products[sku]['name']):
                    reason = 'Export and active name disagree'
                if not reason and shared:
                    reason = 'Shared content across distinct SKUs; verify each association separately'
                if not reason and evidence['contrast']<6:
                    reason = 'Low-information or potential placeholder'
                item = {'sku':sku,'name':row['Name'],'file':filename,'url_hash':source,
                        'source_hash':content,'width':w,'height':h,'proposals':evidence,
                        'status':'held' if reason else 'accepted','reason':reason}
                counts[item['status']+'_associations'] += 1
                if apply and not reason:
                    digest = import_photo(db,index,QUARANTINE,sku,filename,'Phase 11 export and contact-sheet review')
                    item['thumbnail'] = digest
                    metric = json.dumps(evidence)
                    db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,'phase11-regions-v2',?,'proposed')",
                               (content,metric))
                    if sku in REVIEWED:
                        part,color = REVIEWED[sku]
                        review_color(db,sku,digest,part,color,'Visible on Phase 11 source photo','Phase 11 contact-sheet review')
                        counts['reviewed_color_observations'] += 1
                    if sku in REVIEWED_TYPES:
                        kind = REVIEWED_TYPES[sku]
                        entry = {'sku':sku,'part':'type','color':kind,'evidence':'Visible on Phase 11 source photo'}
                        db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,?,?,'verified')",
                                   (content,'employee-package-v1:'+sku,json.dumps(entry)))
                        counts['reviewed_packaging_observations'] += 1
                if apply and reason:
                    for (digest,) in db.execute(
                        "SELECT digest FROM photos WHERE sku=? AND source_hash=? AND reviewer=?",
                        (sku,content,'Phase 11 export and contact-sheet review')
                    ).fetchall():
                        revoke_photo(db,sku,digest,'Phase 11 contact-sheet review',reason)
                if apply:
                    db.execute('INSERT OR REPLACE INTO phase11_associations VALUES (?,?,?,?)',
                               (sku,source,content,json.dumps(item,ensure_ascii=False)))
                audit.append(item)
    # Subsequent approved batches can share the same progress database.
    # Their successful URLs are omitted even before their mappings are published.
    remaining = sorted(url for url in export if sha256(url.encode()).hexdigest() not in progress
                       or progress[sha256(url.encode()).hexdigest()][3]
                       or progress[sha256(url.encode()).hexdigest()][0] not in paths_on_disk)
    (OUTPUT/'remaining-unique-urls.json').write_text(json.dumps(remaining,indent=2))
    (OUTPUT/'image-associations.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in audit))
    thumbnails = {r['thumbnail'] for r in audit if 'thumbnail' in r}
    thumb_bytes = sum((OBJECTS/(digest+'.jpg')).stat().st_size for digest in thumbnails)
    docs = dict(counts)
    docs.update(batches=batch_counts,missing_acquisition=missing,local_files=len(paths_on_disk),
        orphan_files=sorted(paths_on_disk-expected_files),logged_file_missing=sorted(expected_files-paths_on_disk),
        catalogue_urls=len(export),remaining_urls=len(remaining),remaining_domains=Counter(urlsplit(u).hostname for u in remaining),
        unique_thumbnails=len(thumbnails),thumbnail_bytes=thumb_bytes,
        estimated_remaining_raw_bytes=round(len(remaining)*counts['raw_bytes']/max(1,counts['valid_files'])),
        estimated_remaining_thumbnail_bytes=round(len(remaining)*thumb_bytes/max(1,len(thumbnails))))
    print(json.dumps(docs,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish',action='store_true',help='Index reviewed local mappings only')
    main(parser.parse_args().publish)
