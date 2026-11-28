"""Offline V2.5 source reconciliation and unresolved operation detection."""
import re

from contextual_language import EDIT_PREFIX
from experimental_language import (NUMBER_AT_END, NUMBER_AT_START, Span, UNICODE_NUMBERS,
                                   with_lead_removed)
from order_language import fold
from transactional_language import SIGNAL, TransactionalDecoder, TransactionalInterpreter


JOIN = re.compile(r'\s+(?:et|puis|w|و)\s+|\s*[;؛،,]\s+(?=\S)', re.I)
INTENT = re.compile(
    r"^(?:je (?:corrige|rectifie|retire|remplace|rajoute|annule|me suis trompe)|"
    r"il m['’]en (?:faut|faudrait)|n['’]en (?:mets|mettez|gardez)|"
    r"(?:plutot|seulement)\s+\d|(?:corrige|rectifie|ajuste|augmente|diminue|"
    r"kbber|na9es|n9es|7iyed|7yed|7yedli|khlli|khelli|bddl|bdel|badal|"
    r"بدل|بدّل|نقص|زيدلي|حيد|خلي|صحح|ما تزيدش)\b)", re.I)
ADD = re.compile(r'^(?:je rajoute|zidli|زيدلي)\s+', re.I)
INFORMATION = re.compile(r'^(?:quel\b|quelle\b|est-ce\b|wach\b|wash\b|combien\b)', re.I)
TRIVIAL = re.compile(r'^(?:merci|svp|afak|3afak|stp|salam|bonjour|شكرا)[.! ]*$', re.I)


class CoverageDecoder(TransactionalDecoder):
    def clause(self, source, span, shared=None):
        rows = super().clause(source, span, shared)
        if shared is not None:
            return rows
        reconciled = []
        for row in rows:
            if row['total'] or row.get('pending') not in (None, 'clarification'):
                reconciled.append(row)
                continue
            segment = Span(*row['source_span'])
            parts = self.reconcile(source, segment)
            reconciled.extend(parts or [row])
        return reconciled

    def reconcile(self, source, segment):
        """Recover independently counted clauses from an unmatched merged row."""
        raw = segment.text(source)
        hypotheses = []
        for separator in JOIN.finditer(raw):
            left = Span(segment.start, segment.start+separator.start()).stripped(source)
            right = Span(segment.start+separator.end(), segment.end).stripped(source)
            if not self.explicit_binding(source, left) or not self.explicit_binding(source, right):
                continue
            parts = [self.binding(source, part).row for part in (left, right)]
            if (not any(row['total'] for row in parts) or
                    any(row['quantity'] is None or not row.get('quantity_span')
                        or row.get('pending') not in (None, 'clarification')
                        or len(row['query'].split()) < 2 for row in parts)):
                continue
            hypotheses.append(parts)
        if len(hypotheses) != 1:
            return None
        for row in hypotheses[0]:
            row['coverage_evidence'] = 'independent_explicit_counts'
            if not row['total']:
                row['pending'] = 'clarification'
        return hypotheses[0]

    @staticmethod
    def explicit_binding(source, span):
        body = with_lead_removed(source, span).text(source).translate(UNICODE_NUMBERS)
        return bool(NUMBER_AT_START.match(body) or NUMBER_AT_END.search(body))

    def apply_operation(self, source, span, rows):
        raw = span.text(source)
        addition = ADD.match(raw)
        if addition:
            remainder = Span(span.start+addition.end(), span.end).stripped(source)
            if self.explicit_binding(source, remainder):
                proposed = self.clause(source, remainder)
                if proposed and all(row['quantity_span'] and row['quantity'] is not None
                                    and row['total'] and not row.get('pending')
                                    for row in proposed):
                    # Retain the full command in the audit and the exact product/count spans.
                    end = proposed[0]['source_span'][1]
                    proposed[0].update(original=source[span.start:end], source_span=[span.start, end])
                    for row in proposed:
                        if any(item['query'] == row['query'] for item in rows):
                            row['review_required'] = True
                        rows.append(row)
                    return True
        if rows and INTENT.match(fold(raw)) and not INFORMATION.match(fold(raw)):
            if SIGNAL.match(raw) or EDIT_PREFIX.match(raw):
                return super().apply_operation(source, span, rows)
            return self.hold(source, span, rows, self.targets(rows, None), 'unfamiliar_operation')
        if rows or self.explicit_binding(source, span):
            for separator in JOIN.finditer(raw):
                tail = raw[separator.end():]
                if not INTENT.match(fold(tail)) or SIGNAL.match(tail) or EDIT_PREFIX.match(tail):
                    continue
                head = Span(span.start, span.start+separator.start()).stripped(source)
                earlier = self.clause(source, head)
                if not earlier or not any(row['quantity'] is not None and row['total'] for row in earlier):
                    continue
                rows.extend(earlier)
                command = Span(span.start+separator.end(), span.end).stripped(source)
                return self.hold(source, command, rows, self.targets(rows, None), 'unfamiliar_operation')
        return super().apply_operation(source, span, rows)


class CoverageInterpreter(TransactionalInterpreter):
    def __init__(self, index):
        super().__init__(index)
        self.decoder = CoverageDecoder(self.resolver)

    def interpret(self, source):
        rows = super().interpret(source)
        return [row for row in rows if not (
            not row['total'] and row['quantity'] is None and TRIVIAL.fullmatch(fold(row['original']).strip()))]
