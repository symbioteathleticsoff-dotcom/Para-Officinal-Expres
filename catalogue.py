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

import order_language as language
from order_graph import project_allocations, project_explicit_repeat
from order_state import DraftState, Operation, contextual_operation

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'express.sqlite3'
EXCLUDED = {'SKU_TEST_1', 'SKU_TEST_1-2'}
ALIASES = {
    'deodorant': 'deo', 'deodorants': 'deo',
    'shp': 'shampooing', 'bad': 'brosse dents',
    'soft': 'souple', 'antichute': 'anti chute', 'seringues': 'seringue',
    'huiles': 'huile', 'lavantes': 'lavante', 'lotions': 'lotion', 'khder': 'vert',
    'sabon': 'savon', 'savons': 'savon', 'shampoings': 'shampooing', 'shampoing': 'shampooing',
    'shampooings': 'shampooing', 'dentifrices': 'dentifrice', 'brosses': 'brosse',
    'gels': 'gel', 'mains': 'main', 'antibacterien': 'anti bacterien',
    'antibacteriens': 'anti bacterien', 'biberon': 'bib', 'biberons': 'bib',
    'bandes': 'bande', 'levres': 'levre', 'masques': 'masque', 'maskat': 'masque', 'maska': 'masque',
    'bleues': 'bleu', 'sticks': 'stick', 'imperfections': 'imperfection',
    'sondes': 'sonde', 'poudres': 'poudre', 'hydroalcoolique': 'hydro alcolique',
    'mte99eb': 'perfore', 'byed': 'blanc',
    'لوسيون': 'lotion', 'سيستيفان': 'cystiphane', 'مينوكسيديل': 'minoxidil', 'كوندور': 'condor',
    'perfores': 'perfore', 'zit': 'huile',
    'ydin': 'main', 'idin': 'main', 'lidin': 'main', 'lydin': 'main',
    'rjlin': 'pied', 'rejlin': 'pied', 'rjel': 'pied', 'pieds': 'pied',
    'صابون': 'savon', 'الصابون': 'savon', 'نوفوباك': 'novobac',
    'اورياج': 'uriage', 'يورياج': 'uriage', 'سيرافي': 'cerave',
    'كريم': 'creme', 'اليدين': 'main', 'يدين': 'main',
    'سيرينغ': 'seringue', 'سيرنج': 'seringue', 'cystifane': 'cystiphane', 'eucern': 'eucerin',
}
SOURCE_BRANDS = frozenset({
    'cerave', 'uriage', 'bioderma', 'eucerin', 'isdin', 'vaseline', 'novobac', 'vichy',
    'cystiphane', 'medisafe', 'sterifil', 'arnixx', 'minoxipharm',
})
STOP = {'sur','calibre','en','avec','taille','numero','f','a','de','du','des','la','le','les','un','une','pour','bghit','dak','li','dyal','ديال','salam'}
MEASURE = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(litres?|ml|cc|cl|kg|mg|g|l|%)(?!\w)')
ATTACHED_VOLUME_BRAND = re.compile(
    r'(\d\s*ml)(?=(?:' + '|'.join(sorted(SOURCE_BRANDS)) + r')\b)')
NUMBER = re.compile(r'^[0-9]')

