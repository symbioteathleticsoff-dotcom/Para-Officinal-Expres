"""Read current acquisition and verified-photo coverage without changing either ledger."""
from collections import Counter
from contextlib import closing
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3

from catalogue import Search
from visual_catalogue import OBJECTS, photo_index

root = Path('data/imports/phase11/media/quarantine')
manifest = Path('output/phase12/full-manifest.json')
if not manifest.exists():
    manifest = Path('output/phase11/remaining-unique-urls.json')
todo = {sha256(u.encode()).hexdigest() for u in json.loads(manifest.read_text())}
counts = Counter()
failures = Counter()
files = set()
with closing(sqlite3.connect((root/'progress.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as db:
    for key,file,error in db.execute('SELECT url_hash,file,error FROM results'):
        if file and not error and (root/file).is_file():
            counts['successful_urls'] += 1
            counts['new_success'] += key in todo
            files.add(file)
        elif key in todo and error:
            counts['new_failures'] += 1
            failures[error] += 1
counts['unique_local_files'] = len(files)
counts['raw_bytes'] = sum((root/file).stat().st_size for file in files)
counts['thumbnail_bytes'] = sum(path.stat().st_size for path in OBJECTS.glob('*.jpg'))
counts['remaining_unattempted'] = len(todo)-counts['new_success']-counts['new_failures']
counts['active_photos'] = len(photo_index(Search.load()))
counts['free_bytes'] = shutil.disk_usage(root).free
lock_file = root/'acquisition.lock'
running = False
if lock_file.exists():
    with lock_file.open('r') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            running = True
print(json.dumps({**counts,'acquisition_lock_held':running,
                  'failure_reasons':failures},indent=2))
