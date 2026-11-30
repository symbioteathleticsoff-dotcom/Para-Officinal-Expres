"""Conservative catalogue evidence for the opt-in order review."""
from collections import defaultdict
from difflib import SequenceMatcher
import re

from candidate_retrieval import NUMERIC, VOCABULARY, attributes, catalogue_facts, validate
from catalogue import normalize
from product_resolution import literal_title
from visual_catalogue import BRAND_RANGES, add_visual_candidates

BRANDS_BY_LETTERS = defaultdict(set)
for brand in VOCABULARY['brand']:
    if brand.isalpha() and len(brand) >= 5:
        BRANDS_BY_LETTERS[''.join(sorted(brand))].add(brand)

GENERIC = set().union(*(VOCABULARY[key] for key in ('category', 'packaging', 'tint')))
PHONEMES = re.compile(r'ph|ck|qu|[cy]|(.)\1+')
VISUAL_AMBIGUITY = re.compile(r"\b(?:ou|wla|ولا|sans|machi|بلا)\b", re.I)
# Customer spellings and catalogue abbreviations. These rewrite lookup tokens
# only and never select a SKU or change the original request.
REVIEW_SPELLINGS = {
    'aquafor': 'aquaphor',
    'avenn': 'avene',
    'bebe': 'bb',
    'cistifane': 'cystiphane',
    'cicalfat': 'cicalfate',
    'mustilla': 'mustela',
    'thermal': 'thermale',
    'vichi': 'vichy',
    'youcerin': 'eucerin',
}


def sound(word):
    word = PHONEMES.sub(lambda m: m[1] or {'ph':'f','ck':'k','qu':'k','c':'s','y':'i'}[m[0]], word)
    return word.rstrip('eh')


def restrict_explicit_brand(row):
    if row.get('manual_lookup'):
        return
    brands = {c.value for c in attributes(row['query']) if c.role == 'brand' and not c.excluded}
    if len(brands) != 1:
        return
    brand, = brands
    ranges = BRAND_RANGES.get(brand, set())
    cleansing_oil = ' huile lavante ' in f" {normalize(row['query'])} "
    def matches(item):
        name = normalize(item['name'])
        terms = set(name.split())
        if cleansing_oil and ' huile lavante ' not in f' {name} ':
            return False
        return brand in terms or bool(ranges & terms and not (VOCABULARY['brand'] & terms))
    items = [item for item in row['items'] if matches(item)]
    if len(items) == len(row['items']):
        return
    row.update(total=row['total'] - (len(row['items']) - len(items)) if items else 0,
               items=items, review_required=True,
               status='ambiguous' if items else 'none')


def refresh_saved_candidates(index, row):
    if (row.get('original_miss') and not row['items']
            and not any(row.get(flag) for flag in ('pending', 'manual_lookup', 'refined',
                                                  'replaces', 'visual', 'learned_rule'))):
        recovered = index.interpret(row['query'])
        if len(recovered) == 1 and not recovered[0].get('pending'):
            line, = recovered
            items = line['items'] or index.closest_order_products(line['query'])
            if items:
                row.update(query=line['query'], items=items, total=line['total'] or len(items),
                           review_required=True)
                if row.get('quantity') is None:
                    row['quantity'] = line['quantity']
    if (row['items'] and row.get('review_required') and row.get('quantity') is None
            and re.search(r'\s+\d{1,4}$', row['query'])
            and not any(row.get(flag) for flag in ('pending', 'manual_lookup', 'refined',
                                                  'replaces', 'visual', 'learned_rule'))):
        recovered = index.interpret(row['query'])
        if len(recovered) == 1:
            line, = recovered
            if (line.get('retrieval') == 'name_count_review'
                    and {item['sku'] for item in line['items']} == {item['sku'] for item in row['items']}):
                row.update(query=line['query'], quantity=line['quantity'])
    restrict_explicit_brand(row)
    if any(item['sku'] == row.get('selected_sku') for item in row['items']):
        return
    if (row.get('visual') and (not row['items'] or 'deo' in normalize(row['query']).split())
            and not any(row.get(flag) for flag in ('pending', 'manual_lookup', 'refined',
                                                   'replaces', 'learned_rule', 'suggested'))):
        proposal = {'query':row['query'], 'intention_kind':'product'}
        add_visual_candidates(index, proposal, strict=True)
        items = proposal.get('items', [])
        recovered_pump = (not row['items'] and items and
                          proposal.get('visual', {}).get('type') == 'pump')
        if recovered_pump or proposal.get('retrieval') == 'deodorant_color_title':
            row.update(items=items, total=proposal['total'],
                       visual=proposal['visual'],
                       visual_supported_skus=[item['sku'] for item in items if item.get('visual_match')],
                       visual_proposed_skus=[item['sku'] for item in items if item.get('visual_compatibility') == 'proposed'],
                       visual_unknown_skus=[item['sku'] for item in items if item.get('visual_compatibility') == 'unknown'])
        return
    if (row['total'] == 1 or not row.get('review_required') or
            any(row.get(flag) for flag in ('pending', 'manual_lookup', 'refined',
                                          'replaces', 'visual', 'learned_rule', 'suggested'))):
        return
    alias_sku = index.unique_mustela_alias(row['query'])
    if alias_sku and (not row['items'] or any(item['sku'] == alias_sku for item in row['items'])):
        row.update(items=[index.products[alias_sku]], total=1)
        return
    query = normalize(row['query'])
    terms = query.split()
    if len(terms) < 2:
        return
    pool = set.intersection(*(set(index.tokens.get(term, ())) for term in terms))
    if row.get('original_miss') and not row['items'] and len(pool) == 1:
        constraints = tuple(attributes(row['query']))
        if ({c.role for c in constraints if not c.excluded} >= {'brand', 'category', 'volume'}
                and not any(c.excluded for c in constraints)):
            sku, = pool
            item = index.products[sku]
            if not item.get('duplicate') and all(
                    result == 'MATCH' for _, result in validate(constraints, catalogue_facts(item['name']))):
                row.update(items=[item], total=1)
                return
    exact = {sku for sku in pool if index.names[sku] == query}
    if len(exact) != 1:
        return
    item = next((item for item in row['items'] if item['sku'] in exact), None)
    if item is None and row.get('original_miss') and not row['items']:
        sku, = exact
        item = index.products[sku]
    if item and not item.get('duplicate'):
        row.update(items=[item], total=1)


