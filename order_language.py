"""Quantity vocabulary and scope for catalogue order language."""
import re
import unicodedata

def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c))

WORDS = {}
def register(number, spellings):
    for word in spellings.split('|'):
        WORDS[fold(word)] = number

FRENCH = (
    'zero','un|une','deux','trois','quatre','cinq','six','sept','huit','neuf','dix',
    'onze','douze','treize','quatorze','quinze','seize','dix-sept','dix-huit','dix-neuf',
)
DARIJA = (
    'sifr|صفر','wahed|wa7ed|wa7d|wa7da|واحد|واحدة','jouj|joj|جوج|زوج',
    'tlata|tlatha|تلاتة|ثلاثة','reb3a|rb3a|اربعة|أربعة','khamsa|khmsa|خمسة|خمسا',
    'setta|stta|ستة','seb3a|sb3a|سبعة','tmnya|tmanya|ثمانية',
    'tes3a|ts3a|تسعة','3achra|3chra|عشرة','7dach|hdach|حداش','tnash|tnach|طناش',
    'tlttach|tlettach','rb3tach','khmstach','settach','sb3tach','tmntach','ts3tach',
)
for number, words in enumerate(FRENCH):
    register(number, words)
    register(number, DARIJA[number])
for value, word in ((20,'vingt'),(30,'trente'),(40,'quarante'),(50,'cinquante'),
                    (60,'soixante'),(80,'quatre-vingt')):
    register(value, word)
    for unit in range(1, 20 if value in (60,80) else 10):
        link = ' et ' if unit == 1 and value != 80 or value == 60 and unit == 11 else '-'
        register(value+unit, word+link+FRENCH[unit].split('|')[0])
register(80,'quatre-vingts')
for value, words in ((20,'3chrin|3echrin|عشرين'),(30,'tlatin|ثلاثين'),
                     (40,'rb3in|أربعين'),(50,'khmsin|khamsin|خمسين'),
                     (60,'stin|ستين'),(70,'sb3in|سبعين'),(80,'tmanin|ثمانين'),
                     (90,'ts3in|تسعين')):
    register(value,words)
    for unit in range(1,10):
        for unit_word in DARIJA[unit].split('|'):
            for ten_word in words.split('|'):
                for join in (' o ',' w ',' ou ',' و ',' و'):
                    register(value+unit,unit_word+join+ten_word)
register(100,'cent|mya|mia|مية|مئة')
register(6,'noss douzaine|demi-douzaine|une demi-douzaine')
register(12,'douzaine|une douzaine')
register(24,'jouj douzainat|jouj douzaines|deux douzaines')
register(36,'trois douzaines|tlata douzainat')
CANONICAL_WORDS = {re.sub(r'[\s-]+',' ',key):value for key,value in WORDS.items()}
# Compile alternatives as a trie to share prefixes across compounds.
def alternatives(words):
    root = {}
    for word in words:
        node = root
        for char in word:
            node = node.setdefault(char,{})
        node[None] = {}
    def emit(node):
        branches = []
        for char, child in node.items():
            if char is not None:
                branches.append((r'[\s-]+' if char == ' ' else (r'[eéèê]' if char == 'e' else re.escape(char))) + emit(child))
        if None in node:
            branches.append('')
        return branches[0] if len(branches) == 1 else '(?:'+'|'.join(branches)+')'
    return emit(root)

NUMBER = r'(?:[+-]?\d+|' + alternatives(CANONICAL_WORDS) + ')'
COMPOUND = re.compile(r'(?<!\w)' + alternatives(
    key for key in CANONICAL_WORDS if re.search(r' (?:et|o|w|ou|و) ',key)
) + r'(?!\w)', re.I)

def amount(value):
    key = re.sub(r'[\s-]+',' ',fold(value.strip()))
    if key in CANONICAL_WORDS:
        return CANONICAL_WORDS[key]
    if re.fullmatch(r'[+-]?\d{1,5}',value.strip()):
        return int(value)
    return None

