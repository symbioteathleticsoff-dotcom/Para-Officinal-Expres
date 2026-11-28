"""Inspect the immutable review queue and append attributable reviewer decisions."""
import argparse
from contextlib import closing
import json
import sqlite3
from pathlib import Path

from catalogue import ROOT, Search
from phase4_benchmark import read

QUEUE = ROOT/'output'/'phase3'/'review-queue.jsonl'
DATABASE = ROOT/'data'/'fixture-review.sqlite3'
OUTCOMES = ('approve','revise','ambiguous','clarify')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('case',nargs='?')
    parser.add_argument('--decision',choices=OUTCOMES)
    parser.add_argument('--reviewer')
    parser.add_argument('--meaning')
    parser.add_argument('--quantity',type=int)
    parser.add_argument('--quantity-unknown',action='store_true')
    parser.add_argument('--candidate',action='append',default=[])
    parser.add_argument('--notes')
    args = parser.parse_args()
    queue = {row['id']:row for row in read(QUEUE)}
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, reviewer TEXT NOT NULL, decision TEXT NOT NULL,
            assessment TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        if not args.case:
            reviewed = {row[0] for row in db.execute('SELECT DISTINCT case_id FROM decisions')}
            print(json.dumps({'cases':len(queue),'reviewed':len(reviewed & set(queue)),
                              'next':[case for case in queue if case not in reviewed][:10]}))
            return
        if args.case not in queue:
            parser.error('Unknown queue case')
        if args.decision:
            if not args.reviewer or not args.meaning or not args.notes or not all(
                value.strip() for value in (args.reviewer,args.meaning,args.notes)
            ):
                parser.error('Provide reviewer, meaning and notes')
            if args.quantity is not None and (not 1 <= args.quantity <= 9999 or args.quantity_unknown):
                parser.error('Quantity must be 1–9999 or explicitly unknown')
            catalogue = Search.load().products
            if any(sku not in catalogue for sku in args.candidate):
                parser.error('Candidate must be an exact visible SKU')
            assessment = {'meaning':args.meaning,'quantity':args.quantity,
                          'quantity_unknown':args.quantity_unknown,'notes':args.notes,
                          'candidates':[catalogue[sku] for sku in dict.fromkeys(args.candidate)]}
            db.execute('INSERT INTO decisions(case_id,reviewer,decision,assessment) VALUES (?,?,?,?)',
                       (args.case,args.reviewer,args.decision,json.dumps(assessment,ensure_ascii=False)))
        events = [dict(row) for row in db.execute('SELECT * FROM decisions WHERE case_id=? ORDER BY id',(args.case,))]
        print(json.dumps({'original':queue[args.case],'review_history':events},ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
