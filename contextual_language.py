"""Offline contextual operations over the V2.2 interpretation pipeline."""
import re

from candidate_retrieval import attributes
from catalogue import normalize
from dual_language import DarijaDecoder, darija_interpret, eligible
from experimental_language import (EDIT as LATTICE_EDIT, NEGATIVE, NUMBER,
                                   UNICODE_NUMBERS, quantity)
from order_language import fold
from product_resolution import DEPENDENT, ProductResolver, literal_title


REPLACE = re.compile(r"(?P<verb>remplace(?:-le|z-le)?|beddel(?:\s+liya)?|بدل)"
                     r"\s+(?:(?P<target>.+?)\s+)?(?:par|b|ب)\s+(?P<replacement>.+)", re.I)
KEEP_COUNT = re.compile(r"\s*,?\s+(?:m[eê]me quantit[eé]|nafs (?:l['’]?)?quantit[eé]|نفس الكمية)$", re.I)
EDIT = re.compile(r"(?P<verb>mets-en|mettez-en|garde-en|gardez-en|khlli fih|خلي فيه|"
                  r"ajoutes?-en|rajoutes?-en|retire-en|enl[eè]ve-en)\s+"
                  r"(?P<count>"+NUMBER+r")(?:\s+(?:de|pour)\s+(?P<target>.+))?", re.I)
EDIT_PREFIX = re.compile(r"^(?:remplace\w*|beddel|بدل|mets-en|mettez-en|garde-en|gardez-en|"
                         r"khlli fih|خلي فيه|rajoutes?-en|ajoutes?-en|retire-en|enl[eè]ve-en)\b", re.I)
INTRINSIC_EXCLUSION = re.compile(r'\bsans (?:parfum|fluor|sel)\b')
VOLUME = re.compile(r'(?<![\w.])\d+(?:[.,]\d+)?\s*(?:ml|cl|l)\b', re.I)
IMPLICIT = {'le', 'la', 'les', 'celui ci', 'celle ci', 'hada', 'hadi', 'هذا', 'هذه'}


