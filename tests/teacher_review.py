"""Local employee review of the frozen teacher cases. No activation or network."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from catalogue import Search
from teacher_run import LEDGER, packet

PRIVATE = Path('output/engine-v25/teacher-private-review.jsonl')
REVIEWS = Path('data/v26-employee-review.sqlite3')


def record(db, case, reviewer, decision, items, explanation, products):
    if (not reviewer.strip() or not explanation.strip()
            or decision not in ('confirm', 'correct', 'reject')
            or bool(items) != (decision != 'reject')):
        raise ValueError('Decision, reviewer, and explanation are required')
    skus = set()
    for item in items:
        sku, count = item['sku'], item['quantity']
        if sku not in products or sku in skus or type(count) is not int or not 1 <= count <= 9999:
            raise ValueError('Invalid, repeated or missing SKU or quantity')
        skus.add(sku)
    with db:
        db.execute('INSERT INTO reviews(case_id,reviewer,decision,items,explanation) VALUES (?,?,?,?,?)',
                   (case, reviewer, decision, json.dumps(items), explanation))


def setup(db):
    db.execute('CREATE TABLE IF NOT EXISTS reviews (case_id TEXT, reviewer TEXT, decision TEXT, '
               'items TEXT, explanation TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)')


def show_items(items, products):
    for item in items:
        print(f"  {item['quantity']} × {products[item['sku']]['name']}  [{item['sku']}]")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewer', required=True)
    parser.add_argument('--case')
    args = parser.parse_args()
    requests = {r['id']: r for r in packet()}
    if args.case and args.case not in requests:
        parser.error('Unknown case ID')
    oracle = {r['id']: r['verification_evidence']['expected']
              for r in map(json.loads, PRIVATE.read_text().splitlines())}
    os.umask(0o077)
    index = Search.load()
    proposals = {}
    if LEDGER.exists():
        with closing(sqlite3.connect(LEDGER.resolve().as_uri()+'?mode=ro', uri=True)) as db:
            proposals = dict(db.execute("SELECT id,proposal FROM attempts WHERE state='pending_review'"))
    with closing(sqlite3.connect(REVIEWS)) as db:
        setup(db)
        for case in ([args.case] if args.case else requests):
            row = requests[case]
            previous = db.execute('SELECT decision FROM reviews WHERE case_id=? AND reviewer=? '
                                  'ORDER BY rowid DESC LIMIT 1', (case,args.reviewer)).fetchone()
            print(f"\n{case} — {row['request']}\nExpression à vérifier — {row['focus_expression']}")
            if previous:
                print(f"Dernière décision de ce relecteur — {previous[0]}")
            print('Interprétation de référence historique, à vérifier')
            show_items(oracle[case], index.products)
            if case in proposals:
                print('Proposition linguistique du modèle, en attente de vérification')
                print(proposals[case])
            try:
                while True:
                    answer = input('[c] Confirmer  [m] Modifier  [r] Rejeter  [s] Passer  [q] Quitter > ').strip()
                    if answer in ('q', 's'):
                        break
                    if answer not in ('c','m','r'):
                        continue
                    items = oracle[case] if answer == 'c' else []
                    if answer == 'm':
                        query = input('Rechercher au catalogue (facultatif) > ').strip()
                        if query:
                            for item in index.find(query,limit=8)['items']:
                                print(f"  [{item['sku']}] {item['name']}")
                        try:
                            items = [{'sku': sku.strip(), 'quantity': int(count)}
                                     for sku, count in (part.split('=') for part in
                                                        input('Saisir SKU=quantité, séparés par des virgules > ').split(','))]
                        except ValueError:
                            print('Format invalide.')
                            continue
                    try:
                        record(db, case, args.reviewer, {'c':'confirm','m':'correct','r':'reject'}[answer],
                               items, input('Justification de la décision > '), index.products)
                    except ValueError as error:
                        print(error)
                        continue
                    print('Décision enregistrée.')
                    break
                if answer == 'q':
                    return
            except (EOFError, KeyboardInterrupt):
                return


if __name__ == '__main__':
    main()
