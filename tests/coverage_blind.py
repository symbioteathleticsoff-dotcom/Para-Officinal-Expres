"""Predict with input-only files and score in the independent label workspace."""
import argparse
from collections import Counter
import json
from pathlib import Path

from catalogue import Search
from coverage_language import CoverageInterpreter
from customer_accuracy import evaluate
from transactional_blind import sealed
from transactional_language import TransactionalInterpreter


def predict(inputs, digest, predictions):
    cases = sealed(inputs, digest)
    index = Search.load()
    arms = {'v24': TransactionalInterpreter(index), 'v25': CoverageInterpreter(index)}
    result = {}
    for identifier, case in cases.items():
        if set(case) != {'id', 'input'}:
            raise ValueError('Prediction inputs must contain only id and input')
        result[identifier] = {name: engine.interpret(case['input']) for name, engine in arms.items()}
    with predictions.open('x') as stream:
        json.dump({'input_sha256': digest, 'cases': result}, stream, ensure_ascii=False)


def score(inputs, digest, predictions, labels, labels_digest, synthetic):
    cases = sealed(inputs, digest)
    answers = sealed(labels, labels_digest)
    predicted = json.loads(predictions.read_text())
    rows = predicted['cases']
    if predicted['input_sha256'] != digest or set(rows) != set(cases) or set(answers) != set(cases):
        raise ValueError('Input, prediction and label IDs must match')
    if not synthetic and (len(answers) < 50 or any(
            row.get('provenance') != 'employee_verified' or not row.get('reviewer')
            for row in answers.values())):
        raise ValueError('Employee scoring requires at least 50 independently reviewed cases')
    metrics = {arm: Counter() for arm in ('v24', 'v25')}
    for identifier, case in cases.items():
        fixture = {**case, 'expected': answers[identifier]['expected']}
        for arm in metrics:
            metrics[arm].update(evaluate(fixture, rows[identifier][arm])[0])
    print(json.dumps({'case_count': len(cases), 'synthetic': synthetic, 'metrics': metrics}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(required=True, dest='mode')
    for mode in ('predict', 'score'):
        action = subparsers.add_parser(mode)
        action.add_argument('inputs', type=Path)
        action.add_argument('input_digest')
        action.add_argument('predictions', type=Path)
    action.add_argument('labels', type=Path)
    action.add_argument('labels_digest')
    action.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    if args.mode == 'predict':
        predict(args.inputs, args.input_digest, args.predictions)
    else:
        score(args.inputs, args.input_digest, args.predictions, args.labels, args.labels_digest, args.synthetic)


if __name__ == '__main__':
    main()
