"""Phase 8 learning experiment. Writes only to an isolated temporary SQLite database."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import Mock

from catalogue import ROOT, Search, connect, migrate
from interpretation_provider import ProviderConfig, route_interpretation
from learning import LearnedIndex, catalogue_version, propose, review

TEACHING = [
    ('alias', 'sabon nvobkk', '2102', 'Bghit 5 sabon nvobkk', 5),
    ('description', 'gel moussan cervaa', '108393', '3 gel moussan cervaa', 3),
]
VARIATIONS = [
    ('3tini 12 sabon nvobkk', '2102', 12, 'customer-b'),
    ('Je voudrais trois SABON NVOBKK.', '2102', 3, 'customer-a'),
    ('20 x sabon nvobkk', '2102', 20, 'customer-c'),
    ('gel moussan cervaa : 9', '108393', 9, 'customer-c'),
    ('3tini sept gel moussan cervaa', '108393', 7, 'customer-b'),
    ('Bonjour, je voudrais 2 gel moussan cervaa.', '108393', 2, 'customer-d'),
]


def exact(lines, sku, count):
    return (len(lines) == 1 and lines[0]['total'] == 1 and lines[0]['items'][0]['sku'] == sku
            and lines[0]['quantity'] == count and not lines[0]['pending'])


def timings(index, db, revision, fixture, learned):
    samples = []
    for _ in range(3):
        for row in fixture:
            start = perf_counter()
            if learned:
                LearnedIndex(index, db, revision, 'customer-a').interpret(row['input'])
            else:
                index.interpret(row['input'])
            samples.append((perf_counter() - start) * 1000)
    return [round(median(samples), 3), round(sorted(samples)[int(len(samples) * .95) - 1], 3)]


def main():
    index = Search.load()
    revision = catalogue_version(index)
    provider = Mock()
    provider.propose.side_effect = AssertionError('External provider disabled')
    fixture = [json.loads(line) for line in
               (ROOT/'tests/fixtures/natural-language-oracle-v2.jsonl').read_text().splitlines()]
    with TemporaryDirectory() as directory:
        path = Path(directory)/'evaluate.db'
        migrate(path)
        with closing(connect(path)) as db, db:
            for kind, expression, sku, source, _ in TEACHING:
                assert index.interpret(source)[0]['total'] == 0
                rule = propose(db, index, revision, kind, expression, sku, 'employee',
                               'Synthetic reviewer mapping for code-path evaluation')
                review(db, index, revision, rule, 'approve', 'evaluation', 'Predeclared synthetic oracle')
            comparable = LearnedIndex(index, db, revision, 'customer-a')
            assert all(index.interpret(row['input']) == comparable.interpret(row['input']) for row in fixture)
            repeat = [(text, sku, quantity, owner)
                      for _, _, sku, text, quantity in TEACHING
                      for owner in ('customer-a', 'customer-b')]
            outcomes = {}
            for group, scenarios in [('exact_repeat', repeat), ('generalized', VARIATIONS)]:
                counts = Counter()
                for text, sku, quantity, owner in scenarios:
                    counts['before'] += exact(index.interpret(text), sku, quantity)
                    result = route_interpretation(LearnedIndex(index, db, revision, owner), text,
                                                  ProviderConfig('hybrid'), provider)
                    counts['after'] += exact(result['lines'], sku, quantity)
                    counts['configured_routes_bypassed'] += bool(result.get('learned_bypass'))
                outcomes[group] = dict(counts,total=len(scenarios))
            provider.propose.assert_not_called()
            print(json.dumps({
                **outcomes, 'provider_attempts':provider.propose.call_count,
                'frozen_regression':dict(Counter(row['split'] for row in fixture)),
                'frozen_changed_projections':0,
                'baseline_median_p95_ms':timings(index, db, revision, fixture, False),
                'learning_median_p95_ms':timings(index, db, revision, fixture, True)
            }, indent=2))


if __name__ == '__main__':
    main()
