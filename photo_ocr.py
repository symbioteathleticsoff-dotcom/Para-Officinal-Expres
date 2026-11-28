"""Run bounded, offline OCR on validated catalogue source photos for employee review."""
import argparse
import csv
from contextlib import closing
from hashlib import sha256
from io import BytesIO, StringIO
import json
import shutil
import subprocess

from PIL import ImageOps
from catalogue_image_formats import open_raster

from acquire_catalogue_media import check_space
from photo_review import MEDIA, MIME, NAME
from visual_catalogue import STORE, open_store

METHOD = 'tesseract-sparse-v1'


def extract(executable, raw):
    decoded, _ = open_raster(raw)
    with decoded as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        image.thumbnail((1000, 1000))
        prepared = BytesIO()
        image.save(prepared, 'PNG')
    process = subprocess.run([executable,'stdin','stdout','--psm','11','tsv'],
                             input=prepared.getvalue(),capture_output=True,check=True,timeout=15)
    tokens = []
    for row in csv.DictReader(StringIO(process.stdout.decode('utf-8')),delimiter='\t'):
        text = row.get('text')
        confidence = float(row['conf'])
        if text and confidence >= 40:
            tokens.append({'text':text,'confidence':round(confidence,1),
                           'bounds':[int(row[field]) for field in ('left','top','width','height')]})
    return tokens[:120]


def run(limit):
    if not 1 <= limit <= 500:
        raise ValueError('Expected a local OCR batch size from 1 to 500')
    executable = shutil.which('tesseract')
    if not executable:
        raise RuntimeError('Tesseract is unavailable')
    processed = text_files = failed = 0
    with closing(open_store()) as db:
        sources = db.execute("""SELECT source_hash,MIN(source) FROM photos p WHERE NOT EXISTS
            (SELECT 1 FROM analyses a WHERE a.source_hash=p.source_hash AND a.method=?)
            GROUP BY source_hash ORDER BY MIN(p.rowid) LIMIT ?""", (METHOD,limit)).fetchall()
        for digest,filename in sources:
            if not NAME.fullmatch(filename) or filename.rsplit('.',1)[-1] not in MIME:
                continue
            check_space(STORE.parent)
            try:
                source = (MEDIA/filename).read_bytes()
                if sha256(source).hexdigest()!=digest:
                    raise ValueError('Source changed')
                tokens = extract(executable, source)
            except (OSError,ValueError,subprocess.SubprocessError):
                failed += 1
                continue
            with db:
                db.execute("INSERT OR IGNORE INTO analyses(source_hash,method,evidence,verification) VALUES (?,?,?,'proposed')",
                           (digest,METHOD,json.dumps(tokens,ensure_ascii=False)))
            processed += 1
            text_files += bool(tokens)
    return {'processed':processed,'files_with_text':text_files,'failed':failed,'verified':0}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit',type=int,default=20)
    print(json.dumps(run(parser.parse_args().limit),indent=2))
