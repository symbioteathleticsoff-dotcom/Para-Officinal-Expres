"""Resumable catalogue attribute sample with immutable extraction versions."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from catalogue import ROOT, Search
from order_language import numeric_roles

SAMPLE_DB = ROOT / 'data' / 'enrichment-sample.sqlite3'
VERSION = 'numeric-name-v1'
CATEGORIES = {'cleansers':r'\b(?:gel|nettoyant)\b','sun':r'\b(?:spf|solaire|sun)\b',
              'syringes':r'\bseringue\b','hair':r'\b(?:shp|shampooing|lotion)\b',
              'packs':r'\bx\s*\d+\s*unit','baby':r'\b(?:biberon|bebe|bib)\b'}

def catalogue_sample(index, per_category):
    for category, pattern in CATEGORIES.items():
        candidates = [sku for sku,name in index.names.items() if re.search(pattern,name)]
        ranked = sorted(candidates,key=lambda sku:hashlib.sha256(sku.encode()).digest())
        for sku in ranked[:per_category]:
            yield category, index.products[sku]

def create_schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS extraction (
            sku TEXT NOT NULL, version TEXT NOT NULL, source_hash TEXT NOT NULL, category TEXT NOT NULL,
            source_name TEXT NOT NULL, attributes TEXT NOT NULL,
            PRIMARY KEY(sku, version, source_hash)
        );
        CREATE TABLE IF NOT EXISTS review (
            id INTEGER PRIMARY KEY, sku TEXT NOT NULL, version TEXT NOT NULL, source_hash TEXT NOT NULL,
            decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
            reviewer TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sku,version,source_hash) REFERENCES extraction(sku,version,source_hash)
        );
    """)
    db.execute('PRAGMA foreign_keys=ON')

def extract(db, sample, batch_size):
    inserted, reused = 0, 0
    for offset in range(0,len(sample),batch_size):
        with db:
            for category, product in sample[offset:offset+batch_size]:
                name = product['name']
                digest = hashlib.sha256(name.encode()).hexdigest()
                if db.execute('SELECT 1 FROM extraction WHERE sku=? AND version=? AND source_hash=?',
                              (product['sku'],VERSION,digest)).fetchone():
                    reused += 1
                    continue
                attributes = numeric_roles(name)
                db.execute('INSERT INTO extraction VALUES (?,?,?,?,?,?)',(
                    product['sku'],VERSION,digest,category,name,json.dumps(attributes,ensure_ascii=False)))
                inserted += 1
    return inserted,reused

def review(db, sku, source_hash, decision, reviewer):
    with db:
        db.execute('INSERT INTO review(sku,version,source_hash,decision,reviewer) VALUES (?,?,?,?,?)',
                   (sku,VERSION,source_hash,decision,reviewer))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--database',type=Path,default=SAMPLE_DB)
    parser.add_argument('--per-category',type=int,default=20)
    parser.add_argument('--batch-size',type=int,default=20)
    parser.add_argument('--review',nargs=4,metavar=('SKU','SOURCE_HASH','DECISION','REVIEWER'))
    args = parser.parse_args()
    if args.batch_size < 1 or args.per_category < 1:
        parser.error('Batch and sample sizes must be positive')
    args.database.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(args.database)) as db:
        create_schema(db)
        if args.review:
            review(db,*args.review)
            return
        sample = list(catalogue_sample(Search.load(),args.per_category))
        inserted,reused = extract(db,sample,args.batch_size)
        rows = db.execute('''SELECT category,attributes,(SELECT decision FROM review r
                          WHERE r.sku=e.sku AND r.version=e.version AND r.source_hash=e.source_hash
                          ORDER BY id DESC LIMIT 1) FROM extraction e WHERE version=?''',(VERSION,))
        coverage, states = Counter(), Counter()
        for category,attributes,state in rows:
            coverage[category] += bool(json.loads(attributes))
            states[state or 'proposed'] += 1
        print(json.dumps({'inserted':inserted,'reused':reused,'numeric_coverage':coverage,
                          'review_status':states},indent=2))

if __name__ == '__main__':
    main()
