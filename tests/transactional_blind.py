"""Predict with sealed inputs only. Score later in the label custodian's workspace."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from catalogue import Search
from contextual_language import ContextInterpreter
from customer_accuracy import evaluate
from transactional_language import TransactionalInterpreter


def sealed(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Sealed file fingerprint mismatch')
    records = [json.loads(line) for line in data.splitlines()]
    mapping = {row['id']: row for row in records}
    if len(mapping) != len(records) or not mapping:
        raise ValueError('Expected distinct, nonempty case IDs')
    return mapping


def predict(inputs, digest, output):
    cases = sealed(inputs, digest)
    index = Search.load()
    engines = {'v23': ContextInterpreter(index), 'v24': TransactionalInterpreter(index)}
    result = {'input_sha256': digest, 'cases': {}}
    for identifier, case in cases.items():
        if set(case) != {'id', 'input'}:
            raise ValueError('Prediction inputs must contain only id and input')
        result['cases'][identifier] = {
            name: engine.interpret(case['input']) for name, engine in engines.items()}
    with output.open('x') as f:
        json.dump(result, f, ensure_ascii=False)


def score_predictions(predictions, inputs, digest, labels, label_digest, synthetic=False):
    cases = sealed(inputs, digest)
    verified = sealed(labels, label_digest)
    payload = json.loads(predictions.read_text())
    rows = payload['cases']
    if payload['input_sha256'] != digest or set(cases) != set(verified) or set(cases) != set(rows):
        raise ValueError('Prediction, input and label records must identify the same sealed set')
    if not synthetic and (len(verified) < 50 or any(
            row.get('provenance') != 'employee_verified' or not row.get('reviewer')
            for row in verified.values())):
        raise ValueError('Employee evaluation requires at least 50 independently reviewed requests')
    totals = {arm: Counter() for arm in ('v23', 'v24')}
    for identifier in cases:
        target = {**cases[identifier], 'expected': verified[identifier]['expected']}
        for arm in totals:
            totals[arm].update(evaluate(target, rows[identifier][arm])[0])
    return {'provenance': 'synthetic' if synthetic else 'employee_metadata_supplied_by_custodian',
            'case_count': len(cases), 'metrics': totals}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest='mode', required=True)
    for name in ('predict', 'score'):
        command = mode.add_parser(name)
        command.add_argument('inputs', type=Path)
        command.add_argument('input_digest')
        command.add_argument('predictions', type=Path)
    command.add_argument('labels', type=Path)
    command.add_argument('label_digest')
    command.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    if args.mode == 'predict':
        predict(args.inputs, args.input_digest, args.predictions)
    else:
        print(json.dumps(score_predictions(args.predictions, args.inputs, args.input_digest,
                                           args.labels, args.label_digest, args.synthetic), indent=2))
