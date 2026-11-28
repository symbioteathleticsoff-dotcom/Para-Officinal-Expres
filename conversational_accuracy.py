"""Offline conversational additions around the frozen structured recovery engine."""
import re
from copy import deepcopy

from candidate_retrieval import attributes, catalogue_facts, validate
from catalogue import normalize
from dual_language import eligible
from experimental_language import NUMBER, UNICODE_NUMBERS, Span, quantity
from generalization_language import DELIVERY_NOTE, GeneralDecoder, GeneralizationInterpreter, RecoveryDraft, SUFFIX
from order_language import fold
from product_resolution import DEPENDENT, literal_title

COUNT = r'(?P<count>'+NUMBER+r')'
PURCHASE_LEAD = re.compile(r"^(?:je commande|je veux|je voudrais|jib lia|sift li|"
                           r"pour completer le rayon|je fais le reassort|عفاك عطيني|عطيني|بغيت)\b[\s,:]+", re.I)
CLOSING = re.compile(r'^(?:merci(?: bzzaf| beaucoup)?|safi|شكرا)[.! ]*$')
TRAIL_CLOSING = re.compile(r',\s*(?:merci(?: bzzaf| beaucoup)?|safi|شكرا)[.! ]*$')
CONNECTOR = re.compile(r'\s+(?:et|w|و)\s+', re.I)
SET_TOTAL = re.compile(r'^pour\s+(?P<target>[^,]+),\s*(?:mets|mettez|dir)\s+'+
                       COUNT+r'\s+(?:au total|f total)[.! ]*$',re.I)
ADD_MORE = re.compile(r'^(?:ajoute[rz]? encore|rajoute[rz]? encore|zid encore)\s+'+
                      COUNT+r'\s+(?P<target>[^,.;!?]+)[.! ]*$',re.I)
REMOVE = re.compile(r"^(?:7yed|hiyed|enleve|supprime)\s+(?P<target>[^,.;!?]+)"
                    r"(?:,\s*ma bqitch baghiha)?[.! ]*$",re.I)
SET_OLD = re.compile(r'^finalement\s+'+COUNT+r'\s+(?P<target>[^,.;!?]+),\s*pas\s+'
                     r'(?P<old>'+NUMBER+r')(?:\.\s*les\s+(?P<other>[^.]+)\s+ne changent pas)?[.! ]*$',re.I)
REPLACE_VOLUME = re.compile(
    r'^(?:(?P<other>[^,]+?)\s+khliha kif ma hiya,\s*)?'
    r'(?P<target>[^,]+?)\s+(?P<old>\d+(?:[.,]\d+)?)\s*(?:ml\s+)?'
    r'(?:bdelha|beddelha)\s+b\s+(?P<volume>\d+(?:[.,]\d+)?)\s*ml'
    r',\s*nafs l3adad[.! ]*$',re.I)
VOLUME = re.compile(r'^\d+(?:\.\d+)?ml$')
ALIAS = {'bebe':'bb','cremes':'creme','shampoo':'shampooing'}
INTRINSIC = re.compile(r'\bsans (?:sel|parfum|fluor|rincage)\b')


def identity(value):
    return [ALIAS.get(word,word) for word in normalize(value).split()]


class ConversationalDecoder(GeneralDecoder):
    def clause(self, source, span, shared=None):
        rows = super().clause(source,span,shared)
        raw = span.text(source)
        closing = TRAIL_CLOSING.search(fold(raw))
        if closing and fold(raw[:closing.start()]) == fold(raw)[:closing.start()]:
            core = self.clause(source,Span(span.start,span.start+closing.start()),shared)
            if core and all(row['items'] and row['quantity'] is not None for row in core):
                return core
        if shared is not None and len(rows)==1 and not eligible(rows[0]):
            alternatives = []
            for boundary in CONNECTOR.finditer(raw):
                left = Span(span.start,span.start+boundary.start()).stripped(source)
                right = Span(span.start+boundary.end(),span.end).stripped(source)
                pair = [self.binding(source,part,shared).row for part in (left,right)]
                verified = [self.engine.conversational_title(arm) for arm in pair]
                if all(eligible(arm) and arm['quantity_span']==[shared.start,shared.end]
                       for arm in verified) and len({arm['items'][0]['sku'] for arm in verified})==2:
                    alternatives.append(verified)
            if len(alternatives)==1:
                return alternatives[0]
        lead = PURCHASE_LEAD.match(fold(raw))
        if lead and fold(raw[:lead.end()]) != lead[0]:
            lead = None
        if not lead or shared is not None or any(row.get('operations') for row in rows):
            return rows
        alternative = super().clause(source,Span(span.start+lead.end(),span.end))
        if (alternative and all(row['quantity'] is not None and row['items'] and
                               not row.get('pending') for row in alternative)
                and not any(eligible(row) for row in rows)):
            alternative[0].update(original=source[span.start:alternative[0]['source_span'][1]],
                                  source_span=[span.start,alternative[0]['source_span'][1]])
            return alternative
        return rows


