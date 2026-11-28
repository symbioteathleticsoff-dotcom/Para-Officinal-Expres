"""Offline order interpretation experiments. Neither decoder is a live provider."""
from dataclasses import dataclass
from functools import lru_cache
import re

from catalogue import normalize
from order_language import NUMBER, amount, fold, numeric_roles

MEASURE = re.compile(r'^(?:ml|cl|cc|litres?|kg|mg|gr|g|cm|mm|m[eè]tres?|l|m|%|٪|dh|mad)\b|^[%٪]', re.I)
HARD = re.compile(r'[\r\n;؛]+')
BOUNDARY = re.compile(r'(?<!\d)[,،]|[,،](?!\d)|\s+(?:et|w|o|puis|و)\s+|\s+(?=(?:zid(?: lia)?|ajoutez?(?:-moi)?)\s)', re.I)
NUMBER_AT_START = re.compile(r'(?P<count>'+NUMBER+r')(?!\w)(?:\s*[x×]\s*|\s+)(?=\S)',re.I)
NUMBER_AT_END = re.compile(r'(?P<separator>\s*[:=]\s*|\s+[x×]\s*)(?P<count>'+NUMBER+r')\s*$',re.I)
WORD_SUFFIX = re.compile(r'\s+(?P<count>'+NUMBER+r')\s*$',re.I)
COUNT_UNIT = re.compile(r"^(?:pi[eè]ces?\s+(?:de|du|des)\s+|unit[eé]s?\s+(?:de|du|des)\s+|"
                        r"dyal\s+|dial\s+|ديال\s+|mn\s+|d['’]|de\s+)",re.I)
LEAD = re.compile(r'^(?:(?:sal[ae]m|سلام|bonjour|bonsoir|salut|mais aussi|ainsi que|3afak|afak|عافاك|svp|'
                  r'je\s+(?:voudrais|veux|prends)|il\s+me\s+faut|merci\s+de\s+pr[eé]parer|'
                  r'bghit(?:\s+commander)?|baghi|بغيت|3tini|3atini|عطيني|'
                  r'zid(?:\s+lia)?|ajoutez?(?:-moi)?|mets-moi|pr[eé]parez?)\b[\s,:،]*)+',re.I)
TRAIL = re.compile(r'(?:[\s,]+(?:svp|merci|3afak|afak|عافاك))+$',re.I)
SHARED = re.compile(r'(?P<count>'+NUMBER+r')\s+(?:de chaque|chacun|mn kol wahed|من كل واحد)\s*:',re.I)
UNCERTAIN = re.compile(r'\b(?:environ|entre|a peu pres|peut.etre|chi|shi|بين)\b',re.I)
NONORDER = re.compile(r"^(?:vous avez|avez-vous|wach|wash|ch7al|quel prix|combien|ne (?:mets|prends|veux) pas|ma bghit)\b",re.I)
CONDITION = re.compile(r"\b(?:ila|sinon|sauf si|si (?:dispo|possible|vous)|condition|wla)\b",re.I)
NEGATIVE = re.compile(r"\b(?:sans|sauf|machi|ماشي|bla|pas|ni)\b",re.I)
EDIT = re.compile(r'^(?:(?:la|non)\s+)?(?:(?P<target>.+?)\s+)?'
                  r'(?P<verb>dir(?: ghi)?|mets(?:-en)?|finalement|zid(?: lia)?|'
                  r'n9es|retire|enleve)\s+(?P<count>'+NUMBER+r')$',re.I)
UNRESOLVED_OPERATION = re.compile(r'\b(?:remplace|annule|au lieu de|inverse|double les|retire|supprime|'
                                  r'finalement|n9es|dir ghi|mettez-en|hiyed\w*|7y(?:e)?d\w*)\b',re.I)
UNICODE_NUMBERS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٪', '01234567890123456789%')
CONNECTORS = {'et','w','o','puis','و'}
MODES = {'line','lattice'}
REVIEW_MARGIN = 0.65


