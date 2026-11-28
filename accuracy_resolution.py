"""Offline accuracy candidate. V2.5 remains the immutable base decoder."""
import re

from candidate_retrieval import NUMERIC, Retrieval, attributes
from coverage_language import CoverageDecoder, CoverageInterpreter
from dual_language import eligible
from experimental_language import EDIT, NUMBER, Span, UNICODE_NUMBERS, quantity, with_lead_removed
from order_language import fold
from product_resolution import DEPENDENT


COUNT_FIELD = re.compile(r'^(?P<product>.+?)\s*(?:,\s*|\s+)quantit[eé]\s*:?\s*'
                         r'(?P<count>'+NUMBER+r')$', re.I)


class EvidenceDecoder(CoverageDecoder):
    def __init__(self, engine):
        super().__init__(engine.resolver)
        self.engine = engine

    def clause(self, source, span, shared=None):
        inner = with_lead_removed(source, span)
        match = COUNT_FIELD.fullmatch(inner.text(source))
        if shared is None and match and not any(
                marker in fold(match['product']).split() for marker in ('sans','machi','bla','pas','si')):
            count = quantity(match['count'])
            if count is not None:
                product_span = Span(inner.start+match.start('product'), inner.start+match.end('product'))
                count_span = Span(inner.start+match.start('count'), inner.start+match.end('count'))
                row = self.proposal(source, span, product_span, count_span, count, None, 3.5).row
                if row['total']:
                    return [row]
        rows = super().clause(source, span, shared)
        if shared is not None or len(rows) < 2:
            return rows
        # Avoid splitting exact package/product titles that include a conjunction.
        # A single literal title with a separately bound source count is required.
        intact = self.binding(source, span).row
        item, proof = self.resolver.evidence(intact)
        if item and proof == 'literal' and sum(row['quantity'] is not None for row in rows) == 1:
            return [{**intact, 'items':[item], 'total':1, 'status':'candidate',
                     'resolution_evidence':'intact_literal_catalogue_title'}]
        return rows

    def apply_operation(self, source, span, rows):
        # Only a complete named edit can use early eligibility. A scoped
        # correction must consume exactly one previous product intention.
        match = EDIT.fullmatch(span.text(source).translate(UNICODE_NUMBERS))
        if match and match['target']:
            targets = self.targets(rows, match['target'])
            if len(targets) == 1:
                target = targets[0]
                if any(DEPENDENT.match(fold(row['original']).strip()) for row in rows if row is not target):
                    return super().apply_operation(source, span, rows)
                verified = self.engine.intrinsic_variant(self.resolver.resolve([target])[0])
                if not eligible(verified):
                    verified = self.engine.normalized_exact(target)
                if verified is not target and eligible(verified):
                    staged = [verified if row is target else row for row in rows]
                    if super().apply_operation(source, span, staged) and any(
                            event.get('source_span') == [span.start, span.end]
                            for row in staged for event in row.get('operations', [])):
                        rows[:] = staged
                        return True
        return super().apply_operation(source, span, rows)


class AccuracyInterpreter(CoverageInterpreter):
    def __init__(self, index):
        super().__init__(index)
        self.decoder = EvidenceDecoder(self)
        self.retrieval = None

    def close(self):
        if self.retrieval:
            self.retrieval.close()

    def normalized_exact(self, row):
        if row['total'] <= 1 or not any(attr.role in NUMERIC and not attr.excluded
                                        for attr in attributes(row['query'])):
            return row
        item, reason = self.resolver.evidence(row)
        if item and reason == 'normalized':
            return {**row, 'items':[item], 'total':1, 'status':'candidate',
                    'resolution_evidence':'normalized_unique_catalogue_title'}
        return row

    def fallback(self, row):
        if (row['items'] or row.get('correction') or row.get('operations') or
                row.get('intention_kind') != 'product' or row.get('pending') not in (None, 'clarification')
                or row['quantity'] is None or not row.get('product_span')):
            return row
        constraints = tuple(attributes(row['query']))
        if not constraints or len(row['query'].split()) < 2:
            return row
        if self.retrieval is None:
            self.retrieval = Retrieval(self.resolver.index)
        result = self.retrieval.retrieve(row['query'])
        candidates = [self.resolver.index.products[r['sku']]
                      for group in ('eligible','unknown') for r in result[group]][:12]
        if not candidates:
            return row
        return {**row, 'items':candidates, 'total':len(candidates),
                'status':'ambiguous' if len(candidates)>1 else 'candidate',
                'review_required':True, 'resolution_evidence':'review_only_fallback'}

    def interpret(self, source):
        rows = super().interpret(source)
        guarded = set()
        for position, row in enumerate(rows):
            if position and DEPENDENT.match(fold(row['original']).strip()):
                guarded.update((position-1, position))
        return [row if position in guarded or eligible(row) else self.fallback(self.normalized_exact(row))
                for position, row in enumerate(rows)]
