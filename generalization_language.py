"""Offline structured-list, natural-count and targeted clarification experiment."""
import re

from accuracy_resolution import AccuracyInterpreter, EvidenceDecoder
from candidate_retrieval import attributes, catalogue_facts, validate
from contextual_language import EDIT_PREFIX
from coverage_language import INTENT
from dual_language import eligible
from experimental_language import (CONDITION, EDIT, NEGATIVE, NONORDER, NUMBER, NUMBER_AT_START, Span,
                                   UNICODE_NUMBERS, quantity, with_lead_removed)
from order_language import LIST_DASH, fold
from transactional_language import SIGNAL, ConversationDraft

UNIT = r'(?:pi[eè]ces?|pcs?|unit[eé]s?|tubes?|flacons?|bouteilles?|bo[iî]tes?|sachets?|packs?|rouleaux?|exemplaires?)'
COUNT = r'(?P<count>'+NUMBER+r')'
PREFIX = re.compile(r'^'+COUNT+r'\s+'+UNIT+r'\b\s*(?:d[eus]\s+|d[’\x27])?\s*(?P<product>\S.+)$', re.I)
SUFFIX = re.compile(r'^(?P<product>.+?)(?P<separator>'+LIST_DASH+r'|\s*[:=]\s*|\s+[x×]\s*|\s+en\s+)'
                    +COUNT+r'(?:\s+(?P<unit>'+UNIT+r'))?$', re.I)
LEAD = re.compile(r'^(?:(?:bonjour|bonsoir|salam|3afak|svp|sift (?:lia|li)|je cherche|'
                  r'pour cet apres-midi|il me faut|preparez-moi|il me manque|'
                  r'pour le reassort)\b[\s,:]*)+', re.I)
HEADER = re.compile(r'\b(?:liste|reassort|commande|references|quantites suivantes|kol ligne)\b')
HEADER_START = re.compile(r'^(?:bonjour|bonsoir|salam|svp|3afak|pour le|voici|hadi)\b')
HEADER_OPERATION = re.compile(r'\b(?:annule\w*|remplacez|remplace|ajoute\w*|retire\w*|finalement)\b')
DELIVERY_NOTE = re.compile(
    r"(?:livraison|a livrer|pour livraison)\s+(?:aujourd'hui|demain|"
    r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?:\s+(?:matin|apres-midi|soir))?[.! ]*$")
FOLLOW = re.compile(r'^(?:(?:le|la|dyal)\s+)?(?P<variant>\d+(?:[.,]\d+)?\s*(?:ml|g|unites?)|'
                    r'blanc|blanche|rouge|rose|invisible|teinte)\s*,?\s*'
                    r'(?:(?P<count>'+NUMBER+r')\s+'+UNIT+r')?[.! ]*$', re.I)
FORMAT_NOTE = re.compile(
    r",\s*(?:je ne sais (?:plus|pas) (?:quelle couleur|quel format|le volume)|"
    r"ma 3reftch (?:ch7al fih ml|wach fih \d+ wla \d+)|"
    r"j['’]ai juste ce nom, aucune autre information)[.!? ]*$",re.I)
EMBEDDED_REPLACEMENT = re.compile(r'\b(?:bdelha|beddelha|بدلها)\s+(?:b|par|ب)\s+', re.I)
DECREMENT = re.compile(r'^n9es\s+(?P<count>'+NUMBER+r')\s+mn\s+'
                       r'(?P<volume>\d+(?:[.,]\d+)?\s*ml)'
                       r'(?:,\s*khlli\s+(?P<other>\d+(?:[.,]\d+)?\s*ml)\s+kif ma howa)?[.! ]*$', re.I)


