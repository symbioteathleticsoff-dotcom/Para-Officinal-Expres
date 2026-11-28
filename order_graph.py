"""Source-aligned diagnostic graph and conservative allocation projection."""
import re

import order_language as language
from order_state import DraftState, Operation, contextual_operation

ALLOCATION = re.compile(
    r"^(?:autres )?pour (?:le |la |l['’])?(?P<location>rayon|reserve|stock|vitrine)$", re.I
)



REPEAT = re.compile(
    r'(?P<head>.+?)\s+puis\s+encore\s+(?P<count>'+language.NUMBER+
    r')\s+(?:du )?m[eê]me produit[.!? ]*', re.I
)


def project_explicit_repeat(index, text, lines):
    """Resolve one explicit repeat without guessing a product or an amount."""
    if len(lines) != 1 or lines[0]['total'] or lines[0]['pending']:
        return lines
    source = language.redact(language.normalize_input(text)).strip()
    match = REPEAT.fullmatch(source)
    if not match or language.pending_reason(source) or REPEAT.fullmatch(match['head']):
        return lines
    quantity = language.amount(match['count'])
    if quantity is None or not 1 <= quantity <= 9999:
        return lines
    prior = index.interpret(match['head'])
    if len(prior) != 1:
        return lines
    row = prior[0]
    if (row['total'] != 1 or row['pending'] or row.get('review_required') or
            row.get('intention_kind') != 'product' or row['quantity'] is None or
            row['quantity'] + quantity > 9999):
        return lines
    draft = DraftState(index.normalize_query)
    draft.append(row)
    continuation = source[len(match['head']):].strip()
    if not draft.edit(Operation('increment', continuation, quantity, target_id=row['mention_id'])):
        return lines
    row['original'] = source
    row['repeat_evidence'] = row.pop('edits')[-1]
    return draft.rows


def clauses(text):
    source = language.redact(language.normalize_input(text))
    nodes = []
    cursor = 0
    for original, query in language.fragments(source):
        start = source.find(original,cursor)
        end = start + len(original) if start >= 0 else None
        if end is not None:
            cursor = end
        quantity, product, layout = language.quantity_and_product(query)
        operation = contextual_operation(query,original)
        amount_span = None
        extractor = {'prefix':(language.PREFIX,1),'suffix':(language.SUFFIX,2),
                     'compact':(language.COMPACT,1),'word_suffix':(language.SUFFIX_WORD,2)}
        if layout in extractor and end is not None:
            pattern,group = extractor[layout]
            match = pattern.fullmatch(query)
            offset = original.find(query)
            if match and offset >= 0:
                amount_span = [start+offset+match.start(group),start+offset+match.end(group)]
        state = language.pending_reason(query)
        nodes.append({'id':len(nodes)+1,'source':original,'span':[start,end] if end is not None else None,
                      'quantity':quantity,'quantity_layout':layout,'quantity_span':amount_span,
                      'product_expression':product,'attributes':language.numeric_roles(product),'state':state,
                      'negated':state=='exclusion','conditional':state=='condition',
                      'operation':operation.action if operation else None,
                      'operation_target':operation.target if operation else None})
    return nodes


def project_allocations(lines):
    """Attach redundant named allocations only when their sum confirms a total."""
    result = []
    i = 0
    while i < len(lines):
        main = lines[i]
        j = i + 1
        if main.get('quantity') and not main.get('pending') and main.get('intention_kind')=='product':
            while j < len(lines):
                row = lines[j]
                if (not row.get('quantity') or row.get('pending')
                        or not ALLOCATION.fullmatch(language.fold(row['query']).strip(' .!?'))):
                    break
                j += 1
        allocations = lines[i+1:j]
        locations = {ALLOCATION.fullmatch(language.fold(row['query']).strip(' .!?'))['location']
                     for row in allocations}
        if len(locations)==len(allocations)>=2 and sum(row['quantity'] for row in allocations)==main['quantity']:
            main = {**main,'allocation_evidence':[{'source':row['original'],'quantity':row['quantity']}
                                                   for row in allocations]}
            i = j
        else:
            i += 1
        result.append(main)
    return result
