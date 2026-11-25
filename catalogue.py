import argparse
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal
from difflib import SequenceMatcher
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'express.sqlite3'
EXCLUDED = {'SKU_TEST_1', 'SKU_TEST_1-2'}
ALIASES = {
    'shp': 'shampooing', 'shampoing': 'shampooing', 'bad': 'brosse dents',
    'soft': 'souple', 'antichute': 'anti chute', 'seringues': 'seringue',
    'huiles': 'huile', 'khder': 'vert',
    'cystifane': 'cystiphane', 'eucern': 'eucerin',
}
STOP = {'a','de','du','des','la','le','les','un','une','pour','bghit','dak','li','dyal','salam'}
MEASURE = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(ml|cc|kg|mg|g|l|%)(?!\w)')
NUMBER = re.compile(r'^[0-9]')

def normalize(value):
    value = ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                    if not unicodedata.combining(c))
    value = re.sub(r'(?<=\d),(?=\d)', '.', value)
    value = value.replace('واقي الشمس', 'solaire').replace('ecran solaire', 'solaire')
    def unit(match):
        amount, suffix = match.groups()
        amount = Decimal(amount)
        if suffix in {'l', 'kg'}:
            amount *= 1000
        suffix = {'l': 'ml', 'cc': 'ml', 'kg': 'g'}.get(suffix, suffix)
        return f' {format(amount.normalize(), "f")}{suffix} '
    value = MEASURE.sub(unit, value)
    value = re.sub(r'\bspf\s*(\d+)(\s*\+)?', lambda m: f' spf{m[1]}{"plus" if m[2] else ""} ', value)
    tokens = re.findall(r'\d+(?:\.\d+)?[a-z%]*|[^\W\d_]+', value)
    return ' '.join(part for token in tokens if token not in STOP
                    for part in ALIASES.get(token, token).split())

def connect(path=DB):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def migrate(path=DB):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(connect(path)) as db, db:
        if db.execute('PRAGMA user_version').fetchone()[0] < 1:
            db.executescript('BEGIN;\n' + (ROOT / 'migrations/001.sql').read_text() +
                             '\nPRAGMA user_version=1; COMMIT;')
        db.execute('PRAGMA journal_mode=WAL')

def read_source(path):
    raw = path.read_bytes()
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    if next(reader, None) != ['SKU', 'Name']:
        raise ValueError('Expected exactly SKU,Name')
    seen, rows, errors = set(), [], []
    for line, row in enumerate(reader, 2):
        if len(row) != 2 or any(not field.strip() or '\x00' in field for field in row):
            errors.append(f'Record {line}: invalid SKU or name')
            continue
        sku, name = row
        if sku in seen:
            errors.append(f'Record {line}: duplicate SKU')
        seen.add(sku)
        rows.append((line, sku, name))
    if errors or not rows:
        raise ValueError('\n'.join(errors[:30]) or 'Empty export')
    return hashlib.sha256(raw).hexdigest(), rows

def import_source(source, path=DB):
    digest, rows = read_source(source)
    migrate(path)
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM imports WHERE digest=?', (digest,)).fetchone():
            return False
        db.execute('INSERT INTO imports(digest,filename) VALUES (?,?)', (digest, source.name))
        db.executemany('INSERT INTO source_rows VALUES (?,?,?,?)',
                       ((digest, line, sku, name) for line, sku, name in rows))
        db.execute('UPDATE products SET visible=0')
        db.executemany('INSERT INTO products VALUES (?,?,?) ON CONFLICT(sku) DO UPDATE '
                       'SET name=excluded.name,visible=excluded.visible',
                       ((sku, name, sku not in EXCLUDED) for _, sku, name in rows))
        db.executemany('INSERT INTO search_names VALUES (?,?) ON CONFLICT(sku) DO UPDATE '
                       'SET normalized=excluded.normalized',
                       ((sku, normalize(name)) for _, sku, name in rows))
    return True

