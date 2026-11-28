"""Refresh the local image index after each completed acquisition batch."""
from contextlib import closing
import argparse
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
from time import sleep

from acquire_catalogue_media import RESERVE, check_space
from catalogue import ROOT, Search
from photo_review import MEDIA, reconcile


def current_rows(keys):
    with closing(sqlite3.connect((MEDIA/'progress.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        metadata = {(key, outcome) for key,outcome in db.execute(
            'SELECT url_hash,outcome FROM acquisition_metadata') if key in keys}
        return sum(key in keys and (bool(file) or any(
            (key,outcome) in metadata for outcome in ('failed','stopped')))
            for key,file in db.execute('SELECT url_hash,file FROM results'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch',action='store_true')
    args = parser.parse_args()
    output = ROOT/'output/phase12/full-reconciliation.json'
    keys = {sha256(url.encode()).hexdigest() for url in
            json.loads((output.parent/'full-manifest.json').read_text())}
    index = Search.load()
    previous = -500
    while True:
        with (MEDIA/'acquisition.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                running = False
            except BlockingIOError:
                running = True
            progress = current_rows(keys)
            if not running or progress-previous >= 500:
                free = shutil.disk_usage(MEDIA).free
                if free < RESERVE + 12*1024**2:
                    print(json.dumps({'free_bytes':free,'processed':progress,
                                      'reason':'Disk reserve reached before photo publication'}),flush=True)
                    return
                check_space(MEDIA)
                report = reconcile(index,publish=True)
                report['acquisition_running'] = running
                report['free_bytes'] = shutil.disk_usage(MEDIA).free
                temporary = output.with_suffix('.next')
                temporary.write_text(json.dumps(report,indent=2)+'\n')
                temporary.replace(output)
                print(json.dumps(report),flush=True)
                previous = progress
        if not running or not args.watch:
            return
        sleep(45)


if __name__ == '__main__':
    main()
