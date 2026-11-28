"""Opt-in structured ordering for both customer entry points."""
import re
from threading import Lock

from candidate_retrieval import Retrieval, attributes, catalogue_facts, validate
from catalogue import normalize
from contextual_language import EDIT_PREFIX
from conversational_accuracy import CLOSING, PURCHASE_LEAD, ConversationalAccuracy
from coverage_language import INTENT
from experimental_language import CONDITION, EDIT, NEGATIVE, NONORDER, Span, UNICODE_NUMBERS, quantity
from generalization_language import DELIVERY_NOTE, HEADER, HEADER_START, LEAD, GeneralDecoder
from order_language import ALTERNATIVE, ASK, NEGATION, UNSAFE_CONTEXT, fold, redact
from transactional_language import SIGNAL
from product_identification import identify


COUNT = r'(?P<count>[0-9]{1,5})'
PRODUCT = r'(?P<product>[^\W\d_].*)'
PREFIX = re.compile(COUNT + r'\s*[x×]\s*' + PRODUCT, re.I)
SUFFIX = re.compile(r'(?P<product>.+?)(?P<separator>\s*[-–—:]\s*|\s+[x×]\s*|\s*×\s*)' + COUNT, re.I)
INVALID_SUFFIX = re.compile(r'(?P<product>.+?)(?:\s*[:]\s*|\s+[-–—x×]\s*|--|[-–—:]\s*(?=[+-]?\d))'
                            r'(?P<tail>[+-]?\d+(?:[.,]\d+)?|\?)?$', re.I)
FIELDS = re.compile(r'[^\r\n;؛]+')
COMMA = re.compile(r'(?<!\d)[,،，]|[,،，](?!\d)')
WHITESPACE = ' \t\r\n'
BRACKETS = re.compile(r'\([^()]*\)|\[[^\[\]]*\]')
COMMAND = re.compile(r"^(?:zid\b|zidli\b|ajoute[rz]?\b|rajoute[rz]?\b|annule\b|"
                     r"retire[rz]?\b|hiyed\b|enleve\b|supprime\b|confirm\w*\b|"
                     r"valide[rz]?\b|recommande\b)", re.I)
RANGE_END = re.compile(r'(?:^|\s)\d+(?:[.,]\d+)?$')
INNER_ORDER = re.compile(r'[,:]\s*\d+\s+(?:et|w|و|ou)\s+|\s+(?:et|w|و|ou)\s+\d', re.I)


def product_start(text):
    for pattern in (PURCHASE_LEAD, LEAD):
        match = pattern.match(fold(text))
        if match and fold(text[:match.end()]) == match[0]:
            return match.end()
    return 0


def binding(source, span, titles):
    text = span.text(source)
    lead = product_start(text)
    text = text[lead:].translate(UNICODE_NUMBERS)
    if titles(text):
        return None
    prefix, suffix = PREFIX.fullmatch(text), SUFFIX.fullmatch(text)
    if prefix and suffix:
        if not titles(prefix['product']) or titles(suffix['product']):
            return None
        suffix = None
    match = prefix or suffix
    if not match:
        return None
    product = match['product'].strip()
    if not re.search(r'[^\W\d_]', product) or INNER_ORDER.search(product):
        return None
    if match.re is SUFFIX:
        marker = match['separator'].strip().lower()
        if (product.endswith(('-', '–', '—', ':')) or re.search(r'\s[x×]$', product, re.I)
                or (marker != ':' and RANGE_END.search(product)
                    and (marker in ('x','×') or not match['separator'].startswith(' ')))):
            return None
    start = span.start + lead
    return (Span(start+match.start('product'), start+match.end('product')).stripped(source, WHITESPACE),
            Span(start+match.start('count'), start+match.end('count')),
            quantity(match['count']))


class StructuredLineDecoder(GeneralDecoder):
    def __init__(self, engine, index):
        super().__init__(engine)
        self.index = index

    def lookup(self, wording, allow_sku=False):
        # Each batch owns its catalogue wrapper and resolves each source line once.
        query = wording.translate(UNICODE_NUMBERS)
        ordinary = self.index.find(query, limit=8, allow_sku=allow_sku)
        resolve = getattr(self.index, 'resolve_structured', None)
        return (resolve(query) or ordinary) if resolve and not ordinary['total'] else ordinary


def malformed_quantity(text, titles):
    match = INVALID_SUFFIX.fullmatch(text.translate(UNICODE_NUMBERS))
    if match and not titles(text) and not quantity(match['tail'] or ''):
        return match
    return None


