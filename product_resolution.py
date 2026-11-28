"""Offline V2.2 product selection over completed V2.1 intentions."""
from collections import defaultdict
import re
import unicodedata

from candidate_retrieval import attributes, catalogue_facts, validate
from catalogue import normalize
from dual_language import DarijaDecoder, darija_interpret
from order_language import fold

# A detached qualification can constrain an earlier product even when the
# lattice preserved it as a separate, unresolved row.
DEPENDENT = re.compile(
    r'^(?:mais(?! aussi\b)|plutot|finalement|sauf|pas|sans|bla|machi|'
    r'non|la dir|au lieu de|version|format|en (?:tube|flacon|pot))\b'
)


def literal_title(text):
    text = unicodedata.normalize('NFC', text).casefold()
    text = re.sub(r'(?<=\d)\s+(?=(?:ml|l|mg|g|kg|cm|mm|%)\b|%)', '', text)
    return ' '.join(text.split())


class ProductResolver:
    def __init__(self, index):
        self.index = index
        self.decoder = DarijaDecoder(index, 'lattice')
        self.titles = defaultdict(list)
        self.equivalent = defaultdict(set)
        for sku, title in index.names.items():
            self.titles[title].append(sku)
            self.equivalent[tuple(sorted(title.split()))].add(sku)

    def evidence(self, row):
        query = row['query']
        title = normalize(query)
        exact = self.titles.get(title, ())
        if len(exact) != 1:
            return None, 'duplicate_title' if exact else 'no_exact_title'
        sku = exact[0]
        item = self.index.products[sku]
        if item.get('duplicate') or len(self.equivalent[tuple(sorted(title.split()))]) != 1:
            return None, 'equivalent_title'
        if not any(item['sku'] == sku for item in row['items']):
            return None, 'outside_shortlist'
        if any(result == 'CONTRADICTION' for _, result in
               validate(attributes(query), catalogue_facts(item['name']))):
            return None, 'constraint_conflict'
        if row.get('pending') or row.get('review_required') or row.get('operations'):
            return None, 'protected_hold'
        quantity = row['quantity']
        if type(quantity) is not int or not 1 <= quantity <= 9999 or not row.get('quantity_span'):
            return None, 'unverified_quantity'
        if not row.get('product_span') or len(title.split()) < 2:
            return None, 'insufficient_title'
        return item, ('literal' if literal_title(query) == literal_title(item['name']) else 'normalized')

    def resolve(self, rows, policy='literal'):
        """Compare policies without changing spans, quantities, or operation state."""
        if policy not in ('literal', 'normalized', 'discriminated'):
            raise ValueError('Unknown resolution policy')
        result = []
        guarded = set()
        for position, row in enumerate(rows):
            if position and DEPENDENT.match(fold(row.get('original', row['query'])).strip()):
                guarded.add(position)
                guarded.add(position - 1)
        for position, row in enumerate(rows):
            if position in guarded:
                result.append(row)
                continue
            item, evidence = self.evidence(row)
            if item and row['total'] > 1 and (evidence == 'literal' or policy != 'literal'):
                if policy == 'discriminated' and (row['total'] != len(row['items']) or
                        not all(any(status == 'CONTRADICTION' for _, status in
                                    validate(attributes(row['query']), catalogue_facts(other['name'])))
                                for other in row['items'] if other['sku'] != item['sku'])):
                    result.append(row)
                    continue
                row = {**row, 'items': [item], 'total': 1, 'status': 'candidate',
                       'resolution_evidence': evidence}
            result.append(row)
        return result

    def interpret(self, source, policy='literal'):
        return self.resolve(darija_interpret(self.decoder, source), policy)