FORMATTING = dict.fromkeys(map(ord, '\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069'))
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٪', '01234567890123456789.%')
PHONE = re.compile(r'(?<!\d)(?:\+212[ .-]?|0)[5-7](?:[ .-]?\d){8}(?!\d)')
PHONE_LABEL = re.compile(r'(?i)\b(?:mon\s+)?(?:téléphone|telephone|tél\.?|tel\.?)\s*:?\s*')
MEASURE_HEAD = r'(?:ml|cc|cl|kg|mg|g|l|litres?|مل|لتر|cm|mm|m|m[eè]tres?|centim[eè]tres?|dh|mad)\b|[%٪]'
MEASURE_PREFIX = re.compile(MEASURE_HEAD, re.I)
COUNT_START = NUMBER + r'(?:\s*[x×]\s*(?=\w)|\s+(?!\s|' + MEASURE_HEAD + r'))'
ADD = r'(?:(?:w|ou|o|et)\s+|و\s*)?(?:z[iy]d(?:\s*l[iy](?:a|ya)?)?|ajoute(?:z)?(?:-moi)?|زيد(?:\s+ليا)?)'
SOME = r'(?:chi|shi|شي)\s+'
LINE_START = r'(?:' + SOME + r'(?=\w)|' + COUNT_START + r'|\d{1,5}(?=[^\W\d_]))'
TRANSCRIBED_REQUEST = r"(?:afaque\s+)?a['’]tani"
LEAD = re.compile(
    r"^(?:(?:3afak|afak|عافاك|salam(?:\s+3likom)?|bonjour|bonsoir|slt|سلام|"
    r"bghit|baghi|بغيت|(?:بغية|بريس)(?=\s+" + NUMBER + r"\s+ديال\b)|je\s+(?:voudrais|veux|prends|voulais)|il\s+me\s+(?:faut|faudrait)|"
    + TRANSCRIBED_REQUEST + r"|"
    r"3tini|عطيني|(?:jib|sift)\s+li(?:a|ya)?|(?:dir|khlli)\s+lia|khlli|"
    r"(?:merci de me|pouvez-vous)\s+(?:préparer|preparer|ajouter)|"
    r"(?:prépare|prepare|donnez|mets)(?:-moi)?|pour la commande dyali|seulement|gardez seulement|"
    r"s['’]il te pla[iî]t|" + ADD +
    r"|(?:w|o|ou|et|و)(?=\s+(?:chi|shi|شي)\b)|chi|shi|شي"
    r")(?=\W|$)(?:[\s,:،]+|$))+", re.I
)
TRAIL = re.compile(
    r"(?:[,،\s]+(?:3afak|afak|عافاك|merci|safi|svp|stp|exactement|s['’]il vous pla[iî]t))+[.!?\s]*$",
    re.I,
)
SEPARATORS = re.compile(
    r"[;؛\r\n]+|(?<!\d)[,،]|[,،](?!\d)|"
    r"\s+" + ADD + r"\s+(?=\w)|"
    r"\s+[+/]\s*(?=" + LINE_START + r")|\s+/\s+|"
    r"(?<!\d)\+\s*(?=" + LINE_START + r")|"
    r"\s+(?:(?:et|w|o)\s+|و\s*)(?=" + LINE_START + r")", re.I
)
PREFIX = re.compile(r'^(' + NUMBER + r')(?:\s*([x×])\s*|\s+)(.+)$', re.I)
COMPACT = re.compile(r'^([0-9]{1,5})([^\W\d_][\w -]*\s+.+)$', re.I)
SUFFIX = re.compile(r'^(.+?)(?:\s+[x×]\s*|\s*:\s*)(' + NUMBER + r')$', re.I)
LIST_DASH = r'\s+[-–—]\s+'
DASH_SUFFIX = re.compile(r'^(.+?)' + LIST_DASH + r'(\d{1,5})$', re.I)
MEASURE_DASH_SUFFIX = re.compile(r'^(.+?\d\s*(?:ml|cl|cc|l|litres?|mg|g|gr|kg|mm|cm|%))\s*[-–—]\s*(\d{1,5})$', re.I)
SUFFIX_UNITS = re.compile(r'^(.+?)\s+(' + NUMBER + r')\s+(?:unit[eé]s?|pi[eè]ces?)$', re.I)
FORMAT_SUFFIX_COUNT = re.compile(r'^(.+\d\s*(?:ml|cl|cc|litres?|l|mg|kg|g))\s+(\d{1,4})$', re.I)
SUFFIX_WORD = re.compile(r'^(.+?)\s+(' + NUMBER + r')$', re.I)
COUNT_WORDS = re.compile(
    r"^(?:(?:unit[eé]s?|pi[eè]ces?|flacons?)\s+(?:(?:de|du|des)\s+|d[’'])?|"
    r"(?:dyal|dial|ديال|mn|de|du|des)\s+|d[’'])", re.I
)
NOTE = re.compile(r'^(?:total\b.*|(?:merci|safi|pardon|s[\'’]il vous pla[iî]t|svp|stp)[,.! ]*$|quantit[eé] à (?:déterminer|confirmer)$|(?:produit|article)[;\t ]+(?:qte|quantit[eé])$|(?:voici\s+)?(?:la\s+)?commande(?:\s+dyali)?\s*:?$)',re.I)
ASK = re.compile(
    r"^(?:ch[7h]al|wash|wach|est-ce que|avez-vous|as-tu|vous avez|quel(?:le)?\s+(?:prix|tarif)|"
    r"combien\s+(?:co[uû]te|pour)|c['’]est combien|tu as quoi|quel est le prix)\b", re.I
)
CONDITION = re.compile(r'\b(?:ila|sinon|sauf si|si (?:dispo|vous|le prix|moins|stock|possible|encore)|s[’\']il y a|condition)\b',re.I)
ALTERNATIVE = re.compile(r'\b(?:wla|ولا|au choix|soit)\b|\bou\s+(?=\d)',re.I)
EDIT = re.compile(
    r"^(?:la\s+|non[, ]+|pardon[, ]+)?(?P<verb>zidhom|zidou|na9si|n9es|7y(?:e)?d(?:hom|o)?|"
    r"retirez?(?:-en)?|enl[eè]ve|supprime|annule|remplace(?:\s+par)?|la dir|dir|garde|finalement|non|pardon)\b"
    r"\s*(?P<rest>.*)$", re.I
)
EXCLUSION = re.compile(r'\s+(?:machi|ماشي|pas\s+(?:le|la|les|en)|sans)\s+(.+)$',re.I)
NEGATION = re.compile(r"^(?:ne\s+(?:mets|prends|commande|veux)\s+pas|ma bghit|machi|ماشي|sans)\b",re.I)
UNSAFE_CONTEXT = re.compile(r"\b(?:m[eê]me quantit[eé]|d'habitude|derni[eè]re fois|"
                            r"je ne sais pas lequel|ma3reftch|nouveau packaging)\b", re.I)