class Search:
    def __init__(self, rows, fuzzy=True):
        self.products = {}
        self.tokens = defaultdict(set)
        self.names = {}
        self.measure_numbers = defaultdict(set)
        self.fuzzy = fuzzy
        self.groups = Counter(row['name'] for row in rows)
        for row in rows:
            sku, name, normalized = row['sku'], row['name'], row['normalized']
            self.products[sku] = {'sku': sku, 'name': name, 'duplicate': self.groups[name] > 1}
            self.names[sku] = normalized
            for token in set(normalized.split()):
                self.tokens[token].add(sku)
                amount = re.fullmatch(r'(\d+(?:\.\d+)?)(?:ml|mg|g|%)', token)
                if amount:
                    self.measure_numbers[amount[1]].add(sku)
        self.by_length = defaultdict(list)
        for token in self.tokens:
            self.by_length[len(token)].append(token)

    @classmethod
    def load(cls, path=DB, **kwargs):
        with closing(connect(path)) as db:
            return cls(db.execute('SELECT sku,name,normalized FROM products JOIN search_names '
                                  'USING(sku) WHERE visible=1 ORDER BY sku').fetchall(), **kwargs)

    def alternatives(self, token):
        matches = {token: 4} if token in self.tokens else {}
        if NUMBER.match(token) or (token.startswith('spf') and token[3:4].isdigit()):
            return matches
        if len(token) >= 3:
            matches.update({word: 2 for word in self.tokens if word.startswith(token) and word != token})
        if self.fuzzy and not matches and len(token) >= 5:
            for length in range(len(token)-2, len(token)+3):
                for word in self.by_length[length]:
                    if word[0] == token[0] and SequenceMatcher(None, token, word).ratio() >= .78:
                        matches[word] = 1
        return matches

    def find(self, raw, limit=25, offset=0):
        if raw in self.products:
            return {'status': 'exact', 'total': 1, 'items': [self.products[raw]]}
        query = raw.strip()
        if query in self.products:
            return {'status': 'exact', 'total': 1, 'items': [self.products[query]]}
        normalized = normalize(query)
        terms = list(dict.fromkeys(normalized.split()))
        scores = {}
        candidates = None
        for term in terms:
            component = {}
            for word, weight in self.alternatives(term).items():
                for sku in self.tokens[word]:
                    component[sku] = max(weight, component.get(sku, 0))
            if re.fullmatch(r'\d+(?:\.\d+)?', term):
                for sku in self.measure_numbers.get(term, ()):
                    component.setdefault(sku, 1)
            candidates = set(component) if candidates is None else candidates.intersection(component)
            for sku in candidates:
                scores[sku] = scores.get(sku, 0) + component[sku]
            if not candidates:
                break
        def rank(sku):
            name = self.names[sku]
            return (name != normalized, -scores[sku], len(name.split()), name, sku)
        matches = sorted(candidates or (), key=rank)
        exact_names = [sku for sku in matches if self.names[sku] == normalized]
        status = 'none'
        if matches:
            status = 'ambiguous' if len(matches) > 1 and len(exact_names) != 1 else 'candidate'
        return {'status': status, 'total': len(matches),
                'items': [self.products[sku] for sku in matches[offset:offset+limit]]}

    def interpret(self, value):
        result = []
        for line in value.splitlines():
            query = line.strip()
            if not query:
                continue
            quantity = None
            suffix = re.fullmatch(r'(.+?)\s*(?:\s+[x×]\s*|:\s*)([+-]?\d+)', query, re.I)
            prefix = re.fullmatch(r'([+-]?\d+)\s+(?:[x×]\s+)?(.+)', query, re.I)
            explicit_prefix = re.match(r'^[+-]?\d+\s+[x×]\s+', query, re.I)
            if prefix and explicit_prefix:
                quantity, query = prefix.groups()
            elif suffix:
                query, quantity = suffix.groups()
            elif query not in self.products and prefix:
                quantity, query = prefix.groups()
            result.append({'original': line, 'query': query.strip(),
                           'quantity': int(quantity) if quantity and len(quantity) <= 5 else None,
                           **self.find(query.strip(), limit=8)})
        return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    digest, rows = read_source(args.source)
    names = Counter(name for _, _, name in rows)
    print(json.dumps({
        'sha256': digest, 'rows': len(rows), 'unique_skus': len({sku for _, sku, _ in rows}),
        'missing_skus': 0, 'missing_names': 0,
        'leading_zero': sum(sku.startswith('0') for _, sku, _ in rows),
        'excluded': [sku for _, sku, _ in rows if sku in EXCLUDED],
        'duplicate_groups': sum(n > 1 for n in names.values()),
        'duplicate_rows': sum(n for n in names.values() if n > 1),
        'imported': import_source(args.source),
    }, indent=2))
