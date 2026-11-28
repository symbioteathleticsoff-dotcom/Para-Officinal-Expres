"""Score sealed synthetic inputs and run sequential simulated order scenarios."""
from contextlib import closing
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from catalogue import Search, connect, migrate
from contextual_language import ContextInterpreter
from customer_accuracy import evaluate
from product_resolution import literal_title
from server import EMPTY, SimulatedOrders, save_workspace, validate_state
from transactional_eval import OUT
from transactional_language import ConversationDraft, TransactionalInterpreter

FIXTURES = Path('tests/fixtures')


def load(path, manifest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != manifest[str(path)]:
        raise ValueError('Sealed fixture fingerprint mismatch')
    return list(map(json.loads, data.splitlines()))


def confirm_draft(draft, revision, db, token, catalogue):
    cart = draft.review(revision)
    db.execute('INSERT INTO workspaces(token) VALUES (?)', (token,))
    save_workspace(db, token, 0, validate_state({**EMPTY, 'cart': cart}, catalogue, EMPTY))
    identifier = SimulatedOrders.confirm(db, token, 1, catalogue, conversational=True)
    snapshot, = db.execute('SELECT lines FROM simulated_orders WHERE id=?', (identifier,)).fetchone()
    return {r['sku']: r['quantity'] for r in json.loads(snapshot)}


def apply_steps(draft, steps, db, token, catalogue):
    blocked, corrections, interventions, errors = 0, 0, 0, []
    seen_operations = 0
    for step in steps:
        try:
            if 'submit' in step:
                draft.submit(step['submit'], draft.revision)
            elif 'retry' in step:
                draft.recover(draft.revision, step['retry'])
                interventions += 1
            else:
                action = step['choice']
                row, = [r for r in draft.rows
                        if literal_title(r['query']) == literal_title(action['query'])]
                draft.choose(row.get('intention_span', row['product_span']),
                             action['sku'], action['count'], draft.revision)
                interventions += 1
            operations = sum(len(row.get('operations', [])) for row in draft.rows)
            corrections += max(0, operations - seen_operations)
            seen_operations = operations
            if step.get('block'):
                try:
                    with db:
                        confirm_draft(draft, draft.revision, db, token+'-blocked', catalogue)
                except ValueError:
                    assert db.execute('SELECT count(*) FROM simulated_orders WHERE token=?',
                                      (token+'-blocked',)).fetchone()[0] == 0
                    blocked += 1
                else:
                    errors.append('Expected pending correction to block confirmation')
        except ValueError as error:
            errors.append(str(error))
            break
    result = {'blocked_reviews': blocked, 'applied_corrections': corrections,
              'manual_interventions': interventions, 'errors': errors, 'confirmed_cart': None}
    if not errors:
        try:
            with db:
                result['confirmed_cart'] = confirm_draft(draft, draft.revision, db, token, catalogue)
        except ValueError as error:
            errors.append(str(error))
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = dict((path, digest) for digest, path in
                    (line.split() for line in (FIXTURES/'engine-v24-transfer.sha256').read_text().splitlines()))
    inputs = load(FIXTURES/'engine-v24-transfer-inputs.jsonl', manifest)
    catalogue = Search.load()
    engines = {'v23': ContextInterpreter(catalogue), 'v24': TransactionalInterpreter(catalogue)}
    predictions = {row['id']: {arm: engine.interpret(row['input']) for arm, engine in engines.items()}
                   for row in inputs}
    (OUT/'transfer-predictions.json').write_text(json.dumps(predictions, ensure_ascii=False)+'\n')
    answers = {row['id']: row for row in load(FIXTURES/'engine-v24-transfer-labels.jsonl', manifest)}
    with TemporaryDirectory() as temp:
        path = Path(temp)/'review.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, db, (OUT/'transfer-results.jsonl').open('w') as f:
            for row in inputs:
                identifier = row['id']
                case = {**row, **answers[identifier]}
                first = {arm: evaluate(case, result)[0] for arm, result in predictions[identifier].items()}
                draft = ConversationDraft(engines['v24'])
                draft.submit(row['input'], 0)
                assisted = apply_steps(draft, case['actions'], db, identifier, catalogue.products)
                assisted['strict'] = assisted['confirmed_cart'] == case['final_cart']
                print(json.dumps({'id': identifier, 'first_pass': first, 'assisted': assisted}), file=f)


if __name__ == '__main__':
    main()