class ConversationalAccuracy(GeneralizationInterpreter):
    def __init__(self, index):
        super().__init__(index)
        self.frozen_lists = GeneralizationInterpreter(index)
        self.decoder = ConversationalDecoder(self)
        self.bags = {}
        self.families = {}
        for sku,name in index.names.items():
            self.bags.setdefault(tuple(sorted(identity(name))),[]).append(sku)
            entry = self.volume_title(name)
            if entry:
                family,volume,size = entry
                self.families.setdefault((family,volume,size),[]).append(sku)

    @staticmethod
    def volume_title(name):
        words = identity(name)
        volumes = [word for word in words if VOLUME.fullmatch(word)]
        if len(volumes)!=1:
            return None
        size = words[-1] if words[-1] in ('pm','gm') else ''
        return tuple(word for word in (words[:-1] if size else words) if word!=volumes[0]), volumes[0], size

    def replacement(self, item, old, new):
        from decimal import Decimal
        entry = self.volume_title(item['name'])
        if entry is None:
            return None
        family, volume, size = entry
        old_volume = Decimal(old.replace(',','.'))
        new_volume = Decimal(new.replace(',','.'))
        if Decimal(volume[:-2]) != old_volume or old_volume==new_volume:
            return None
        other_size = size
        if size:
            if (size=='pm' and new_volume>old_volume):
                other_size = 'gm'
            elif size=='gm' and new_volume<old_volume:
                other_size = 'pm'
            else:
                return None
        new_token = format(new_volume.normalize(),'f')+'ml'
        candidates = self.families.get((family,new_token,other_size),[])
        if len(self.families.get((family,volume,size),[]))!=1 or len(candidates)!=1:
            return None
        result = self.resolver.index.products[candidates[0]]
        return None if result.get('duplicate') else result

    def close(self):
        super().close()
        self.frozen_lists.close()

    def conversational_title(self, row):
        if (eligible(row) or not row.get('quantity_span') or row.get('pending')
                or row.get('review_required') or row.get('operations')
                or not row.get('numeric_attributes')):
            return row
        key = tuple(sorted(identity(row['query'])))
        exact = self.bags.get(key,[])
        if len(exact)!=1:
            return row
        sku, = exact
        item = self.resolver.index.products[sku]
        if item.get('duplicate'):
            return row
        # Different ordering of all title tokens is allowed. Subsets and
        # catalogue-specific qualifiers remain insufficient evidence.
        return {**row,'items':[item],'total':1,'status':'candidate',
                'resolution_evidence':'unique_full_title_token_equivalence'}

    def fallback(self, row):
        verified = self.conversational_title(row)
        return verified if verified is not row else super().fallback(row)

    def exact_intrinsic_residual(self, source, row):
        if (eligible(row) or row.get('pending') not in (None,'clarification')
                or row.get('review_required') or row.get('operations') or row.get('correction')
                or not row.get('source_span')):
            return row
        original = Span(*row['source_span']).text(source)
        expression, count = row['query'], row['quantity']
        count_span, product_span = row.get('quantity_span'), row.get('product_span')
        if count is None:
            match = SUFFIX.fullmatch(original.translate(UNICODE_NUMBERS))
            if not match or match['separator'].strip() not in (':','=','-','–','—'):
                return row
            expression, count = match['product'], quantity(match['count'])
            position = row['source_span'][0]
            count_span = [position+match.start('count'),position+match.end('count')]
            product_span = [position+match.start('product'),position+match.end('product')]
        if not count_span or count is None or len(INTRINSIC.findall(fold(expression)))!=1:
            return row
        exact = self.resolver.titles.get(normalize(expression),[])
        if len(exact)!=1:
            return row
        sku, = exact
        item = self.resolver.index.products[sku]
        if (item.get('duplicate') or literal_title(expression)!=literal_title(item['name'])
                or len(self.resolver.equivalent[tuple(sorted(normalize(expression).split()))])!=1):
            return row
        return {**row,'query':expression,'quantity':count,'quantity_span':count_span,
                'product_span':product_span,'items':[item],'total':1,'status':'candidate',
                'pending':None,'resolution_evidence':'literal_intrinsic_residual'}

    def interpret(self, source):
        if len(source)>24000:
            raise ValueError('Experimental input limit exceeded')
        # Execute the frozen parser with its own unchanged decoder and
        # retrieve the structured projection before applying a residual guard.
        rows = self.frozen_lists.structured(source)
        if rows is not None:
            selected = {row['items'][0]['sku'] for row in rows if eligible(row)}
            output = []
            for row in rows:
                verified = self.exact_intrinsic_residual(source,row)
                if verified is not row and eligible(verified):
                    sku = verified['items'][0]['sku']
                    if sku in selected:
                        verified = row
                    else:
                        selected.add(sku)
                output.append(verified)
            return output
        rows = self._interpret_conversation(source)
        guarded = set()
        for position, row in enumerate(rows):
            if position and DEPENDENT.match(fold(row['original']).strip()):
                guarded.update((position-1,position))
        return [row if position in guarded else self.conversational_title(row)
                for position,row in enumerate(rows)
                if row['quantity'] is not None or row['items'] or row.get('correction')
                or not (DELIVERY_NOTE.fullmatch(fold(row['original']).strip())
                        or CLOSING.fullmatch(fold(row['original']).strip()))]

    def _interpret_conversation(self, source):
        from accuracy_resolution import AccuracyInterpreter
        return AccuracyInterpreter.interpret(self,source)

    def session(self, contextual=True):
        return ConversationalDraft(self) if contextual else super().session(False)


