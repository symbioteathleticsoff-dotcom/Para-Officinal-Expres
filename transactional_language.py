"""Offline V2.4 correction transactions and conversation review."""
from copy import deepcopy
import re

from contextual_language import ContextDecoder, ContextInterpreter, EDIT_PREFIX
from dual_language import DAR_SET, eligible
from experimental_language import (EDIT as LATTICE_EDIT, NUMBER, Span,
                                   UNICODE_NUMBERS, quantity)
from order_language import fold


SET = re.compile(r'(?:reviens? [aà]|ram[eè]ne(?:-le)? [aà]|rje3ha l|ردها ل)\s+(?P<count>'+NUMBER+
                 r')(?:\s+pour\s+(?P<target>.+))?$', re.I)
DELTA = re.compile(r'(?P<verb>zidhom|zidlo|na9si|7yed|retirez-en)\s+(?P<count>'+NUMBER+r')$', re.I)
CANCEL = re.compile(r'(?:annule(?:z)?|supprime(?:z)?)\s+(?P<target>.+)$', re.I)
SIGNAL = re.compile(r'^(?:reviens?\s+[aà]|ram[eè]ne(?:-le)?\s+[aà]|rje3ha l|ردها ل|'
                    r'zidhom|zidlo|na9si|7yed\w*|retirez-en|annule\w*|supprime\w*|'
                    r'finalement|non\s+(?:pas|mets|dir|\d)|la dir|ne (?:mets|prends|veux) pas)\b', re.I)
SOFT = re.compile(r'[,،]\s*')


class TransactionalDecoder(ContextDecoder):
    def apply_operation(self, source, span, rows):
        raw = span.text(source).translate(UNICODE_NUMBERS)
        if not (SIGNAL.match(raw) or EDIT_PREFIX.match(raw) or LATTICE_EDIT.fullmatch(fold(raw))
                or DAR_SET.fullmatch(fold(raw)) or any(
                    SIGNAL.match(raw[marker.end():]) or EDIT_PREFIX.match(raw[marker.end():])
                    for marker in SOFT.finditer(raw))):
            return False
        working = deepcopy(rows)
        if not self.stage(source, span, working, raw):
            return False
        rows[:] = working
        return True

    def stage(self, source, span, rows, raw):
        command = fold(raw)
        for marker in SOFT.finditer(raw):
            tail = raw[marker.end():]
            if not (SIGNAL.match(tail) or EDIT_PREFIX.match(tail)):
                continue
            prefix = Span(span.start, span.start+marker.start()).stripped(source)
            initial = self.clause(source, prefix)
            if not initial or not any(row['quantity'] is not None for row in initial):
                continue
            rows.extend(initial)
            correction = Span(span.start+marker.end(), span.end).stripped(source)
            if self.stage(source, correction, rows, correction.text(source).translate(UNICODE_NUMBERS)):
                return True
            return False
        setting = SET.fullmatch(raw)
        delta = DELTA.fullmatch(command)
        cancel = CANCEL.fullmatch(command)
        if setting or delta or cancel:
            match = setting or delta or cancel
            target_text = match.groupdict().get('target')
            targets = self.targets(rows, target_text)
            if len(targets) != 1:
                return self.hold(source, span, rows, targets, 'scope')
            target = targets[0]
            selected = self.resolver.resolve([target])[0]
            if not eligible(selected):
                return self.hold(source, span, rows, targets, 'target_pending')
            before = target['quantity']
            after = 0 if cancel else quantity(match['count'])
            if delta and after is not None:
                after = before + (after if delta['verb'].startswith('zid') else -after)
            if not cancel and (after is None or not 1 <= after <= 9999):
                return self.hold(source, span, rows, targets, 'quantity')
            event = {'source_span': [span.start, span.end],
                     'target_span': target.get('intention_span', target['product_span']),
                     'before': before, 'after': after,
                     'verb': 'cancel' if cancel else 'delta' if delta else 'set'}
            target.setdefault('intention_span', event['target_span'])
            target.setdefault('operations', []).append(event)
            if cancel:
                target['pending'] = 'cancelled'
            else:
                target.update(quantity=after, items=selected['items'], total=1, status='candidate')
            return True
        if super().apply_operation(source, span, rows):
            return True
        lattice = LATTICE_EDIT.fullmatch(command)
        if (SIGNAL.match(raw) or EDIT_PREFIX.match(raw) or
                lattice and not lattice['verb'].startswith('zid')):
            targets = self.targets(rows, lattice['target'] if lattice else None)
            return self.hold(source, span, rows, targets, 'unresolved_instruction')
        return False

    def hold(self, source, span, rows, candidates, verb):
        previous = [{'intention_span': target.get('intention_span', target['product_span']),
                     'quantity': target['quantity'],
                     'candidate_skus': [item['sku'] for item in target['items']],
                     'prior_review': target.get('review_required')}
                    for target in candidates]
        super().hold(source, span, rows, candidates, verb)
        rows[-1]['correction'] = {
            'outcome': 'clarification',
            'message': 'Précisez le produit et la modification souhaitée.',
            'previous': previous,
        }
        return True