DECORATION = re.compile(r'[.!?\s]+$')
BARE_COUNT = re.compile(r'^(?:(?:quantit[eé]|qte)\s*:?\s*)?(' + NUMBER +
                        r')(?:\s+(?:unit[eé]s?|pi[eè]ces?|seulement|safi|mno))?[.!?\s]*$', re.I)

def normalize_input(value):
    return unicodedata.normalize('NFKC', value).translate(FORMATTING).translate(DIGITS)

def redact(value):
    return PHONE.sub('[téléphone masqué]',value)

QUANTITY_RANGE = re.compile(
    r'\bentre\s+' + NUMBER + r'\s+et\s+' + NUMBER + r'(?!\w)', re.I
)
UNCERTAIN_PREFIX = re.compile(
    r'^(?:(' + QUANTITY_RANGE.pattern + r')|(?:une centaine|une dizaine|une vingtaine)'
    r'|(?:environ|a peu pres|à peu près)\s+' + NUMBER + r')\s+(?:de\s+)?(?P<product>.+)$', re.I
)
EACH_PREFIX = re.compile(r'^(' + NUMBER + r')\s+(?:de chaque|chacun)\s*:\s*(.+)$', re.I)
NAMED_COUNT = re.compile(
    r'^(?P<product>.+?)\s+(?:bghit|dir\s+li(?:a|ya)?|mets?-moi)'
    r'\s+(?:(?:mno|menno|menha)\s+(?P<after>' + NUMBER + r')'
    r'|(?P<before>' + NUMBER + r')\s+(?:mno|menno|menha))$', re.I
)



def split_requests(line):
    protected = list(COMPOUND.finditer(line)) + list(QUANTITY_RANGE.finditer(line))
    start = 0
    for separator in SEPARATORS.finditer(line):
        if any(span.start() < separator.start() < span.end() for span in protected):
            continue
        # A message may begin with a connective followed by an add command.
        # Keep both together so the lead parser can consume the entire phrase.
        if (re.fullmatch(r'\s+' + ADD + r'\s+', separator[0], re.I)
                and re.fullmatch(r'(?:w|o|ou|et|و)',line[start:separator.start()].strip(),re.I)):
            continue
        # Preserve a named edit with its count, instead of splitting its verb off.
        if re.fullmatch(r'\s+' + ADD + r'\s+', separator[0], re.I):
            tail = line[separator.end():].strip()
            if BARE_COUNT.fullmatch(tail) and line[start:separator.start()].strip():
                continue
        yield line[start:separator.start()]
        start = separator.end()
    yield line[start:]