def normalize(value):
    value = ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                    if not unicodedata.combining(c))
    value = value.translate(language.DIGITS).replace('ـ', '').replace('ڤ', 'ف')
    value = re.sub(r'\b(?:نوفو|نوو)\s+با?ك\b', 'نوفوباك', value)
    value = re.sub(r'(?<=\d),(?=\d)', '.', value)
    value = re.sub(r'\bampoules?\s*[x×]\s*(\d+)\s*(?:ampoules?\s*)?[x×]\s*'
                   r'(\d+(?:\.\d+)?)\s*(ml)\b', r'ampoules x \1 ampoules x \2 \3', value)
    value = re.sub(r"\b(?:le litre|d['’]un litre)\b", '1 l', value)
    value = re.sub(r"\b[dl](?:['’]|4(?=[a-z]{4,}\b))(?=\w)", '', value)
    value = value.replace('واقي الشمس', 'solaire').replace('ecran solaire', 'solaire')
    value = re.sub(r'\bla\s+roche[- ]posay(?=\s+uv\s*m[ui]ne\b)', 'anthelios', value)
    value = re.sub(r'\buv\s*m[ui]ne\b', 'uvmune', value)
    value = re.sub(r"\b(?:jouj|deux)\s+(?:o|w|et)\s+(?:noss|demi)\s+(?=ml|cc)", '2.5 ', value)
    value = re.sub(r"\b(?:noss|demi|نصف)\s+(?=ml\b)", '0.5 ', value)
    value = re.sub(r"\b(?:le litre|d['’]un litre)\b", '1 l', value)
    value = re.sub(r'\bmetres?\b', 'm', value)
    value = re.sub(r'\bcentimetres?\b', 'cm', value)
    value = re.sub(r'(?<=\d)\s*(cm|mm|m)\b', r'\1', value)
    value = re.sub(r'(?<=[\d])\s*[x×]\s*(?=\d)', ' ', value)
    value = re.sub(r'(?<=\dm)\s*(?:sur|par|x|×)\s*(?=\d)', ' ', value)
    value = re.sub(r'\b(?:w|o|ou)\s+(?=noss\b)', '', value)
    value = re.sub(r'\b(?:huile|zit)\s+(?:(?:de|dyal)\s+)?(?:ghssoul|douche)\b',
                   'huile lavante', value)
    value = re.sub(r'\bزيت\s+((?:[^\W\d_]+\s+){0,2}?)(?:لل?دوش|الدوش|دوش)\b',
                   r'huile lavante \1', value)
    value = re.sub(r'\b(?:li\s+fihom|fihom)\b', '', value)
    value = re.sub(r'\bbrosse\s+snan\b', 'brosse dents', value)
    value = re.sub(r'\b(?:avec|a)\s+poignee\b', 'pogne', value)
    value = re.sub(r'\b(?:khmsa|khamsa|jouj)\s+f\s+lmya\b',
                   lambda match: '2%' if match[0].startswith('jouj') else '5%',value)
    value = re.sub(r'\b(\d+)\s*(?:gr|g)\b', r'\1g', value)
    value = re.sub(r'(?<=\d)\s*(مل|لتر)\b',
                   lambda match: ' ml' if match[1] == 'مل' else ' l', value)
    def unit(match):
        amount, suffix = match.groups()
        if suffix.startswith("litre"):
            suffix = "l"
        amount = Decimal(amount)
        if suffix in {'l', 'kg'}:
            amount *= 1000
        if suffix == 'cl':
            amount *= 10
        suffix = {'l': 'ml', 'cc': 'ml', 'cl': 'ml', 'kg': 'g'}.get(suffix, suffix)
        return f' {format(amount.normalize(), "f")}{suffix} '
    value = MEASURE.sub(unit, ATTACHED_VOLUME_BRAND.sub(r'\1 ', value))
    value = re.sub(r'\bmulti[\s-]+protection\b', 'multiprotection', value)
    value = re.sub(r'(\bcicalfate\s+multiprotection\s+)50\s*\+', r'\1spf 50+', value)
    value = re.sub(r'\bspf\s*(\d+)(\s*\+)?', lambda m: f' spf{m[1]}{"plus" if m[2] else ""} ', value)
    value = re.sub(r'\bmte99eb\b', 'perfore', value)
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
        version = db.execute('PRAGMA user_version').fetchone()[0]
        for target in range(version+1,6):
            filename = f'{target:03}.sql'
            db.executescript('BEGIN;\n' + (ROOT / 'migrations' / filename).read_text() +
                             f'\nPRAGMA user_version={target}; COMMIT;')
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

def refresh_search_names(path=DB):
    """Update derived values when the application starts with new normalization rules."""
    with closing(connect(path)) as db, db:
        rows = db.execute('SELECT sku,name,normalized FROM products JOIN search_names USING(sku)')
        changes = []
        for row in rows:
            normalized = normalize(row['name'])
            if normalized != row['normalized']:
                changes.append((normalized, row['sku']))
        db.executemany('UPDATE search_names SET normalized=? WHERE sku=?', changes)