class GeneralDecoder(EvidenceDecoder):
    def counted(self, source, span):
        inner = with_lead_removed(source, span)
        normalized = fold(inner.text(source)).translate(UNICODE_NUMBERS)
        lead = LEAD.match(normalized)
        if lead:
            # Only remove a source-aligned prefix.
            if fold(inner.text(source)[:lead.end()]).translate(UNICODE_NUMBERS) == lead[0]:
                inner = Span(inner.start+lead.end(), inner.end)
        text = inner.text(source).translate(UNICODE_NUMBERS)
        matches = [match for grammar in (PREFIX, SUFFIX) if (match := grammar.fullmatch(text))]
        if len(matches) != 1 or NONORDER.match(fold(span.text(source))):
            return None
        match, = matches
        expression = match['product']
        if match.re is SUFFIX and (NUMBER_AT_START.match(expression)
                or (match['separator'].strip().casefold() == 'en' and not match['unit'])):
            return None
        if re.search(r'[,;؛，]|\s+(?:et|w|و|ou)\s+\d', expression, re.I):
            return None
        if NEGATIVE.search(fold(expression)) or CONDITION.search(fold(expression)):
            return None
        count = quantity(match['count'])
        if count is None:
            return None
        product_span = Span(inner.start+match.start('product'), inner.start+match.end('product'))
        count_span = Span(inner.start+match.start('count'), inner.start+match.end('count'))
        return self.proposal(source, span, product_span, count_span, count, None, 3.5).row

    def apply_operation(self, source, span, rows):
        if rows and EMBEDDED_REPLACEMENT.search(fold(span.text(source))):
            # A recognisable replacement without a verified target makes the
            # prior draft provisional. Base hold/recovery keeps the evidence.
            return self.hold(source, span, rows, self.targets(rows,None),'unresolved_replacement')
        return super().apply_operation(source,span,rows)

    def clause(self, source, span, shared=None):
        raw = span.text(source)
        note = FORMAT_NOTE.search(raw)
        if note and shared is None:
            focused = Span(span.start, span.start+note.start())
            rows = self.clause(source, focused)
            if len(rows)==1 and rows[0]['total']>1 and rows[0]['quantity'] is not None:
                row, = rows
                return [{**row,'original':raw,'source_span':[span.start,span.end],
                         'review_required':True}]
        row = self.counted(source, span) if shared is None else None
        if row and row['total']:
            return [row]
        lead = LEAD.match(fold(raw))
        if (lead and shared is None and lead.end() < len(raw)
                and fold(raw[:lead.end()]) == lead[0] and not NONORDER.match(fold(raw))):
            rows = super().clause(source,Span(span.start+lead.end(),span.end),shared)
            if rows and any(row['total'] for row in rows):
                rows[0].update(original=source[span.start:rows[0]['source_span'][1]],
                               source_span=[span.start,rows[0]['source_span'][1]])
                return rows
        return super().clause(source, span, shared)


class GeneralizationInterpreter(AccuracyInterpreter):
    def __init__(self, index, use_lists=True, use_natural=True):
        super().__init__(index)
        self.use_lists = use_lists
        self.use_natural = use_natural
        if use_natural:
            self.decoder = GeneralDecoder(self)
        self.line_decoder = GeneralDecoder(self)

    def structured(self, source):
        spans = [Span(*match.span()).stripped(source) for match in re.finditer(r'[^\r\n]+',source)]
        spans = [span for span in spans if span.start != span.end]
        if len(spans) < 3:
            return None
        first = fold(spans[0].text(source))
        header = bool(first.endswith(':') and HEADER_START.match(first) and HEADER.search(first)
                      and not re.search(r'(?<!\w)\d+(?!\w)',first) and not HEADER_OPERATION.search(first)
                      and not self.resolver.index.find(first.rstrip(':'),limit=1,allow_sku=False)['total'])
        if header:
            spans = spans[1:]
        rows = []
        direct = 0
        for span in spans:
            text = span.text(source)
            folded = fold(text)
            if DELIVERY_NOTE.fullmatch(folded):
                continue
            if (HEADER_OPERATION.match(folded) or SIGNAL.match(text) or EDIT_PREFIX.match(text)
                    or INTENT.match(folded) or EDIT.fullmatch(folded)):
                return None
            row = self.line_decoder.counted(source, span)
            if row:
                rows.append(row)
                direct += 1
            else:
                portion = super().interpret(' '*span.start+text)
                if any(row.get('operations') or row.get('correction') for row in portion):
                    return None
                rows.extend(portion or [self.decoder.proposal(source,span,span,None,None,'clarification',1).row])
        # Explicit line counting must be evidenced. Existing lattice output
        # remains authoritative for free text and uncertain multiline commands.
        if header and direct < 2 and len(spans) == len([r for r in rows if not r.get('pending') and r['quantity'] is not None]):
            return self._finish(rows)
        return self._finish(rows) if direct >= 2 else None

    def _finish(self, rows):
        rows = self.resolver.resolve(rows)
        seen = set()
        result = []
        for row in rows:
            row = self.intrinsic_variant(row)
            row = self.fallback(self.normalized_exact(row))
            if eligible(row):
                sku = row['items'][0]['sku']
                if sku in seen:
                    row = {**row,'review_required':True}
                seen.add(sku)
            result.append(row)
        return result

    def interpret(self, source):
        if len(source) > 24000:
            raise ValueError('Experimental input limit exceeded')
        rows = self.structured(source) if self.use_lists else None
        if rows is not None:
            return rows
        return [row for row in super().interpret(source)
                if row['quantity'] is not None or row['items'] or row.get('correction')
                or not DELIVERY_NOTE.fullmatch(fold(row['original']).strip())]

    def session(self, contextual=True):
        return RecoveryDraft(self) if contextual else ConversationDraft(self)