class ContextDecoder(DarijaDecoder):
    def __init__(self, resolver):
        super().__init__(resolver.index, 'lattice')
        self.resolver = resolver

    def targets(self, rows, wording):
        active = [row for row in rows if row['intention_kind'] == 'product'
                  and row.get('pending') not in ('cancelled', 'rejected', 'exclusion')]
        if not wording or fold(wording).strip() in IMPLICIT:
            return active
        return [row for row in active if literal_title(row['query']) == literal_title(wording)]

    def hold(self, source, span, rows, candidates, verb):
        for row in candidates:
            row['review_required'] = True
        row = self.proposal(source, span, span, None, None, 'clarification', 1).row
        row['contextual_operation'] = {'verb': verb, 'candidate_targets':
                                       [target['product_span'] for target in candidates]}
        rows.append(row)
        return True

    def apply_operation(self, source, span, rows):
        raw = span.text(source).translate(UNICODE_NUMBERS)
        if not EDIT_PREFIX.match(raw):
            return self.apply_lattice_edit(source, span, rows, raw)
        replace = REPLACE.fullmatch(raw)
        edit = EDIT.fullmatch(raw)
        match = replace or edit
        if not match:
            # Preserve a malformed operation as pending, including possible targets.
            return self.hold(source, span, rows, self.targets(rows, None), 'unknown')
        verb = fold(match['verb'])
        targets = self.targets(rows, match['target'])
        if len(targets) != 1:
            return self.hold(source, span, rows, targets, verb)
        target = targets[0]
        selected = self.resolver.resolve([target])[0]
        if not eligible(selected):
            return self.hold(source, span, rows, targets, verb)
        before = target['quantity']
        event = {'source_span': [span.start, span.end],
                 'target_span': target.get('intention_span', target['product_span']),
                 'previous_product_span': target['product_span'], 'before': before, 'verb': verb}
        if edit:
            count = quantity(edit['count'])
            if count is not None:
                if verb.startswith(('ajout', 'rajout')):
                    count = before + count
                elif verb in ('retire-en', 'enleve-en'):
                    count = before - count
            if count is None or not 1 <= count <= 9999:
                return self.hold(source, span, rows, targets, verb)
            event['quantity_span'] = [span.start+edit.start('count'), span.start+edit.end('count')]
            target.update(quantity=count, quantity_span=event['quantity_span'])
        else:
            replacement = replace['replacement']
            keep = KEEP_COUNT.search(replacement)
            if not keep:
                return self.hold(source, span, rows, targets, verb)
            replacement = replacement[:keep.start()].strip()
            item = self.replacement(replacement)
            if item is None and VOLUME.fullmatch(replacement):
                previous_title = selected['items'][0]['name']
                if (len(VOLUME.findall(previous_title)) == 1 and
                        literal_title(target['query']) == literal_title(previous_title)):
                    item = self.replacement(VOLUME.sub(lambda _: replacement, previous_title))
            if item is None or any(row is not target and any(
                    candidate['sku'] == item['sku'] for candidate in row['items'])
                    for row in self.targets(rows, None)):
                return self.hold(source, span, rows, targets, verb)
            start = span.start + replace.start('replacement')
            target.update(original=span.text(source), query=source[start:start+len(replacement)],
                          source_span=[span.start, span.end],
                          product_span=[start, start+len(replacement)], items=[item],
                          total=1, status='candidate', numeric_attributes=[
                              {'role': attr.role, 'text': attr.value} for attr in attributes(replacement)
                              if attr.role in ('volume', 'dimension', 'concentration', 'pack')])
            count = before
            event['replacement_sku'] = item['sku']
        event['after'] = count
        target.setdefault('intention_span', event['target_span'])
        target.setdefault('operations', []).append(event)
        # Once selected by the resolver at edit time, retain the independently
        # validated original selection for supported quantity-only edits.
        if edit:
            target.update(items=selected['items'], total=selected['total'], status=selected['status'])
        return True

    def apply_lattice_edit(self, source, span, rows, raw):
        match = LATTICE_EDIT.fullmatch(fold(raw))
        if not match or not match['target']:
            return super().apply_operation(source, span, rows)
        targets = self.targets(rows, match['target'])
        if len(targets) != 1:
            return super().apply_operation(source, span, rows)
        target = targets[0]
        evidence = self.resolver.resolve([target])[0]
        applied = super().apply_operation(source, span, rows)
        if applied and eligible(evidence) and evidence.get('resolution_evidence') == 'literal':
            # The previous result and the operation target independently prove
            # which pre-existing reference was edited.
            target.update(items=evidence['items'], total=1, status='candidate')
        return applied

    def replacement(self, wording, intrinsic=False):
        key = normalize(wording)
        exact = self.resolver.titles.get(key, ())
        if len(key.split()) < 2 or len(exact) != 1:
            return None
        item = self.index.products[exact[0]]
        if (item.get('duplicate') or len(self.resolver.equivalent[tuple(sorted(key.split()))]) != 1
                or literal_title(item['name']) != literal_title(wording)
                or (not intrinsic and any(attr.excluded for attr in attributes(wording)))):
            return None
        return item


class ContextInterpreter:
    def __init__(self, index):
        self.resolver = ProductResolver(index)
        self.decoder = ContextDecoder(self.resolver)

    def intrinsic_variant(self, row):
        if row.get('pending') != 'clarification' or row.get('review_required') or row.get('operations'):
            return row
        wording = fold(row['query'])
        if len(INTRINSIC_EXCLUSION.findall(wording)) != 1 or NEGATIVE.search(INTRINSIC_EXCLUSION.sub('', wording)):
            return row
        if not eligible({**row, 'pending': None}) or not self.decoder.replacement(
                row['query'], intrinsic=True):
            return row
        remaining = fold(row['original'])
        if len(INTRINSIC_EXCLUSION.findall(remaining)) != 1 or NEGATIVE.search(INTRINSIC_EXCLUSION.sub('', remaining)):
            return row
        verified = {**row, 'pending': None}
        _, evidence = self.resolver.evidence(verified)
        if evidence != 'literal':
            return row
        # The exact literal full title, including its single intrinsic
        # exclusion, is authoritative even when title metadata is incomplete.
        return {**verified, 'resolution_evidence': 'literal_intrinsic_exclusion'}

    def interpret(self, source):
        rows = self.resolver.resolve(darija_interpret(self.decoder, source))
        guarded = set()
        for position, row in enumerate(rows):
            if position and DEPENDENT.match(fold(row['original']).strip()):
                guarded.update((position - 1, position))
        return [row if position in guarded else self.intrinsic_variant(row)
                for position, row in enumerate(rows)]
