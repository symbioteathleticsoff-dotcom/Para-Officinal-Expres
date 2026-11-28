"""Replay prewritten synthetic clarification responses through simulated confirmation."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalogue import Search, connect, migrate
from contextual_eval import OUT, compare_rows
from contextual_language import ContextInterpreter
from customer_accuracy import active
from dual_language import eligible
from product_resolution import ProductResolver, literal_title
from server import EMPTY, SimulatedOrders, save_workspace, validate_state


def assisted(engine, case, products, db, token):
    # The synthetic follow-up is an explicit revised request. Manual actions
    # reference currently displayed candidates, with a separate count if needed.
    rows = active(engine.interpret(case.get('follow_up') or case['input']))
    choices = {literal_title(action['query']): action for action in case['choices']}
    cart, pending = {}, 0
    for row in rows:
        action = choices.pop(literal_title(row['query']), None)
        if action:
            sku, quantity = action['sku'], action.get('quantity') or row['quantity']
            if sku not in {item['sku'] for item in row['items']}:
                pending += 1
                continue
        elif eligible(row):
            sku, quantity = row['items'][0]['sku'], row['quantity']
        else:
            pending += 1
            continue
        if sku in cart or type(quantity) is not int or not 1 <= quantity <= 9999:
            pending += 1
            continue
        cart[sku] = quantity
    pending += len(choices)
    actions = len(case['choices']) + bool(case.get('follow_up'))
    if pending or not cart:
        return {'complete': False, 'unresolved_rows': pending, 'scripted_interactions': actions}
    db.execute('INSERT INTO workspaces(token) VALUES (?)', (token,))
    save_workspace(db, token, 0, validate_state({**EMPTY, 'cart': cart}, products, EMPTY))
    identifier = SimulatedOrders.confirm(db, token, 1, products, conversational=True)
    snapshot, = db.execute('SELECT lines FROM simulated_orders WHERE id=?', (identifier,)).fetchone()
    final = {item['sku']: item['quantity'] for item in json.loads(snapshot)}
    return {'complete': final == case['final_cart'], 'unresolved_rows': 0,
            'scripted_interactions': actions, 'confirmed_cart': final}


def main():
    path = Path('tests/fixtures/engine-v23-synthetic.jsonl')
    data = path.read_bytes()
    if sha256(data).hexdigest() != path.with_suffix('.sha256').read_text().split()[0]:
        raise ValueError('Synthetic fixture fingerprint mismatch')
    cases = [json.loads(line) for line in data.splitlines()]
    index = Search.load()
    arms = {'v22': ProductResolver(index), 'v23': ContextInterpreter(index)}
    with TemporaryDirectory() as temp:
        path = Path(temp)/'assisted.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, db, (OUT/'synthetic-assisted.jsonl').open('w') as output:
            for case in cases:
                first_pass = compare_rows(case, {name: arm.interpret(case['input'])
                                                 for name, arm in arms.items()}, True)
                result = {name: assisted(arm, case, index.products, db, f"{name}-{case['id']}")
                          for name, arm in arms.items()}
                print(json.dumps({'id': case['id'], 'first_pass': first_pass, 'assisted': result}),
                      file=output)


if __name__ == '__main__':
    main()