def approximate(index, terms):
    # A single misplaced space is recoverable only when the joined token and
    # every remaining term appear in the same catalogue record.
    joined_matches = set()
    for i, (left,right) in enumerate(zip(terms,terms[1:])):
        joined = left+right
        if (left.isalpha() and right.isalpha() and len(joined)>=5 and
                joined in index.tokens and (left not in index.tokens or right not in index.tokens)):
            joined_matches.update(set.intersection(*(set(index.tokens.get(token, ()))
                                  for token in [*terms[:i], joined, *terms[i+2:]])))
    if joined_matches:
        return [(1,sku) for sku in sorted(joined_matches)]
    missing = [word for word in terms if word not in index.tokens]
    if len(missing) != 1:
        return []
    word, = missing
    anchors = set(terms) - {word}
    if not anchors or not word.isalpha() or len(word) < 4:
        return []
    pool = set.intersection(*(set(index.tokens.get(key, ())) for key in anchors))
    # Numeric terms are immutable, and a repair needs independent catalogue evidence.
    scored = []
    for sku in pool:
        words = index.names[sku].split()
        remainder = set(words) - anchors
        joined = {a+b for a,b in zip(words, words[1:]) if a in remainder and b in remainder}
        strength = 0
        for candidate in remainder | joined:
            if not candidate.isalpha() or abs(len(candidate)-len(word)) > 3:
                continue
            a,b = sound(word),sound(candidate)
            similarity = SequenceMatcher(None,a,b,autojunk=False).ratio()
            if similarity >= .80:
                strength = max(strength, similarity)
        if strength:
            scored.append((strength, sku))
    return sorted(scored, key=lambda item:(-item[0], len(index.names[item[1]].split()), item[1]))


def suggest_transposed_brand(index, row, terms):
    if set(terms) & VOCABULARY['brand'] or VISUAL_AMBIGUITY.search(row['query']):
        return False
    repairs = [(position, brand) for position, token in enumerate(terms)
               if token.isalpha() and token not in index.tokens
               for brand in BRANDS_BY_LETTERS.get(''.join(sorted(token)), ())
               if brand in index.tokens]
    if len(repairs) != 1:
        return False
    (position, brand), = repairs
    fields = dict(brand_suggestion=brand.upper(), review_required=True,
                  retrieval='transposed_brand')
    if len(terms) == 1:
        row.update(items=[], total=0, status='none', **fields)
        return True

    # Preserve the source query, including visual terms and numeric measures.
    source_token = next((m for m in re.finditer(r'[^\W\d_]+', row['query'])
                         if normalize(m[0]) == terms[position]), None)
    if source_token is None:
        return False
    query = row['query']
    repaired = query[:source_token.start()] + brand + query[source_token.end():]
    visual = {'query':repaired,'intention_kind':'product'}
    add_visual_candidates(index,visual,strict=True)
    if visual.get('visual'):
        row.update({key:visual[key] for key in ('items','total','status','visual')})
        row.update(fields)
        return True

    terms = set(normalize(repaired).split())
    constraints = tuple(attributes(repaired))
    pool = set.intersection(*(set(index.tokens.get(term, ())) for term in terms))
    candidates = [index.products[sku] for sku in pool if all(
        status == 'MATCH' for _,status in validate(constraints,catalogue_facts(index.products[sku]['name'])))]
    candidates.sort(key=lambda item:(len(index.names[item['sku']].split()),index.names[item['sku']],item['sku']))
    row.update(items=candidates[:8],total=len(candidates),
               status='ambiguous' if len(candidates)>1 else 'candidate' if candidates else 'none',
               **fields)
    return True