class TransactionalInterpreter(ContextInterpreter):
    def __init__(self, index):
        super().__init__(index)
        self.decoder = TransactionalDecoder(self.resolver)


class ConversationDraft:
    """Isolated simulated session with explicit review and a correction recovery point."""

    def __init__(self, engine):
        self.engine = engine
        self.source = ''
        self.rows = []
        self.revision = 0
        self.recovery = None

    def submit(self, text, revision):
        self.check_revision(revision)
        if self.recovery is not None:
            raise ValueError('Résolvez ou retirez la correction en attente.')
        start = len(self.source)
        source = self.source + text + '\n'
        if len(source) > 24000:
            raise ValueError('Experimental input limit exceeded')
        span = Span(start, len(source)-1).stripped(source)
        if span.start == span.end:
            raise ValueError('Saisissez un message.')
        prior = deepcopy(self.rows)
        rows = deepcopy(prior)
        if not self.engine.decoder.apply_operation(source, span, rows):
            rows.extend(self.engine.interpret(' '*start + text))
        pending = [row for row in rows if row.get('correction')]
        if pending:
            # Preserve additions in the same message while rolling back only
            # an explicitly withdrawn or retried correction.
            restored = deepcopy([row for row in rows if not row.get('correction')])
            reviews = {}
            for operation in pending:
                for target in operation['correction']['previous']:
                    reviews.setdefault(tuple(target['intention_span']), target['prior_review'])
            for row in restored:
                key = tuple(row.get('intention_span', row['product_span']))
                if key in reviews:
                    row['review_required'] = reviews[key]
            self.recovery = (source, restored)
        self.source, self.rows = source, rows
        self.revision += 1

    def recover(self, revision, replacement=None):
        self.check_revision(revision)
        if self.recovery is None:
            raise ValueError('Aucune correction en attente.')
        if replacement is None:
            self.source, self.rows = self.recovery
            self.recovery = None
            self.revision += 1
            return
        # A failed retry cannot discard the current pending transaction.
        retry = ConversationDraft(self.engine)
        retry.source, retry.rows = self.recovery
        retry.revision = self.revision
        retry.submit(replacement, revision)
        self.source, self.rows = retry.source, retry.rows
        self.recovery, self.revision = retry.recovery, retry.revision

    def choose(self, intention_span, sku, count, revision):
        self.check_revision(revision)
        if self.recovery is not None:
            raise ValueError('Résolvez la correction en attente.')
        for row in self.rows:
            if row.get('intention_span', row['product_span']) == intention_span:
                break
        else:
            raise ValueError('Produit à préciser introuvable.')
        item = next((item for item in row['items'] if item['sku'] == sku), None)
        if (item is None or type(count) is not int or not 1 <= count <= 9999
                or row['pending'] in ('cancelled', 'information', 'rejected', 'exclusion', 'condition')):
            raise ValueError('Choix ou quantité non valide.')
        row.update(items=[{**item, 'duplicate': False}], total=1, status='candidate',
                   pending=None, review_required=False, explicit_choice=True, quantity=count)
        self.revision += 1

    def check_revision(self, revision):
        if revision != self.revision:
            raise ValueError('Le brouillon a changé. Vérifiez sa version actuelle.')

    def review(self, revision):
        self.check_revision(revision)
        if self.recovery is not None:
            raise ValueError('Une correction reste à préciser.')
        cart = {}
        for row in self.rows:
            if row.get('pending') in ('cancelled', 'information', 'exclusion', 'rejected'):
                continue
            if not eligible(row):
                raise ValueError('Une référence ou quantité reste à préciser.')
            sku = row['items'][0]['sku']
            if sku in cart:
                raise ValueError('Plusieurs intentions portent sur la même référence.')
            cart[sku] = row['quantity']
        if not cart:
            raise ValueError('La commande est vide.')
        return cart
