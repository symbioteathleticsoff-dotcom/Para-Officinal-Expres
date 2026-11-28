"""Sealed synthetic prediction and simulated multi-turn evaluation."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalogue import Search, connect, migrate
from coverage_eval import OUT
from coverage_language import CoverageInterpreter
from customer_accuracy import evaluate
from transactional_language import ConversationDraft, TransactionalInterpreter
from transactional_transfer import apply_steps, load


def main():
    fixtures = Path('tests/fixtures')
    manifest = dict((path, digest) for digest, path in
                    (line.split() for line in (fixtures/'engine-v25-transfer.sha256').read_text().splitlines()))
    inputs = load(fixtures/'engine-v25-transfer-inputs.jsonl', manifest)
    catalogue = Search.load()
    engines = {'v24': TransactionalInterpreter(catalogue), 'v25': CoverageInterpreter(catalogue)}
    predictions = {row['id']: {arm: engine.interpret(row['input']) for arm, engine in engines.items()}
                   for row in inputs}
    (OUT/'transfer-predictions.json').write_text(json.dumps(predictions, ensure_ascii=False)+'\n')
    answers = {row['id']: row for row in load(fixtures/'engine-v25-transfer-labels.jsonl', manifest)}
    with TemporaryDirectory() as temp:
        path = Path(temp)/'review.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, (OUT/'transfer-results.jsonl').open('w') as f:
            for row in inputs:
                identifier = row['id']
                case = {**row, **answers[identifier]}
                first = {arm: evaluate(case, result)[0] for arm, result in predictions[identifier].items()}
                outcomes = {}
                for arm, engine in engines.items():
                    draft = ConversationDraft(engine)
                    draft.submit(row['input'], 0)
                    outcome = apply_steps(draft, case['actions'], db, f'{identifier}-{arm}', catalogue.products)
                    outcome['strict'] = (outcome['confirmed_cart'] == case['final_cart'] and
                                         (case['final_cart'] is not None or bool(outcome['errors'])))
                    outcomes[arm] = outcome
                print(json.dumps({'id': identifier, 'first_pass': first, 'assisted': outcomes}), file=f)


if __name__ == '__main__':
    main()