class RecoveryDraft(ConversationDraft):
    def submit(self, text, revision):
        self.check_revision(revision)
        if self.recovery is None:
            if self.refine(text):
                return
            if self.rows and FOLLOW.fullmatch(fold(text).translate(UNICODE_NUMBERS)):
                raise ValueError('Précisez la demande et le format à modifier.')
        super().submit(text, revision)

    def refine(self, text):
        match = FOLLOW.fullmatch(fold(text).translate(UNICODE_NUMBERS))
        if not match:
            return False
        unresolved = [row for row in self.rows if not eligible(row) and row['items']
                      and row.get('pending') in (None,'clarification') and not row.get('correction')]
        if len(unresolved) != 1:
            return False
        row, = unresolved
        variant = match['variant']
        constraints = tuple(attributes(variant))
        if not constraints and variant.endswith('unites'):
            constraints = tuple(attributes('x '+variant))
        if not constraints:
            return False
        compatible = [item for item in row['items'] if not item.get('duplicate')
                      and all(status == 'MATCH' for _, status in
                              validate(constraints,catalogue_facts(item['name'])))]
        count = quantity(match['count']) if match['count'] else row['quantity']
        if len(compatible) != 1 or type(count) is not int or not 1 <= count <= 9999:
            return False
        self.choose(row.get('intention_span',row['product_span']),compatible[0]['sku'],count,self.revision)
        return True

    def recover(self, revision, replacement=None):
        self.check_revision(revision)
        command = DECREMENT.fullmatch(fold(replacement or '').translate(UNICODE_NUMBERS))
        if self.recovery is None or not command:
            return super().recover(revision,replacement)
        source, previous = self.recovery
        if not all(map(eligible,previous)):
            return super().recover(revision,replacement)
        def matches(volume):
            constraints = tuple(attributes(volume))
            return [row for row in previous if constraints and all(
                status == 'MATCH' for _,status in validate(constraints,catalogue_facts(row['items'][0]['name'])))]
        targets = matches(command['volume'])
        others = matches(command['other']) if command['other'] else []
        count = quantity(command['count'])
        if (len(targets) != 1 or count is None or targets[0]['quantity'] <= count
                or (command['other'] and (len(others) != 1 or others[0] is targets[0]))):
            return super().recover(revision,replacement)
        replacement = replacement or ''
        if len(source)+len(replacement)+1 > 24000:
            raise ValueError('Experimental input limit exceeded')
        self.rows = [{**row,'quantity':row['quantity']-count} if row is targets[0] else row
                     for row in previous]
        self.source = source+replacement+'\n'
        self.recovery = None
        self.revision += 1
