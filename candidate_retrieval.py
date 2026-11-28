"""Local candidate discovery and independent, source-grounded eligibility."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import re
import sqlite3
from threading import Lock

from catalogue import SOURCE_BRANDS, normalize
from order_language import fold, numeric_roles

VOCABULARY = {
    'brand': SOURCE_BRANDS | {'condor', 'novophane', 'sediplast', 'select', 'bd', 'saugella', 'mustela', 'vichy', 'nuxe', 'svr', 'tepe', 'dawlico'},
    'category': {'savon', 'gel', 'lotion', 'shampooing', 'seringue', 'sonde', 'creme',
                 'masque', 'bande', 'lingette', 'lingettes', 'huile', 'dentifrice', 'spray', 'stick'},
    'range': {'anti pigment', 'anti imperfection', 'anti chute', 'energisants', 'energisant'},
    'tint': {'teinte', 'invisible', 'blanc', 'beige', 'dore', 'doree', 'rose', 'rouge'},
    'packaging': {'flacon', 'tube', 'coffret', 'sachet', 'promo', 'standard'},
}
NUMERIC = {'volume', 'weight', 'dimension', 'concentration', 'spf', 'pack', 'gauge'}


@dataclass(frozen=True)
class Constraint:
    role: str
    value: str
    source: str
    excluded: bool = False


def attributes(text):
    # Keep original evidence and separate it from lookup normalization.
    exclusions = re.split(r'\b(?:sans|sauf|machi|bla|pas\s+de)\s+', text, maxsplit=1, flags=re.I)
    for i, span in enumerate(exclusions):
        normalized = ' ' + normalize(span) + ' '
        for role, vocabulary in VOCABULARY.items():
            for value in sorted(vocabulary):
                if ' ' + value + ' ' in normalized:
                    value = 'lingette' if value == 'lingettes' else value
                    yield Constraint(role, value, span.strip(), bool(i))
        spaced = re.sub(r'(?<=\d)([x×])(?=\d)|(?<=\w)([x×])(?=\d)', r' \1\2 ', span, flags=re.I)
        for item in numeric_roles(spaced):
            role, source = item['role'], item['text']
            if role in NUMERIC:
                value = normalize(source)
                if role == 'pack':
                    value = re.search(r'\d+', value)[0]
                yield Constraint(role, value, source, bool(i))
        # Catalogue phrasing and customer phrasing can omit the hyphen.
        if not i and re.search(r'\bstandard\b', fold(span)):
            yield Constraint('packaging', 'promo', span.strip(), True)


def validate(constraints, facts):
    """Unknown metadata remains unknown, including unverified exclusions."""
    assessed = []
    for constraint in constraints:
        values = facts.get(constraint.role, ())
        if constraint.excluded:
            status = ('MATCH' if '!' + constraint.value in values else
                      'CONTRADICTION' if constraint.value in values else
                      'MATCH' if constraint.role == 'tint' and constraint.value == 'teinte'
                      and 'invisible' in values else 'UNKNOWN')
        elif constraint.value in values and '!' + constraint.value in values:
            status = 'UNKNOWN'
        elif constraint.value in values:
            status = 'MATCH'
        elif values and constraint.role in NUMERIC | {'brand', 'category', 'tint'}:
            status = 'CONTRADICTION'
        else:
            status = 'UNKNOWN'
        assessed.append((constraint, status))
    return assessed


def catalogue_facts(name):
    return facts_from(attributes(name))


def facts_from(constraints):
    facts = defaultdict(set)
    for attr in constraints:
        facts[attr.role].add(('!' if attr.excluded else '') + attr.value)
    return facts


def learned_constraints_supported(expression, name):
    # Descriptive terms may be the learned vocabulary. Explicit identity and
    # variant constraints still require evidence from the current catalogue.
    decisions = validate(attributes(expression), catalogue_facts(name))
    return all(status == 'MATCH' or (status == 'UNKNOWN' and c.role == 'category' and not c.excluded)
               for c, status in decisions)


class Retrieval:
    """In-memory experimental index. Approximate candidates always require review."""
    def __init__(self, index, shared=False):
        self.index = index
        self.lock = Lock()
        self.db = sqlite3.connect(':memory:', check_same_thread=not shared)
        self.db.execute('CREATE VIRTUAL TABLE titles USING fts5(sku UNINDEXED, title)')
        self.db.executemany('INSERT INTO titles VALUES (?,?)', index.names.items())
        self.facts = {}
        self.evidence = {}
        for sku, product in index.products.items():
            self.evidence[sku] = tuple(attributes(product['name']))
            self.facts[sku] = facts_from(self.evidence[sku])

    def close(self):
        self.db.close()

    def broad(self, text, limit=40):
        terms = sorted(set(normalize(text).split()))
        query = ' OR '.join('"' + term.replace('"', '""') + '"' for term in terms)
        if not query:
            return []
        with self.lock:
            return [sku for (sku,) in self.db.execute(
                'SELECT sku FROM titles WHERE titles MATCH ? ORDER BY rank,sku LIMIT ?', (query, limit)
            )]

    def retrieve(self, expression, query=None, learned=()):
        constraints = tuple(attributes(expression))
        query = expression if query is None else query
        lexical = [item['sku'] for item in self.index.find(query,limit=40,allow_sku=False)['items']]
        broad = self.broad(query)
        scores = Counter()
        for weight, ranking in ((2,lexical), (1,broad), (2,learned)):
            for rank, sku in enumerate(ranking, 1):
                if sku in self.facts:
                    scores[sku] += weight / (60 + rank)
        groups = {'eligible':[], 'unknown':[], 'contradictory':[]}
        for sku in sorted(scores, key=lambda sku: (-scores[sku],sku)):
            decisions = validate(constraints, self.facts[sku])
            statuses = {status for _, status in decisions}
            group = ('contradictory' if 'CONTRADICTION' in statuses else
                     'eligible' if statuses == {'MATCH'} else 'unknown')
            groups[group].append({'sku':sku, 'review_required':True,
                                  'assessment':decisions, 'duplicate':self.index.products[sku]['duplicate']})
        return {**groups, 'lexical':lexical, 'bm25':broad}