@dataclass(frozen=True)
class Span:
    start: int
    end: int

    def text(self, source):
        return source[self.start:self.end]

    def stripped(self, source, marks=' \t\r\n,،;؛.!?'):
        raw = self.text(source)
        left = len(raw) - len(raw.lstrip(marks))
        end = len(raw.rstrip(marks))
        return Span(self.start+left,self.start+max(left,end))


@dataclass
class Hypothesis:
    score: float
    row: dict


def quantity(raw):
    translated = raw.translate(UNICODE_NUMBERS)
    value = amount(translated)
    return value if type(value) is int and 1 <= value <= 9999 else None


def mapped_match(pattern, source, span):
    # Digit translation is length-preserving. Original offsets remain authoritative.
    return pattern.match(span.text(source).translate(UNICODE_NUMBERS))


def with_lead_removed(source, span):
    match = LEAD.match(span.text(source))
    return Span(span.start+match.end(),span.end) if match else span


def no_split_inside_number(source, at, patterns):
    return any(match.start() < at < match.end() for match in patterns)


def denominator_span(source, clause, found, kind):
    a,b = found.span('count')
    if kind == 'prefix':
        end = found.end()
        after = clause.text(source)[end:]
        unit = COUNT_UNIT.match(after)
        product = Span(clause.start+end+(unit.end() if unit else 0),clause.end)
    else:
        product = Span(clause.start,clause.start+found.start())
    return Span(clause.start+a,clause.start+b), product.stripped(source)


def boundaries(source, span):
    content = span.text(source)
    compound_numbers = list(re.finditer(r'(?<!\w)'+NUMBER+r'(?!\w)',content,re.I))
    for separator in BOUNDARY.finditer(content):
        if no_split_inside_number(source,separator.start()+1,compound_numbers):
            continue
        offset = span.start+separator.end()
        tail = Span(offset,span.end).stripped(source)
        if tail.start>=tail.end:
            continue
        if separator[0].strip() in CONNECTORS or not separator[0].strip():
            after_lead = with_lead_removed(source,tail)
            count = mapped_match(NUMBER_AT_START,source,after_lead)
            if not count or MEASURE.match(after_lead.text(source)[count.end():].translate(UNICODE_NUMBERS)):
                continue
        yield (span.start+separator.start(),span.start+separator.end())