def split(source, titles):
    for field in FIELDS.finditer(source):
        span = Span(*field.span()).stripped(source, WHITESPACE)
        bound = binding(source, span, titles)
        if titles(span.text(source)) or (bound and titles(bound[0].text(source))):
            # A catalogue title containing punctuation wins over a split.
            yield span
            continue
        protected = [match.span() for match in BRACKETS.finditer(field[0])]
        start = span.start
        commas = list(COMMA.finditer(field[0].translate(UNICODE_NUMBERS)))
        for i, delimiter in enumerate(commas):
            if any(left < delimiter.start() < right for left, right in protected):
                continue
            position = field.start() + delimiter.start()
            entry = Span(start, position).stripped(source, WHITESPACE)
            entry_text = entry.text(source)
            explicit = binding(source, entry, titles) or malformed_quantity(entry_text, titles)
            next_end = field.start()+commas[i+1].start() if i+1<len(commas) else span.end
            next_entry = Span(position+1, next_end).stripped(source, WHITESPACE)
            following = binding(source, next_entry, titles) if not explicit and titles(entry_text) else None
            left = tuple(c for c in attributes(entry_text) if not c.excluded)
            right = tuple(c for c in attributes(next_entry.text(source)) if not c.excluded)
            left_brands = {c.value for c in left if c.role == 'brand'}
            right_brands = {c.value for c in right if c.role == 'brand'}
            separate_brands = (len(left_brands) == len(right_brands) == 1 and left_brands != right_brands
                               and all(any(c.role == 'category' for c in side) for side in (left, right)))
            if explicit or separate_brands or (following and titles(following[0].text(source))):
                yield entry
                start = position + 1
        remaining = Span(start, span.end).stripped(source, WHITESPACE)
        if remaining.start != remaining.end:
            yield remaining


class SharedRetrieval:
    def __init__(self, index):
        self.index = index
        self.lock = Lock()
        self.retrieval = None

    def retrieve(self, query):
        with self.lock:
            if self.retrieval is None:
                self.retrieval = Retrieval(self.index, shared=True)
            retrieval = self.retrieval
        return retrieval.retrieve(query)

    def close(self):
        if self.retrieval:
            self.retrieval.close()


class StructuredOrders:
    # Only catalogue state is shared. Decoder, learned rules and rows belong
    # to the individual request. The server replaces the catalogue on restart.
    def __init__(self, index):
        self.engine = ConversationalAccuracy(index)
        self.engine.retrieval = SharedRetrieval(index)

    def __call__(self, index, text):
        return structured_input(index, text, engine=self.engine)

    def close(self):
        self.engine.close()


def structured_input(index, text, engine=None):
    source = redact(text)
    # Exact whole-title evidence protects numeric suffixes used in names or packs.
    if not re.search(r'[\n;؛:×,،，]|\s[xX]\s*\d|\d\s*[xX]|[-–—]\s*\d',
                     source.translate(UNICODE_NUMBERS)):
        return None
    owned = engine is None
    engine = engine or ConversationalAccuracy(index)
    decoder = StructuredLineDecoder(engine,index)
    titles = lambda value: normalize(value) in engine.resolver.titles
    try:
        entries = []
        for span in split(source,titles):
            text = span.text(source)
            folded = fold(text)
            if (CLOSING.fullmatch(folded) or DELIVERY_NOTE.fullmatch(folded)
                    or (not entries and folded.endswith(':') and HEADER_START.match(folded)
                        and HEADER.search(folded))):
                continue
            if (any(pattern.match(folded) for pattern in (COMMAND, EDIT, EDIT_PREFIX, SIGNAL,
                                                          INTENT, NONORDER, ASK, NEGATION))
                    or any(pattern.search(folded) for pattern in (CONDITION, ALTERNATIVE, UNSAFE_CONTEXT))):
                return None
            entries.append((span, binding(source,span,titles)))
        branded_list = len(entries) > 1 and any(separator in source for separator in ',،，') and all(
            {c.role for c in attributes(span.text(source)) if not c.excluded} >= {'brand','category'}
            for span,_ in entries)
        if not (branded_list or any(bound or malformed_quantity(span.text(source), titles) for span,bound in entries) or
                entries and all(titles(span.text(source)) for span,_ in entries)):
            return None
        rows = []
        for span,bound in entries:
            malformed = None
            if bound:
                product,count,value = bound
            else:
                malformed = malformed_quantity(span.text(source), titles)
                product = Span(span.start,span.start+malformed.end('product')).stripped(source, WHITESPACE) if malformed else span
                count = value = None
            row = decoder.proposal(source, span, product, count, value, None, 3.5).row
            if value is None and (bound or malformed):
                row['quantity_invalid'] = True
            # Duplicate titles must be selectable explicitly through both
            # review UIs. Review-required retains the existing no-preselect gate.
            if row.get('pending') == 'clarification' and row.get('review_required'):
                row['pending'] = None
            rows.append(row)
        resolved = engine._finish(rows)
        selected = set()
        for position,row in enumerate(resolved):
            if row['quantity'] is not None:
                row = engine.exact_intrinsic_residual(source,row)
            item, _ = engine.resolver.evidence(row)
            proof = row.get('resolution_evidence')
            constraints = tuple(attributes(row['query']))
            compatible = [candidate for candidate in row['items']
                          if not any(result == 'CONTRADICTION' for _,result in
                                     validate(constraints, catalogue_facts(candidate['name'])))]
            rejected = len(row['items']) - len(compatible)
            row = {**row,'items':compatible}
            if rejected:
                row.update(total=row['total']-rejected,
                           review_required=True)
            if (not item and not row.get('learned_rule') and proof != 'literal_intrinsic_residual' and
                    (proof != 'unique_full_title_token_equivalence' or NEGATIVE.search(fold(row['query'])))):
                row['review_required'] = True
            if row['quantity'] is None:
                row['review_required'] = True
            if len(row['items']) == 1 and row['items'][0]['sku'] in selected:
                row.update(duplicate_request=True, review_required=True)
            identify(index, row)
            if len(row['items']) == 1 and not row.get('review_required'):
                selected.add(row['items'][0]['sku'])
            row['structured'] = True
            resolved[position] = row
        return resolved
    finally:
        if owned:
            engine.close()
