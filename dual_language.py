"""Offline routing and source-aligned reconciliation. No order or provider access."""
from collections import Counter
from dataclasses import dataclass
import re

from catalogue import normalize
from candidate_retrieval import attributes, catalogue_facts, validate, NUMERIC
from experimental_language import (
    Decoder, NUMBER, NUMBER_AT_START, denominator_span, mapped_match, quantity, with_lead_removed,
)
from order_language import fold

IGNORED = {'cancelled','rejected','exclusion','information'}
CONTEXT = re.compile(r'\b(?:remplac\w*|annul\w*|finalement|au lieu|meme|nafs|'
                     r'7y\w*|hiy\w*|n9es|dir ghi|khlli|khli|khelli|ghir|'
                     r'ila|sinon|sauf|sans|machi|bla|pas|ni|لكل|نفس|ماشي|حيد)\b',re.I)
COUNT_RISK = re.compile(r'\b(?:environ|entre|a peu pres|peut.etre|de chaque|chacun|chi|shi)\b',re.I)
DIMENSION_END = re.compile(r'(?<!\w)\d+(?:[.,]\d+)?\s*[x×]\s*\d+(?:[.,]\d+)?\s*$',re.I)
DAR_SET = re.compile(r'(?P<target>.+?)\s+(?:khlli fih|khli fih|khelli fih|خلي فيه|خلي فيها|'
                     r'rje3ha l|ردها ل)\s+(?P<count>'+NUMBER+r')',re.I)


def rows_active(rows):
    return [row for row in rows if row.get('pending') not in IGNORED]


def eligible(row):
    return (row['total']==len(row['items'])==1 and not row.get('pending') and
            not row.get('review_required') and not row['items'][0].get('duplicate') and
            type(row['quantity']) is int and 1<=row['quantity']<=9999)


def sku(row):
    return row['items'][0]['sku'] if eligible(row) else None


def constraints(text):
    return {(c.role,c.value,c.excluded) for c in attributes(text) if c.role=='brand' or c.role in NUMERIC}


def grounded(source,row):
    """Require original count and product spans and no explicit contradiction."""
    if not eligible(row):
        return False
    product = row.get('product_span')
    count = row.get('quantity_span')
    if not product or not count or row.get('operations'):
        return False
    a,b = product
    c,d = count
    if not (0<=a<b<=len(source) and 0<=c<d<=len(source) and (b<=c or d<=a)):
        return False
    if source[a:b].strip()!=row['query'] or quantity(source[c:d])!=row['quantity']:
        return False
    facts = catalogue_facts(row['items'][0]['name'])
    return all(status=='MATCH' for constraint,status in validate(attributes(row['query']),facts)
               if constraint.role=='brand' or constraint.role in NUMERIC)


def preserved_source(source,rows):
    """Require every nonempty physical instruction to have a grounded intention."""
    covered = set()
    for row in rows:
        span = row.get('source_span')
        if span:
            covered.update(range(*span))
    # Greetings and conjunctions may be outside product spans. Structured
    # fragments with unconsumed words or numerals cannot be routed away.
    for match in re.finditer(r'[^\W_]+',source):
        if match.start() in covered:
            continue
        if fold(match[0]) not in {'bonjour','salut','salam','svp','merci','et','w','o','puis','و'}:
            return False
    return True


def align_by_query(old,new):
    names = Counter(normalize(row['query']) for row in old)
    alternatives = Counter(normalize(row['query']) for row in new)
    by_query = {normalize(row['query']):row for row in new}
    return [(row,by_query.get(key) if names[key]==alternatives[key]==1 else None)
            for row in old if (key:=normalize(row['query']))]