class ConversationalDraft(RecoveryDraft):
    def submit(self, text, revision):
        self.check_revision(revision)
        framing = fold(text).translate(UNICODE_NUMBERS).strip()
        if self.recovery is None and self.rows:
            for verb, grammar in (('set',SET_TOTAL),('set',SET_OLD),('add',ADD_MORE),('remove',REMOVE),('replace',REPLACE_VOLUME)):
                match = grammar.fullmatch(framing)
                if match:
                    self.edit(text, verb, match)
                    return
        super().submit(text,revision)

    def edit(self, text, verb, match):
        source = self.source+text+'\n'
        if len(source)>24000:
            raise ValueError('Experimental input limit exceeded')
        args = match.groupdict()
        live = [row for row in self.rows if row.get('pending') not in
                ('cancelled','information','rejected','exclusion')]
        descriptions = [[identity(row['query'])]+[
            identity(item['name']) for item in row['items']] for row in live]

        def targets(term):
            tokens = set(identity(term))
            return [row for row,names in zip(live,descriptions)
                    if tokens and any(tokens <= set(name) for name in names)]

        found = targets(args['target'])
        if verb=='replace':
            matches = [(r,self.engine.replacement(r['items'][0],args['old'],args['volume']))
                       for r in found if eligible(r)]
            found = [r for r,item in matches if item]
            replacement = next((item for r,item in matches if item),None)
        else:
            replacement = None
        others = targets(args['other']) if args.get('other') else []
        count = quantity(args['count']) if args.get('count') else None
        row = found[0] if len(found)==1 else None
        valid = (row is not None and eligible(row) and
                 (verb=='replace' or not args.get('old') or quantity(args['old'])==row['quantity']) and
                 (not args.get('other') or (len(others)==1 and others[0] is not row)) and
                 (verb in ('remove','replace') or count is not None)
                 and (verb!='replace' or (replacement and not any(
                     item['sku']==replacement['sku'] for r in live if r is not row for item in r['items']))))
        if valid:
            after = row['quantity']+count if verb=='add' else row['quantity'] if verb=='replace' else count
            if verb=='remove' or 1 <= after <= 9999:
                row.setdefault('operations',[]).append({
                    'source_span':[len(self.source),len(source)-1],
                    'target_span':row.get('intention_span',row['product_span']),
                    'before':row['quantity'],'after':0 if verb=='remove' else after,'verb':verb})
                if verb=='remove':
                    row['pending'] = 'cancelled'
                elif verb=='replace':
                    row.update(items=[replacement], total=1, query=replacement['name'])
                else:
                    row['quantity'] = after
                self.source = source
                self.revision += 1
                return
        prior = deepcopy(self.rows)
        self.engine.decoder.hold(source,Span(len(self.source),len(source)-1),
                                 self.rows,found or live,'unresolved_conversational_edit')
        self.recovery = (source,prior)
        self.source = source
        self.revision += 1

    def search_pending(self, intention_span, description, revision):
        self.check_revision(revision)
        if self.recovery is not None:
            raise ValueError('Resolve the pending correction first')
        rows = [row for row in self.rows if row.get('intention_span',row['product_span'])==intention_span]
        if (len(rows)!=1 or eligible(rows[0]) or not isinstance(description,str)
                or not 1 <= len(description.strip()) <= 240):
            raise ValueError('Choose one unresolved product intention')
        row, = rows
        if row.get('pending') not in (None,'clarification') or row.get('correction'):
            raise ValueError('This intention requires a separate correction')
        candidates = self.engine.resolver.index.find(description,limit=12,allow_sku=False)['items']
        constraints = tuple(attributes(row['query']))
        compatible = [item for item in candidates if all(status!='CONTRADICTION' for _,status in
                      validate(constraints,catalogue_facts(item['name'])))]
        if not compatible:
            raise ValueError('No compatible catalogue result')
        row.update(items=compatible,total=len(compatible),review_required=True,
                   pending=None,status='candidate' if len(compatible)==1 else 'ambiguous')
        self.revision += 1
        return compatible

    def recover(self, revision, replacement=None):
        if replacement and self.recovery is not None:
            self.check_revision(revision)
            framing = fold(replacement).translate(UNICODE_NUMBERS).strip()
            if any(grammar.fullmatch(framing) for grammar in (SET_TOTAL,SET_OLD,ADD_MORE,REMOVE,REPLACE_VOLUME)):
                restored = ConversationalDraft(self.engine)
                restored.source, restored.rows = deepcopy(self.recovery)
                restored.revision = self.revision
                restored.submit(replacement,revision)
                self.__dict__.update(restored.__dict__)
                return
        return super().recover(revision,replacement)
