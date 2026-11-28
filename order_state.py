"""Apply validated, in-message edits to draft mentions without touching the cart."""
from dataclasses import dataclass
import re

import order_language as language

@dataclass(frozen=True)
class Operation:
    action: str
    source: str
    quantity: int = 0
    target: str = ''
    target_id: int = None
    detail: str = ''

DECREMENT_WORDS = r'n(?:9|q)ess?|na9si?'
NAMED = re.compile(
    r'^(?:(?:la|non|w|o|et)\s+)*(?P<target>.+?)\s+'
    rf'(?P<verb>dir(?:\s+ghi)?|zid(?:\s+lia)?|{DECREMENT_WORDS}|mets(?:-en)?|'
    r'ajoute|retire|supprime)\s+(?P<count>.+)$', re.I
)
SUBTRACT = re.compile(r'^(.+?)\s+-\s+(\d+)\s+(.+)$')
FINAL_COUNT = re.compile(r'^(.+?)\s+(?:finalement|safi)$', re.I)

def contextual_operation(query, source):
    named = NAMED.fullmatch(query)
    if named and language.fold(named['target']).strip() not in {'la','non','w','o','et'}:
        count = language.BARE_COUNT.fullmatch(named['count'])
        if count:
            verb = named['verb'].lower()
            action = 'increment' if verb.startswith(('zid','ajoute')) else (
                'decrement' if re.fullmatch(DECREMENT_WORDS, verb) or verb in {'retire','supprime'} else 'set')
            quantity = language.amount(count[1])
            if quantity is not None:
                return Operation(action, source, quantity, named['target'])
    final = FINAL_COUNT.fullmatch(query)
    bare = language.BARE_COUNT.fullmatch(final[1]) if final else None
    if bare:
        quantity = language.amount(bare[1])
        if quantity is not None:
            return Operation('set', source, quantity)
    return None

class DraftState:
    def __init__(self, normalize):
        self.rows = []
        self.normalize = normalize

    def append(self, row):
        row.setdefault('intention_kind','note' if row.get('pending') in {'information','exclusion'} else 'product')
        row['mention_id'] = len(self.rows) + 1
        self.rows.append(row)

    def edit(self, operation):
        if operation.action not in {'set','increment','decrement','refine','exclude','condition'}:
            raise ValueError('Unsupported operation')
        if type(operation.quantity) is not int or not 0 <= operation.quantity <= 9999:
            return False
        if operation.target_id is not None:
            targets = [row for row in self.rows if row['mention_id'] == operation.target_id]
        elif operation.target:
            terms = set(self.normalize(operation.target).split())
            targets = [row for row in self.rows if terms and terms <= set(self.normalize(row['query']).split())]
        else:
            targets = self.rows[-1:]
        if not targets:
            return False
        if len(targets) != 1:
            for row in targets:
                if row['pending'] is None:
                    row['pending'] = 'clarification'
            return False
        row = targets[0]
        if row['intention_kind'] != 'product' or row['pending'] in {'cancelled','rejected'}:
            return False
        if operation.action in {'refine','exclude','condition'}:
            return self.refine(row,operation)
        current = row['quantity']
        if operation.action == 'set':
            proposed = operation.quantity
        elif current is None:
            proposed = -1
        elif operation.action == 'increment':
            proposed = current + operation.quantity
        else:
            proposed = current - operation.quantity
        if not 0 <= proposed <= 9999:
            row['pending'] = row['pending'] or 'clarification'
            return False
        row['quantity'] = proposed
        row.setdefault('edits', []).append({
            'action':operation.action,'source':operation.source,'target_id':row['mention_id'],
            'before':current,'after':proposed,
        })
        if proposed == 0:
            row['pending'] = 'cancelled'
        return True

    @staticmethod
    def refine(row, operation):
        value = operation.detail.strip()
        if not value or len(value) > 240:
            return False
        row.setdefault('constraints',[]).append({'type':operation.action,'text':value})
        row.setdefault('edits',[]).append({'action':operation.action,'source':operation.source,
                                           'target_id':row['mention_id']})
        row['review_required'] = True
        if operation.action == 'refine':
            row['query'] = value
        if operation.action in {'refine','exclude'}:
            # Previous candidates were retrieved under different constraints.
            row.update(items=[],total=0,status='none',pending='clarification')
        else:
            row['pending'] = 'condition'
        return True

    def subtract_repeat(self, query, source):
        """Apply signed repeat only to the same normalized product and known count."""
        match = SUBTRACT.fullmatch(query)
        if not match or not self.rows:
            return False
        positive, decrement, target = match.groups()
        count, product, _ = language.quantity_and_product(positive)
        preceding = self.rows[-1]
        if count is None or not 0 < count <= 9999 or len(decrement) > 4:
            return False
        terms = self.normalize(product)
        if not terms or terms != self.normalize(target) or terms != self.normalize(preceding['query']):
            return False
        if int(decrement) > count:
            return False
        return self.edit(Operation('increment', source, count - int(decrement), product))