def compare(source,v1,lattice,mode):
    if mode not in {'whole','intention','coverage'}:
        raise ValueError('Unknown dual mode')
    if CONTEXT.search(fold(source)) or COUNT_RISK.search(fold(source)):
        return v1,'v1_context'
    old,new = rows_active(v1),rows_active(lattice)
    if len(old)!=len(v1) or len(new)!=len(lattice) or not new:
        return v1,'v1_note_or_empty'
    matched = align_by_query(old,new)
    if any(eligible(a) and eligible(b) and (sku(a),a['quantity'])!=(sku(b),b['quantity'])
           for a,b in matched if b):
        return v1,'v1_grounded_conflict'
    old_selected = {(sku(row),row['quantity']) for row in old if eligible(row)}
    if mode in {'whole','coverage'}:
        new_selected = {(sku(row),row['quantity']) for row in new if eligible(row)}
        complete = all(grounded(source,row) for row in new)
        preserve_review = mode=='coverage' and all(
            grounded(source,row) if eligible(row) else bool(row.get('product_span'))
            for row in new)
        if (len(new)>=len(old) and old_selected<=new_selected and
                (complete or preserve_review and bool(new_selected)) and preserved_source(source,new)):
            return lattice,'lattice_grounded_order' if complete else 'lattice_preserved_review'
        return v1,'v1_incomplete_lattice_evidence'

    replacements = {}
    for baseline,proposal in matched:
        if (proposal and not eligible(baseline) and grounded(source,proposal) and
                not baseline.get('pending') and baseline['total']<=1 and
                (baseline['quantity'] is None or baseline['quantity']==proposal['quantity']) and
                constraints(baseline['query'])==constraints(proposal['query']) and
                (not baseline['items'] or baseline['items'][0]['sku']==sku(proposal))):
            replacements[id(baseline)] = proposal
    if replacements:
        return [replacements.get(id(row),row) for row in v1],'reconciled_grounded_intentions'
    return v1,'v1_no_safe_reconciliation'


class DarijaDecoder(Decoder):
    """Experimental named set operations with explicit source-backed targets."""
    def binding(self,source,clause,shared=None,standalone=False):
        baseline = super().binding(source,clause,shared,standalone)
        text = clause.text(source)
        if (baseline.row['quantity'] is not None or shared is not None or
                not DIMENSION_END.search(text) or CONTEXT.search(fold(text)) or COUNT_RISK.search(fold(text))):
            return baseline
        phrase = with_lead_removed(source,clause)
        prefix = mapped_match(NUMBER_AT_START,source,phrase)
        if not prefix:
            return baseline
        count,product = denominator_span(source,phrase,prefix,'prefix')
        value = quantity(count.text(source))
        if value is None or not DIMENSION_END.search(product.text(source)):
            return baseline
        proposed = self.proposal(source,clause,product,count,value,None,3.5)
        if (not eligible(proposed.row) or normalize(proposed.row['items'][0]['name']) !=
                normalize(product.text(source))):
            return baseline
        proposed.row['binding_evidence'] = {
            'reason':'terminal_dimensions_in_exact_title',
            'prior_quantity_span':baseline.row.get('quantity_span'),
            'prior_product_span':baseline.row.get('product_span'),
        }
        return proposed

    def apply_operation(self,source,span,rows):
        match = DAR_SET.fullmatch(fold(span.text(source)))
        if not match:
            return super().apply_operation(source,span,rows)
        count = quantity(match['count'])
        key = normalize(match['target'])
        candidates = [row for row in rows if normalize(row['query'])==key]
        if count is None or len(candidates)!=1 or not eligible(candidates[0]):
            for row in candidates:
                row['review_required'] = True
            return False
        target = candidates[0]
        before = target['quantity']
        target['quantity'] = count
        target.setdefault('operations',[]).append({'source_span':[span.start,span.end],
            'target_span':target['product_span'],'before':before,'after':count,'verb':'darija_named_set'})
        return True

COUNT_ALIASES = {'temnya':'tmanya','3echra':'3achra'}
DIALECT_COUNT = re.compile(r'(?<!\w)(?:temnya|3echra)(?!\w)',re.I)


def darija_interpret(decoder,source):
    """Evaluate count transliterations without changing product-source offsets."""
    substitutions = list(DIALECT_COUNT.finditer(source))
    if not substitutions:
        return decoder.interpret(source)
    canonical = DIALECT_COUNT.sub(lambda match: COUNT_ALIASES[match[0].lower()],source)
    rows = decoder.interpret(canonical)
    count_positions = {tuple(row['quantity_span']) for row in rows if row.get('quantity_span')}
    if any(match.span() not in count_positions for match in substitutions):
        return decoder.interpret(source)
    for row in rows:
        row['original'] = source[slice(*row['source_span'])]
        row['query'] = source[slice(*row['product_span'])]
    return rows


class DualDecoder:
    def __init__(self,index,mode='whole'):
        self.v1 = index
        self.lattice = Decoder(index,'lattice')
        self.mode = mode

    def interpret(self,source):
        result,_ = compare(source,self.v1.interpret(source),self.lattice.interpret(source),self.mode)
        return result