class Search:
    def __init__(self, rows, fuzzy=True, recovery=True):
        self.products = {}
        self.tokens = defaultdict(set)
        self.names = {}
        self.measure_numbers = defaultdict(set)
        self.fuzzy = fuzzy
        self.recovery = recovery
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

    normalize_query = staticmethod(normalize)

    def find(self, raw, limit=25, offset=0, use_catalogue_aliases=True, allow_sku=True, recover=True):
        if allow_sku and raw in self.products:
            return {'status': 'exact', 'total': 1, 'items': [self.products[raw]]}
        query = raw.strip()
        if allow_sku and query in self.products:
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
        if not matches and use_catalogue_aliases:
            terms_set = set(terms)
            # Alternate descriptions for names present in the supplied catalogue.
            replacement = None
            if {'cerave', 'gel', 'acne'} <= terms_set:
                replacement = re.sub(r'\bacne\b', 'anti imperfection', normalized)
            elif {'vaseline', 'baume', 'levre', 'nature'} <= terms_set:
                replacement = re.sub(r'\bnature\b', 'original', normalized)
            if replacement:
                return self.find(replacement, limit, offset, use_catalogue_aliases=False, allow_sku=allow_sku)
        if not matches and self.recovery and recover:
            repaired = self.repair_query(query)
            if repaired and repaired != query:
                recovered = self.find(repaired, limit, offset, use_catalogue_aliases,
                                      allow_sku=False, recover=False)
                if recovered['total']:
                    verified = recovered['total'] == len(recovered['items']) == 1 and self.exact_mustela_alias(
                        query, recovered['items'][0]['sku'])
                    return {**recovered,'review_required':not verified,'retrieval':'query_repair'}
            candidates = self.recover_spelling(terms)
            if candidates:
                return {'status':'ambiguous' if len(candidates)>1 else 'candidate',
                        'total':len(candidates),'items':[self.products[sku] for sku in candidates[offset:offset+limit]],
                        'review_required':True,'retrieval':'character_recovery'}
        exact_names = [sku for sku in matches if self.names[sku] == normalized]
        status = 'none'
        if matches:
            status = 'ambiguous' if len(matches) > 1 and len(exact_names) != 1 else 'candidate'
        return {'status': status, 'total': len(matches),
                'items': [self.products[sku] for sku in matches[offset:offset+limit]]}

    def closest_order_products(self, query):
        # Bare ratings such as "50+" can be shorthand for an SPF value.
        expanded = re.sub(r'(?<![\w.])(?:15|20|25|30|50)\s*\+(?!\w)',
                          lambda match: 'SPF ' + match[0], query, flags=re.I)
        if expanded != query and not re.search(r'\bspf\s*\d', query, re.I):
            rating_match = self.find(expanded, limit=5, allow_sku=False, recover=False)
            if rating_match['items']:
                return rating_match['items']

        # Customers often call Cicaplast's B5 balm a cream.
        if {'cicaplast', 'creme'} <= set(normalize(query).split()):
            balm = re.sub(r'\bcr[eèé]me\b', 'baume', query, flags=re.I)
            items = self.find(balm, limit=5, allow_sku=False, recover=False)['items']
            if items:
                return items

        terms = set(normalize(query).split())
        required = {term for term in terms if NUMBER.match(term) or re.match(r'spf\d', term)}
        # Keep the explicit format and require multiple shared name words.
        # Very common words give little evidence on their own.
        evidence = {term for term in terms - required if term in self.tokens}
        candidates = set().union(*(self.tokens[term] for term in evidence))
        ranked = []
        for sku in candidates:
            name_terms = set(self.names[sku].split())
            shared = evidence & name_terms
            if (len(shared) < 2 or len(shared) + len(required) < len(terms) - 1
                    or not required <= name_terms):
                continue
            ranked.append((-len(shared), sum(len(self.tokens[term]) for term in shared),
                           len(name_terms - terms), sku))
        if ranked:
            return [self.products[sku] for *_, sku in sorted(ranked)[:5]]

        # An unlabelled number at the end may be a size or a count. Retry
        # the name while keeping any explicitly labelled measurements.
        name = re.sub(r'(?:\s+\d{1,4})+[.!?]?\s*$', '', query)
        if (name != query and len(normalize(name).split()) >= 2
                and not re.search(r'\b(?:spf|x|pack\s+de|bo[iî]te\s+de)$|×$', name, re.I)):
            return self.find(name, limit=5, allow_sku=False, recover=False)['items']
        return []

    @staticmethod
    def mustela_alias(query):
        if re.search(r'\bmustela\b', query, re.I):
            return re.sub(r'\bb[ée]b[ée]\b', 'BB', query, flags=re.I)
        return query

    def exact_mustela_alias(self, query, sku):
        return self.unique_mustela_alias(query) == sku

    def unique_mustela_alias(self, query):
        alias = self.mustela_alias(query)
        normalized = normalize(alias)
        words = sorted(normalized.split())
        optional_bb = (len(words) == 3 and {'mustela', 'savon'}.issubset(words)
                       and any(re.fullmatch(r'\d+(?:\.\d+)?g', word) for word in words))
        if alias == query and not optional_bb:
            return None
        pool = set.intersection(*(self.tokens.get(word, set()) for word in words))
        titles = [words, sorted([*words, 'bb'])] if optional_bb else [words]
        matches = [sku for sku in pool if sorted(self.names[sku].split()) in titles]
        if len(matches) == 1 and not self.products[matches[0]]['duplicate']:
            return matches[0]
        return None

    @staticmethod
    def repair_query(query):
        # These spans carry purchasing intent, not product attributes.
        query = re.sub(r"^quantit[eé]\s+(?:à|a)\s+(?:confirmer|d[eé]terminer)\s+pour\s+",'',query,flags=re.I)
        query = re.sub(r"\s+(?:ila\s+kayn|pour l['’]instant|bla ma tzid chi 7aja)\b.*$",'',query,flags=re.I)
        query = re.sub(r"\s+[àa]\s+livrer\s+le\b.*$",'',query,flags=re.I)
        query = re.sub(r"\s+[àa]\s+\d+(?:[.,]\d+)?\s+(?:dh|mad)\b.*$",'',query,flags=re.I)
        # A measurement heading is redundant when both dimensions are explicit.
        if sum(role['role'] == 'dimension' for role in language.numeric_roles(query)) >= 2:
            query = re.sub(r'\bdimensions?\s*:?', '', query, flags=re.I)
        query = re.sub(r"^commande(?:\s+n[o°]?\s*\d+\s*:)?\s+",'',query,flags=re.I)
        # Preserve an explicit duration while recovering a spaced catalogue notation.
        query = re.sub(r'\b(\d{1,3})h\b',r'\1 h',query,flags=re.I)
        # These catalogue abbreviations are attested in the corresponding named ranges.
        query = Search.mustela_alias(query)
        if re.search(r'\buriage\b', query, re.I):
            query = re.sub(r'\bpremi(?:er|[eè]re)\b', '1ER', query, flags=re.I)
        return query.strip()

    def recover_spelling(self, terms):
        # Replace at most one unknown alphabetic word. Every other term and
        # every explicit numeric attribute must occur in the original name.
        missing = [term for term in terms if term not in self.tokens]
        if len(missing) != 1 or len(terms) < 3 or not missing[0].isalpha() or len(missing[0]) < 5:
            return []
        unknown = missing[0]
        known = [self.tokens[term] for term in terms if term != unknown]
        anchor = set.intersection(*known) if known else set()
        if not anchor or len(anchor) > 100:
            return []
        scored = []
        for sku in anchor:
            variants = set(self.names[sku].split()) - set(terms)
            score = max((SequenceMatcher(None, word, unknown).ratio() for word in variants
                         if word.isalpha() and abs(len(word)-len(unknown)) <= 2),default=0)
            if score >= .8:
                scored.append((score,sku))
        return [sku for _,sku in sorted(scored,key=lambda result:(-result[0],result[1]))]

    def split_counted_products(self, query):
        """Split adjacent quantity–product pairs when the catalogue supports every line."""
        if (len(query) > 240
                or language.pending_reason(query) or re.search(r'\s[+−-]\s+\d', query)
                or any(role['role'] == 'discount' for role in language.numeric_roles(query))):
            return []
        starts = [0, *(match.start() for match in re.finditer(r'(?<=\s)\d{1,4}\s+(?=\D)', query))]
        if len(starts) < 2:
            return []
        _, product, layout = language.quantity_and_product(query)
        if layout not in (None, 'prefix') or self.find(self.product_query(product), limit=1,
                                          allow_sku=False, recover=False)['total']:
            return []
        ends = [*starts[1:], len(query)]
        paths = {len(query): []}
        for start in reversed(starts):
            for end in reversed(ends):
                if end <= start or end not in paths or (start == 0 and end == len(query)):
                    continue
                part = query[start:end].strip()
                count, product, layout = language.quantity_and_product(part)
                counted = layout == 'prefix' and count
                initial_name = start == 0 and layout is None and len(normalize(product).split()) >= 2
                if not (counted or initial_name):
                    continue
                name = self.product_query(product)
                if (self.find(name, limit=1, allow_sku=False, recover=False)['total']
                        or self.closest_order_products(name)):
                    paths[start] = [part, *paths[end]]
                    break
        return paths.get(0, [])

    def interpret(self, value, learned_resolver=None):
        each = language.EACH_PREFIX.fullmatch(language.LEAD.sub('', language.normalize_input(value).strip()))
        shared_quantity = language.amount(each[1]) if each else None
        fragments = []
        uncounted_starts = set()
        for original, query in language.fragments(each[2] if each else value):
            parts = self.split_counted_products(query) if not each else []
            if parts:
                if language.quantity_and_product(parts[0])[2] is None:
                    uncounted_starts.add(len(fragments))
                fragments.extend((part, part) for part in parts)
            else:
                fragments.append((original, query))
        # Apply a shared count only to an explicitly scoped plain list.
        if each and any(language.quantity_and_product(query)[2] or language.pending_reason(query)
                        or contextual_operation(query, original) for original, query in fragments):
            shared_quantity = None
        if len(fragments) > 120 or any(len(query) > 240 for _, query in fragments):
            raise ValueError('Order exceeds line limits')
        draft = DraftState(normalize)
        result = draft.rows
        for position, (original, query) in enumerate(fragments):
            query = language.DECORATION.sub('', query)
            pending = language.pending_reason(query)
            operation = contextual_operation(query, original) if pending is None else None
            if operation:
                if draft.edit(operation):
                    continue
                pending = 'clarification'
            if pending is None and draft.subtract_repeat(query, original):
                continue
            if pending is None and re.search(r'\s[-−]\s+\d',query) and not language.dash_list_entry(query):
                pending = 'clarification'
                if result and result[-1]['pending'] is None:
                    result[-1]['pending'] = 'clarification'
            edit = language.EDIT.fullmatch(query)
            bare = language.BARE_COUNT.fullmatch(query)
            previous = result[-1] if result else None
            folded = language.fold(query)
            # A bare rejected count describes the preceding request and does
            # not introduce another product. An equal count needs clarification.
            rejected_count = re.fullmatch(r'(?:machi|ماشي|pas)\s+(.+?)[.!?]*', folded)
            if previous and rejected_count and language.BARE_COUNT.fullmatch(rejected_count[1]):
                rejected = language.amount(rejected_count[1])
                if previous['quantity'] is not None and not previous['pending'] and rejected is not None:
                    previous['original'] += ', ' + original
                    if previous['quantity'] == rejected:
                        previous['pending'] = 'clarification'
                        previous['quantity'] = None
                    continue
            # A standalone format can confirm the preceding SKU only when it
            # agrees with the sole already identified reference and adds no count.
            if (previous and not pending and not previous['pending'] and not previous.get('review_required')
                    and previous['total'] == len(previous['items']) == 1 and previous['quantity']
                    and re.fullmatch(r'\d+(?:[.,]\d+)?\s*(?:ml|cc|cl|l|litres?)\.?', folded)
                    and not any(attr['role']=='volume' for attr in previous['numeric_attributes'])):
                measurement = normalize(query)
                sku = previous['items'][0]['sku']
                if measurement in self.names[sku].split():
                    previous['original'] += ', ' + original
                    previous['query'] += ' ' + query
                    previous['numeric_attributes'].extend(language.numeric_roles(query))
                    continue
            if folded in {'inverse les quantites','double les deux quantites'}:
                if len(result) == 2 and all(
                    row['total'] == 1 and not row['pending'] and row['quantity'] is not None
                    and 1 <= row['quantity'] <= 9999 for row in result
                ):
                    first, second = (row['quantity'] for row in result)
                    updated = (second, first) if folded.startswith('inverse') else (first*2, second*2)
                    if max(updated) <= 9999:
                        for row, new_quantity in zip(result, updated):
                            row['quantity'] = new_quantity
                        continue
                pending = 'clarification'
            if folded.startswith(('annule tout','annule la commande entiere')):
                for row in result:
                    row['pending'] = 'cancelled'
                    row['quantity'] = 0
                remainder = re.split(r'\b(?:et garde|garde)\s+(?:seulement\s+)?',query,maxsplit=1,flags=re.I)
                if len(remainder) == 1:
                    continue
                query = remainder[1]
                edit = bare = None
            if pending and edit and previous and previous['pending'] is None:
                previous['pending'] = 'clarification'
            if pending is None and (edit or (bare and previous and query.casefold().startswith(('quantit', 'qte')))):
                if self.apply_edit(draft, original, query, edit, bare):
                    continue
                if previous:
                    previous['pending'] = 'clarification'
                pending = 'clarification'
            uncertain = language.UNCERTAIN_PREFIX.fullmatch(query)
            if uncertain:
                quantity, product, layout = None, uncertain['product'], None
            else:
                quantity, product, layout = language.quantity_and_product(query)
            if each and not layout and not uncertain and not pending and not operation:
                quantity = shared_quantity
                if shared_quantity is not None and shared_quantity > 0:
                    original = f'{each[1]} de chaque : {original}'
            if previous and re.match(r'^la\s+(?=\d)',query,re.I):
                previous['pending'] = 'clarification'
                pending = 'clarification'
            if bare and previous and self.apply_edit(draft, original, query, None, bare, missing_only=True):
                continue
            if query in self.products:
                quantity, product, layout = None, query, None
            if layout == 'compact' and product[0].isdigit():
                product = query
                quantity = None
            if previous and pending is None and quantity is not None and re.fullmatch(
                r'(?:m[eê]me(?: produit)?|(?:du )?m[eê]me produit|khra mno|autres pour compl[eé]ter|(?:أ|ا)خرى بحالها)', product,re.I
            ) and previous['total'] == 1 and not previous['pending'] and previous['quantity'] is not None:
                if previous['quantity'] + quantity <= 9999:
                    previous['quantity'] += quantity
                    continue
                pending = 'invalid_quantity'
            if product.isdecimal() and previous and quantity is not None and previous['total'] == 1:
                prior = previous['items'][0]['name']
                pack = re.search(r'\bX\s*(\d+)\s+UNITES?\b',prior,re.I)
                if pack and not previous['pending'] and previous['query'] not in self.products:
                    product = prior[:pack.start(1)] + product + prior[pack.end(1):]
            explicit_sku = product in self.products and bool(re.match(r'^\d+\s+[x×]\s+',query,re.I))
            if product.isdecimal() and (previous or pending) and not explicit_sku:
                pending = pending or 'clarification'
            if layout and (quantity is None or not 1 <= quantity <= 9999):
                pending = pending or 'invalid_quantity'
            if re.match(r'^[+-]?\d+(?:[.,]\d+|e[+-]?\d+)\s+', query, re.I) and not (
                language.MEASURE_PREFIX.match(re.split(r'\s+',query,maxsplit=1)[1])
            ):
                pending = pending or 'invalid_quantity'
            if layout == 'suffix' and re.search(r'\s[x×]\s*\d+$', query, re.I):
                if self.find(query, limit=1)['total']:
                    quantity, product = None, query
            if layout == 'suffix' and re.search(r'\b(?:bo[iî]tes?|packs?|paquets?|lingettes|masques?)\b', product,re.I):
                if self.find(query,limit=1)['total']:
                    quantity, product = None, query
                elif language.PREFIX.fullmatch(query):
                    prefix = language.PREFIX.fullmatch(query)
                    quantity, product = language.amount(prefix[1]), prefix[3]
            if re.fullmatch(r'(?:packs?|paquets?)\s+seulement',product,re.I) and previous and (
                previous['total'] == 1 and previous['quantity'] is None and not previous['pending']
            ) and quantity is not None and 1 <= quantity <= 9999:
                previous['quantity'] = quantity
                continue
            if re.fullmatch(r'(?:bo[iî]tes?|packs?|paquets?)(?:\s+seulement)?',product,re.I):
                pending = pending or 'clarification'
            exclusion = language.EXCLUSION.search(product)
            if exclusion:
                product = product[:exclusion.start()].rstrip()
            product_terms = self.product_query(product)
            if len(normalize(product_terms).split()) < 2 and (previous or pending) and re.search(
                r'\d|^(?:bo[iî]tes?|packs?|paquets?|rayon|r[eé]serve)$', product_terms,re.I
            ) and product_terms not in self.products:
                pending = pending or 'clarification'
            family = normalize(product_terms)
            limit = max(8, len(self.tokens[family])) if family in SOURCE_BRANDS else 8
            match = self.find(product_terms, limit=25 if exclusion else limit)
            if (language.dash_list_entry(query) and not pending and not exclusion
                    and 1 < match['total'] == len(match['items'])):
                # A complete product title can identify the standalone item
                # even when catalogue search also finds bundles containing it.
                title = normalize(self.mustela_alias(product_terms))
                exact = [item for item in match['items'] if self.names[item['sku']] == title]
                if (len(exact) == 1 and not exact[0]['duplicate'] and all(
                        item == exact[0] or re.match(r'^(?:supp\s+)?(?:promo|coffret|pack)\b', self.names[item['sku']])
                        for item in match['items'])):
                    match = {**match,'items':exact,'total':1,'status':'candidate','review_required':False}
            if (learned_resolver and not match['total'] and not pending and not exclusion
                    and not edit and not bare and not language.numeric_roles(product)):
                learned = learned_resolver(product)
                if learned:
                    match = learned
            if not match['total'] and quantity is None and not pending and not exclusion:
                tail = re.fullmatch(r'(.+?)\s+(\d{1,4})', product_terms, re.I)
                if tail and 1 <= int(tail[2]):
                    head = tail[1]
                    terms = normalize(head).split()
                    dimensions = sum(role['role'] == 'dimension' for role in language.numeric_roles(head))
                    implicit_measure = terms and terms[-1].isdecimal() and sum(
                        term.isalpha() for term in terms
                    ) >= 2
                    plain_name = (len(terms) >= 2 and all(term.isalpha() for term in terms)
                                  and terms[-1] not in {'spf', 'x', 'pack', 'boite'}
                                  and head[-1].isalpha())
                    family = terms[0] if len(terms) == 1 and terms[0] in SOURCE_BRANDS else None
                    if dimensions >= 2 or implicit_measure or plain_name or family:
                        limit = max(8, len(self.tokens[family])) if family else 8
                        recovered = self.find(head, limit=limit, allow_sku=False)
                        if implicit_measure:
                            measured = self.measure_numbers.get(terms[-1], set())
                            items = [item for item in recovered['items'] if item['sku'] in measured]
                            if recovered['total'] == len(recovered['items']):
                                recovered.update(items=items, total=len(items))
                            else:
                                recovered['total'] = 0
                        if recovered['total']:
                            quantity, product = int(tail[2]), head
                            retrieval = ('dimension_count_review' if dimensions >= 2 else
                                         'format_count_review' if implicit_measure else 'name_count_review')
                            match = {**recovered, 'review_required': True, 'retrieval': retrieval}
            if pending and (product_terms.isdecimal() or not product_terms):
                match = {'status':'none','total':0,'items':[]}
            if exclusion:
                excluded = normalize(exclusion[1]).split()
                if len(excluded) == 1 and excluded[0].isdigit():
                    filtered = [item for item in match['items'] if item['sku'] not in
                                self.measure_numbers.get(excluded[0],set())]
                elif excluded:
                    marker = ' ' + ' '.join(excluded) + ' '
                    filtered = [item for item in match['items']
                                if marker not in ' ' + self.names[item['sku']] + ' ']
                else:
                    filtered = []
                if not filtered or match['total'] > len(match['items']):
                    pending = pending or 'clarification'
                match = {**match,'items':filtered[:8],'total':len(filtered),
                         'status':'ambiguous' if len(filtered) > 1 else 'candidate' if filtered else 'none'}
            if (quantity is None and not pending and match['total']
                    and re.match(language.TRANSCRIBED_REQUEST + r'\s', original, re.I)):
                pending = 'clarification'
            if position in uncounted_starts and quantity is None:
                pending = pending or 'clarification'
            if pending in {'information','exclusion'}:
                quantity = None
            draft.append({'original':original, 'query':product, 'quantity':quantity,
                           'pending':pending,
                           'intention_kind':'note' if edit or operation or bare or pending in {'information','exclusion'} else 'product',
                           'numeric_attributes':language.numeric_roles(product), **match})
        return project_explicit_repeat(self, value, project_allocations(result))

    @staticmethod
    def product_query(product):
        product = re.sub(r"\b(?:pack|paquet|bo[iî]te)s?\s+(?:de\s+)?(?=\d)", '', product, flags=re.I)
        product = re.sub(r"\bbo[iî]tes?\s+(?:de\s+)?(?=\w)", '', product, flags=re.I)
        product = re.sub(r'\b(?:chacune|chacun|standard|normal|simple|seul|seule)\b', '', product, flags=re.I)
        product = re.sub(r"^\s*(?:packs?|rouleaux?|bidons?)\s+(?:de\s+|d[’'])?", '', product, flags=re.I)
        product = re.sub(r"(?<=\d)\s+unit[eé]s?\b", '', product, flags=re.I)
        product = re.sub(r'\bcentim[eè]tres?\b', 'cm', product, flags=re.I)
        product = re.sub(r'\bm[eè]tres?\b', 'm', product, flags=re.I)
        return product.strip()

    @staticmethod
    def apply_edit(draft, source, query, edit, bare, missing_only=False):
        previous = draft.rows[-1] if draft.rows else None
        if not previous:
            return False
        current = previous['quantity']
        if missing_only and (current is not None or not previous['items']):
            return False
        verb = edit['verb'].casefold() if edit else ''
        rest = edit['rest'].strip() if edit else query
        rest = re.sub(r'^(?:sam[7h]i|ghi|ghir|seulement)\s+','',rest,flags=re.I)
        rest = re.sub(r'(?:^|\s+)(?:finalement|seulement|safi|mno)$','',rest,flags=re.I)
        count = language.BARE_COUNT.fullmatch(rest) if edit else bare
        if verb.startswith(('7yed','7yd')) and not rest:
            updated = 0
        elif count:
            delta = language.amount(count[1])
            if delta is None or delta < 0:
                return False
            if verb in {'zidhom','zidou'} and current is not None:
                updated = current + delta
            elif verb.startswith(('na9si','n9es','7yed','7yd','retire','enl','supprime')) and current is not None:
                updated = current - delta
            elif verb in {'','la dir','dir','garde','finalement','non','pardon'}:
                updated = delta
            else:
                return False
        else:
            return False
        if not 0 <= updated <= 9999:
            return False
        return draft.edit(Operation('set',source,updated,target_id=previous['mention_id']))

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