class Decoder:
    def __init__(self,index,mode):
        if mode not in MODES:
            raise ValueError('Unknown experimental decoder')
        self.index = index
        self.mode = mode

    @lru_cache(maxsize=2048)
    def lookup(self, wording, allow_sku=False):
        return self.index.find(wording.translate(UNICODE_NUMBERS),limit=8,allow_sku=allow_sku)

    def binding(self,source,clause,shared=None,standalone=False):
        inner = with_lead_removed(source,clause)
        raw = inner.text(source)
        trail = TRAIL.search(raw)
        if trail:
            inner = Span(inner.start,inner.start+trail.start()).stripped(source)
        internal = inner.text(source).translate(UNICODE_NUMBERS)
        prefix = NUMBER_AT_START.match(internal)
        suffix = NUMBER_AT_END.search(internal)
        uncertain = UNCERTAIN.search(fold(internal))
        status = ('information' if NONORDER.match(fold(clause.text(source))) else
                  'condition' if CONDITION.search(fold(internal)) else
                  'clarification' if NEGATIVE.search(fold(internal)) or
                  UNRESOLVED_OPERATION.search(fold(internal)) else None)
        if uncertain:
            # Extract the product side of a count range without assuming a count.
            approximation = re.match(r'^(?:environ\s+'+NUMBER+r'|entre\s+'+NUMBER+
                                     r'\s+et\s+'+NUMBER+r')\s+(?:de\s+)?',internal,re.I)
            product = Span(inner.start+approximation.end(),inner.end) if approximation else inner
            return self.proposal(source,clause,product,None,None,status or 'quantity_unclear',1)
        options = []
        explicit_code = bool(standalone and prefix and re.fullmatch(r'\s*[x×]\s*',internal[prefix.end('count'):prefix.end()],re.I)
                             and internal[prefix.end():] in self.index.products)
        if explicit_code:
            count,product = denominator_span(source,inner,prefix,'prefix')
            value = quantity(count.text(source))
            return self.proposal(source,clause,product,count,value,status or (
                'invalid_quantity' if value is None else None),3.5,allow_sku=True)
        if suffix and suffix.start()>0:
            options.append((*denominator_span(source,inner,suffix,'suffix'),3.5))
        if prefix and not MEASURE.match(internal[prefix.end():]):
            tail = internal[prefix.end():]
            dimension_multiplier = prefix[0].rstrip().endswith(('x','×')) and bool(MEASURE.match(
                re.sub(r'^\d+(?:[.,]\d+)?\s*','',tail)))
            if not dimension_multiplier and not re.match(r'^[.,]\d',tail):
                options.append((*denominator_span(source,inner,prefix,'prefix'),3.5))
        if not options:
            weak = WORD_SUFFIX.search(internal)
            if weak and len(internal[:weak.start()].split())>=2:
                # A terminal number can be the reference name. This alternative
                # remains review-only unless an explicit column delimiter exists.
                options.append((*denominator_span(source,inner,weak,'suffix'),.5))
        if shared is not None:
            options.append((shared,inner,3.2))
        ranked = []
        for count,product,weight in options:
            if product.start>=product.end:
                continue
            value = quantity(count.text(source))
            flagged = status or ('invalid_quantity' if value is None else None)
            ranked.append(self.proposal(source,clause,product,count,value,flagged,weight))
        ranked.append(self.proposal(source,clause,inner,None,None,status,.5))
        best = sorted(ranked,key=lambda item:item.score,reverse=True)
        if (len(best)>1 and best[0].score-best[1].score<REVIEW_MARGIN and
                best[0].row['quantity'] != best[1].row['quantity']):
            best[0].row.update(quantity=None,pending='clarification',review_required=True)
        return best[0]

    def proposal(self,source,clause,product,count,value,status,weight,allow_sku=False):
        expression = product.text(source).strip()
        match = self.lookup(expression,allow_sku) if normalize(expression) else {'total':0,'status':'none','items':[]}
        total = match['total']
        rank = 5 if total==1 else 3 if total else -4
        if total and value is not None:
            rank += 1
        if total and match.get('review_required'):
            rank -= 1.5
        # Preserve explicit variants rather than letting a truncated span score
        # through a short, accidental spelling match.
        normalized_attributes = numeric_roles(expression.translate(UNICODE_NUMBERS))
        row = {**match,'original':clause.text(source),'query':expression,'quantity':value,
               'pending':status,'intention_kind':'product',
               'numeric_attributes':normalized_attributes,
               'source_span':[clause.start,clause.end],
               'product_span':[product.start,product.end],
               'quantity_span':[count.start,count.end] if count else None}
        if value is not None and weight<1:
            row['review_required'] = True
        if ((re.fullmatch(r'(?:packs?|boites?|coffrets?|lots?)?(?:\s*\d+)?',normalize(expression)) and not allow_sku)
                or any(item.get('duplicate') for item in row['items'])):
            row.update(pending=status or 'clarification',review_required=True)
        if NONORDER.match(fold(clause.text(source))):
            row.update(quantity=None,pending='information',intention_kind='note')
        return Hypothesis(rank+weight,row)

    def clause(self,source,span,shared=None):
        candidates = list(boundaries(source,span))
        if self.mode=='line':
            # A line remains one record except explicit list punctuation and
            # connectors that start another typed count.
            starts = [span.start,*[end for _,end in candidates]]
            ends = [*[start for start,_ in candidates],span.end]
            return [self.binding(source,chunk,shared,standalone=not candidates).row for a,b in zip(starts,ends)
                    if (chunk:=Span(a,b).stripped(source)).start<chunk.end]
        # Keep two competing partitions per boundary on a bounded DAG. Every
        # edge covers a continuous source slice; nothing may disappear.
        if len(candidates)>24:
            return [self.binding(source,span,shared,standalone=not candidates).row]
        starts = [span.start,*[end for _,end in candidates]]
        ends = [*[start for start,_ in candidates],span.end]
        paths = {0:[(0,[])]}
        for i,start in enumerate(starts):
            if i not in paths:
                continue
            for j in range(i,min(len(ends),i+5)):
                chunk = Span(start,ends[j]).stripped(source)
                if chunk.start==chunk.end:
                    continue
                hypothesis = self.binding(source,chunk,shared,standalone=not candidates)
                frontier = paths.setdefault(j+1,[])
                frontier.extend((score+hypothesis.score-2.2,rows+[hypothesis.row])
                                for score,rows in paths[i])
                frontier.sort(key=lambda item:item[0],reverse=True)
                del frontier[2:]
        ranked = paths.get(len(ends),[])
        if not ranked:
            return [self.binding(source,span,shared,standalone=not candidates).row]
        best = ranked[0][1]
        if len(ranked)>1 and ranked[0][0]-ranked[1][0] < REVIEW_MARGIN:
            alternate_spans = {tuple(row['source_span']) for row in ranked[1][1]}
            best = [{**row,'review_required':True,'segmentation_uncertain':True}
                    if tuple(row['source_span']) not in alternate_spans else row for row in best]
        return best

    def interpret(self,source):
        if len(source)>24000:
            raise ValueError('Experimental input limit exceeded')
        rows = []
        shared = None
        separators = list(HARD.finditer(source))
        spans = [Span(a,b).stripped(source) for a,b in zip(
            [0,*[m.end() for m in separators]], [*[m.start() for m in separators],len(source)])]
        for span in spans:
            if span.start==span.end:
                continue
            if NONORDER.match(fold(span.text(source))):
                rows.append(self.proposal(source,span,span,None,None,'information',1).row)
                continue
            body = with_lead_removed(source,span)
            if body.start==body.end:
                continue
            scope = mapped_match(SHARED,source,body)
            if scope:
                a,b = scope.span('count')
                shared = Span(body.start+a,body.start+b)
                body = Span(body.start+scope.end(),body.end).stripped(source)
                span = body
                if span.start==span.end:
                    continue
            if self.apply_operation(source,span,rows):
                continue
            new = self.clause(source,span,shared)
            scope_text = fold(span.text(source))
            if (UNRESOLVED_OPERATION.search(scope_text) or
                    re.search(r'[,،]\s*(?:la|non|pas)\s+\d',scope_text)):
                # Until the graph can resolve this operation, neither earlier
                # choices nor same-scope choices can be presented as final.
                for row in [*rows,*new]:
                    if row['intention_kind']=='product':
                        row['review_required'] = True
            # A repeated mention remains represented and is not silently added.
            for row in new:
                if any(old['quantity'] is not None and row['quantity'] is not None and
                       normalize(old['query'])==normalize(row['query']) for old in rows):
                    row['review_required'] = True
                rows.append(row)
        return rows

    def apply_operation(self,source,span,rows):
        raw = fold(span.text(source).translate(UNICODE_NUMBERS))
        match = EDIT.fullmatch(raw)
        if not match:
            return False
        target = (match['target'] or '').strip()
        normalized = normalize(target)
        eligible = [row for row in rows if row['pending'] is None and row['quantity'] is not None and
                    (not normalized or normalized==normalize(row['query']))]
        verb = match['verb']
        value = quantity(match['count'])
        if not normalized and verb.startswith('zid') and not rows:
            return False
        eligible = [row for row in eligible if value is not None]
        if (len(eligible)!=1 or not normalized and
                sum(row['intention_kind']=='product' for row in rows)!=1):
            return False
        row = eligible[0]
        before = row['quantity']
        delta = 1 if verb.startswith('zid') else -1 if verb in {'n9es','retire','enleve'} else 0
        revised = before+delta*value if delta else value
        if not 1<=revised<=9999:
            return False
        row['quantity'] = revised
        row.setdefault('operations',[]).append({'source_span':[span.start,span.end],
            'target_span':row['product_span'],'before':before,'after':revised,'verb':verb})
        return True