def fragments(value):
    cleaned = redact(normalize_input(value))
    lines = cleaned.splitlines()
    skip = False
    for index, line in enumerate(lines):
        if skip:
            skip = False
            continue
        if line.strip().isdecimal() and index + 1 < len(lines):
            following = lines[index + 1].strip()
            if following and not PREFIX.fullmatch(following) and not SUFFIX.fullmatch(following):
                line = line.strip() + ' ' + following
                skip = True
        # A pasted product/quantity table carries meaning in its column boundary.
        cells = re.split(r'\t+|;',line)
        if len(cells) == 2 and BARE_COUNT.fullmatch(cells[1].strip()) and cells[0].strip():
            yield line.strip(), cells[0].strip() + ' : ' + cells[1].strip()
            continue
        for part in split_requests(line):
            original = part.strip()
            if not original:
                continue
            query = PHONE_LABEL.sub('',original).replace('[téléphone masqué]','').strip(' ,:')
            query = TRAIL.sub('', LEAD.sub('', query)).strip()
            if query and not NOTE.fullmatch(query.lower().rstrip(".!?")):
                yield original, query

def dash_list_entry(query):
    match = DASH_SUFFIX.fullmatch(query) or MEASURE_DASH_SUFFIX.fullmatch(query)
    if match and not PREFIX.fullmatch(match[1]) and re.search(r'[^\W\d_]',match[1]):
        return match
    return None


def quantity_and_product(query):
    named = NAMED_COUNT.fullmatch(query)
    if named:
        return amount(named['before'] or named['after']), named['product'], 'named'
    prefix = PREFIX.fullmatch(query)
    suffix = SUFFIX.fullmatch(query) or dash_list_entry(query)
    if prefix and (prefix[2] or not suffix) and not MEASURE_PREFIX.match(prefix[3]):
        return amount(prefix[1]), COUNT_WORDS.sub('',prefix[3]).strip(), 'prefix'
    if suffix:
        return amount(suffix[2]), suffix[1].strip(), 'suffix'
    units = SUFFIX_UNITS.fullmatch(query)
    if units and not re.search(r'(?<!\w)(?:x|×|(?:pack|bo[iî]te)\s+de)$', units[1], re.I):
        return amount(units[2]), units[1].strip(), 'suffix'
    format_count = FORMAT_SUFFIX_COUNT.fullmatch(query)
    if format_count:
        return amount(format_count[2]), format_count[1], 'suffix'
    compact = COMPACT.fullmatch(query)
    if compact and not MEASURE_PREFIX.match(compact[2]):
        return amount(compact[1]), compact[2], 'compact'
    spelled = SUFFIX_WORD.fullmatch(query)
    if spelled and not spelled[2].isdigit():
        return amount(spelled[2]), spelled[1], 'word_suffix'
    return None, query, None

def pending_reason(query):
    if ASK.match(query):
        return 'information'
    if CONDITION.search(query):
        return 'condition'
    if ALTERNATIVE.search(query):
        return 'choice'
    if NEGATION.match(query):
        return 'exclusion'
    if UNSAFE_CONTEXT.search(query):
        return 'clarification'
    return None

# Product-side numeric roles are retained for review. A bare digit is never
# promoted from this metadata to a purchase quantity.
ATTRIBUTE_NUMBERS = re.compile(
    r'(?P<spf>\bSPF\s*\d+\+?)|'
    r'(?P<discount>(?:promo(?:tion)?\s*|-)\s*\d+(?:[.,]\d+)?\s*%)|'
    r'(?P<volume>(?<![\d.,])(?:\b|(?<=[x×]))\d+(?:[.,]\d+)?\s*(?:ml|cc|cl|litres?|l|مل|لتر)\b)|'
    r'(?P<weight>\b\d+(?:[.,]\d+)?\s*(?:mg|kg|gr|g)\b)|'
    r'(?P<dimension>\b\d+(?:[.,]\d+)?\s*(?:cm|mm|m)\b)|'
    r'(?P<concentration>\b\d+(?:[.,]\d+)?\s*%)|'
    r'(?P<price>\b\d+(?:[.,]\d+)?\s*(?:MAD|DH)\b)|'
    r'(?P<pack>\b(?:X\s*\d+\s+(?:unit[eé]s?|ampoules?)|'
    r'X\s*\d+(?=\s*[x×]\s*\d+(?:[.,]\d+)?\s*ml\b)|(?:pack|bo[iî]te)\s+de\s+\d+)\b)|'
    r'(?P<unspecified>\b\d+(?:[.,]\d+)?\b)', re.I
)

def numeric_roles(product):
    roles = []
    for match in ATTRIBUTE_NUMBERS.finditer(product):
        role = match.lastgroup
        if role == 'weight' and re.search(r'\d\s*g$', match[0], re.I) and re.search(
            r'\b(?:seringue|aiguille|calibre)\b', product, re.I
        ):
            role = 'gauge'
        roles.append({'role':role,'text':match[0]})
    return roles
