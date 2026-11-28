"""Run one anonymized V2.5 acceptance case in a disposable simulated workspace."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from catalogue import Search, connect, migrate
from coverage_language import CoverageInterpreter
from server import EMPTY, SimulatedOrders, save_workspace, validate_state
from transactional_language import ConversationDraft


def review_order(draft, catalogue):
    cart = draft.review(draft.revision)
    with TemporaryDirectory() as directory:
        path = Path(directory)/'simulated.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, db:
            db.execute("INSERT INTO workspaces(token) VALUES ('acceptance-case')")
            state = validate_state({**EMPTY, 'cart':cart}, catalogue, EMPTY)
            save_workspace(db, 'acceptance-case', 0, state)
            identifier = SimulatedOrders.confirm(db, 'acceptance-case', 1, catalogue, conversational=True)
            snapshot, = db.execute('SELECT lines FROM simulated_orders WHERE id=?',
                                   (identifier,)).fetchone()
            return {line['sku']:line['quantity'] for line in json.loads(snapshot)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path, help='One input-only JSON object with id and input')
    parser.add_argument('observation', type=Path, help='New output file for this case')
    parser.add_argument('--accuracy-candidate', action='store_true')
    args = parser.parse_args()
    case = json.loads(args.request.read_text())
    if set(case) != {'id','input'} or args.observation.exists():
        parser.error('Provide input-only data and a new observation file')
    index = Search.load()
    engine = CoverageInterpreter(index)
    arm = 'v25'
    if args.accuracy_candidate:
        from accuracy_resolution import AccuracyInterpreter
        engine = AccuracyInterpreter(index)
        arm = 'candidate'
    draft = ConversationDraft(engine)
    started = perf_counter()
    draft.submit(case['input'], 0)
    confirmed = False
    cart = {}
    while True:
        for number, row in enumerate(draft.rows, 1):
            choices = ', '.join(f"{product['name']} [{product['sku']}]" for product in row['items'])
            print(number, row['query'], row['quantity'], row.get('pending') or '', choices)
            if row.get('correction'):
                print(row['correction']['message'])
        command = input('[t] Message [c] Choix explicite [r] Préciser correction '
                        '[w] Retirer correction [v] Confirmer simulation [q] Terminer sans confirmer > ')
        try:
            if command == 't':
                draft.submit(input('Message > '), draft.revision)
            elif command == 'c':
                number = int(input('Numéro de demande > '))
                if not 1 <= number <= len(draft.rows):
                    raise ValueError('Demande introuvable')
                row = draft.rows[number-1]
                draft.choose(row.get('intention_span', row['product_span']),
                             input('SKU > ').strip(), int(input('Quantité > ')), draft.revision)
            elif command == 'r':
                draft.recover(draft.revision, input('Correction précisée > '))
            elif command == 'w':
                draft.recover(draft.revision)
            elif command == 'v':
                proposed = draft.review(draft.revision)
                print('Brouillon à confirmer', proposed)
                if input('Saisissez SIMULER pour confirmer > ') == 'SIMULER':
                    cart = review_order(draft, index.products)
                    confirmed = True
                    break
            elif command == 'q':
                break
        except ValueError as error:
            print(error)
    duration = round(perf_counter()-started, 3)
    necessary = int(input('Clarifications nécessaires observées > '))
    unnecessary = int(input('Clarifications superflues observées > '))
    if min(necessary, unnecessary) < 0:
        parser.error('Clarification counts must be nonnegative')
    with args.observation.open('x') as stream:
        json.dump({'id':case['id'], arm:{'cart':cart, 'simulated_confirmed':confirmed,
                   'preparation_seconds':duration, 'necessary_clarifications':necessary,
                   'unnecessary_clarifications':unnecessary}}, stream)
        stream.write('\n')


if __name__ == '__main__':
    main()