def identify(index, row):
    restrict_explicit_brand(row)
    if (row.get('pending') or row.get('intention_kind') != 'product' or
            row.get('correction') or row.get('operations') or row.get('learned_rule')):
        return
    query = row['query']
    alias_sku = index.unique_mustela_alias(query)
    if alias_sku:
        row.update(items=[index.products[alias_sku]], total=1, status='candidate',
                   review_required=bool(row.get('duplicate_request')),
                   resolution_evidence='unique_mustela_catalogue_alias')
        return
    literal = any(literal_title(query) == literal_title(item['name']) for item in row['items'])
    if not literal and not VISUAL_AMBIGUITY.search(query):
        add_visual_candidates(index,row,strict=True)
        if row.get('visual'):
            restrict_explicit_brand(row)
            return
    terms = normalize(query).split()
    if not terms:
        return
    if not literal and suggest_transposed_brand(index,row,terms):
        return
    constraints = tuple(attributes(query))
    def compatible(item):
        return all(status != 'CONTRADICTION' for _,status in
                   validate(constraints,catalogue_facts(item['name'])))
    if not any(normalize(item['name']) == ' '.join(terms) for item in row['items']):
        repaired = [REVIEW_SPELLINGS.get(term, term) for term in terms]
        matches = approximate(index, terms)
        skus = set.intersection(*(set(index.tokens.get(term, ())) for term in repaired))
        if repaired != terms and skus:
            matches = [(1, sku) for sku in sorted(
                skus, key=lambda sku: (len(index.names[sku].split()), sku))]
        repairs = [index.products[sku] for _,sku in matches if compatible(index.products[sku])]
        if repairs:
            row.update(items=repairs[:8],total=len(repairs),
                       status='candidate' if len(repairs)==1 else 'ambiguous',
                       review_required=True,retrieval='anchored_spelling')
            restrict_explicit_brand(row)
            return
        # Offer the neighbouring label grade explicitly when SPF 50 has
        # no exact result. Keep all other wording and attributes intact.
        alternative = re.sub(r'\bspf 50\b', 'spf 50plus', ' '.join(repaired))
        spf = {(c.value, c.excluded) for c in constraints if c.role == 'spf'}
        if not skus and alternative != ' '.join(repaired) and spf == {('spf 50', False)}:
            skus = set.intersection(*(set(index.tokens.get(term, ())) for term in alternative.split()))
            options = [index.products[sku] for sku in sorted(skus) if all(
                result == 'MATCH' for _, result in validate(
                    [c for c in constraints if c.role != 'spf'], catalogue_facts(index.products[sku]['name'])))]
            if options:
                row.update(items=options[:8], total=len(options), status='ambiguous',
                           pending='clarification', review_required=True, retrieval='spf_label_alternative')
                restrict_explicit_brand(row)
                return
    # A partial label needs a distinctive named family, an explicit product
    # type, and exactly one compatible catalogue record under those tokens.
    if not row.get('quantity_span') or row['quantity'] is None or row.get('duplicate_request'):
        return
    categories = set(terms) & VOCABULARY['category']
    specific = set(terms) - GENERIC
    if not categories or not any(word.isalpha() and len(word)>=5 and
                                 0<len(index.tokens.get(word, ()))<=12 for word in specific):
        return
    matches = set.intersection(*(set(index.tokens.get(word, ())) for word in terms))
    if len(matches)!=1 or row.get('retrieval') or row.get('total')!=1:
        return
    sku, = matches
    if len(row['items'])!=1 or row['items'][0]['sku']!=sku or row['items'][0].get('duplicate'):
        return
    decisions = validate(constraints,catalogue_facts(row['items'][0]['name']))
    if all(status=='MATCH' for constraint,status in decisions if constraint.role in NUMERIC or
           constraint.role in {'brand','category','tint'} or constraint.excluded):
        row.update(review_required=False,resolution_evidence='unique_exact_family_and_type')
