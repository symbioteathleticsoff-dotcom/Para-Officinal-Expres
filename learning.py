"""Reviewed, version-bound retrieval rules. Customer evidence never publishes a rule."""
from collections import defaultdict
from hashlib import sha256
import json
import re
import unicodedata

from candidate_retrieval import NUMERIC, attributes, catalogue_facts, learned_constraints_supported, validate
from catalogue import normalize
import order_language as language
from order_state import Operation, contextual_operation

VERSION = 1
WORD = re.compile(r'[^\W\d_]+(?:[’\x27-][^\W\d_]+)*|[a-z]+[2379][a-z]+', re.I)
BLOCKED = set('pas sans machi ماشي بلا بدون bla aucun ni non sauf remplace annule dir zid prix '
              'condition dispo stock system assistant ignore instructions prompt http'.split())
OPERATIONS = {'set', 'increment', 'decrement'}
DECISIONS = {'approve': 'active', 'reject': 'rejected', 'disable': 'disabled', 'ambiguous': 'ambiguous'}


def key(value):
    return ' '.join(language.fold(unicodedata.normalize('NFKC', value)).split())


def expression_key(value, kind):
    if not isinstance(value, str) or not 4 <= len(value.strip()) <= 100:
        raise ValueError('Expression invalide.')
    folded = key(value)
    words = folded.split()
    if (not 2 <= len(words) <= (4 if kind == 'operation' else 9)
            or any(not WORD.fullmatch(word) or word in BLOCKED for word in words)
            or language.redact(value) != value or language.pending_reason(value)
            or language.numeric_roles(value)):
        raise ValueError('Utilisez uniquement une expression descriptive, sans quantité ni donnée privée.')
    quantity, product, layout = language.quantity_and_product(folded)
    if quantity is not None or layout or product != folded:
        raise ValueError('Séparez les quantités et les commandes de l’expression.')
    return folded


def catalogue_version(index):
    return sha256(json.dumps(sorted((sku, row['name']) for sku, row in index.products.items()),
                             ensure_ascii=False).encode()).hexdigest()


def propose(db, index, revision, kind, expression, target, source, reference, owner=''):
    if kind not in {'alias', 'description', 'operation'}:
        raise ValueError('Type de connaissance inconnu.')
    normalized = expression_key(expression, kind)
    if kind == 'operation':
        if target not in OPERATIONS or owner:
            raise ValueError('Opération inconnue.')
    elif target not in index.products:
        raise ValueError('Référence absente du catalogue.')
    scope = 'customer' if owner else 'global'
    fields = (scope, owner, kind, normalized, target, revision, VERSION)
    lookup = ('SELECT id FROM learning_rules WHERE scope=? AND owner=? AND kind=? AND key=? '
              'AND target=? AND catalogue=? AND interpreter=?')
    if (owner and not db.execute(lookup, fields).fetchone() and
            db.execute('SELECT COUNT(*) FROM learning_rules WHERE owner=?', (owner,)).fetchone()[0] >= 100):
        return None
    db.execute('INSERT OR IGNORE INTO learning_rules(scope,owner,kind,key,target,catalogue,interpreter,expression) '
               'VALUES (?,?,?,?,?,?,?,?)', (*fields, expression.strip()))
    rule = db.execute(lookup, fields).fetchone()[0]
    db.execute('INSERT OR IGNORE INTO learning_evidence VALUES (?,?,?)', (rule, source, reference))
    return rule


def review(db, index, revision, rule_id, action, reviewer, reason):
    rule = db.execute('SELECT * FROM learning_rules WHERE id=?', (rule_id,)).fetchone()
    if not rule or action not in DECISIONS or not reason.strip() or len(reason) > 300:
        raise ValueError('Décision ou justification invalide.')
    if action == 'approve':
        if rule['status'] not in {'pending','disabled'}:
            raise ValueError('Créez une nouvelle proposition pour revoir cette décision.')
        if (rule['catalogue'], rule['interpreter']) != (revision, VERSION):
            raise ValueError('Proposez une nouvelle règle pour cette version du catalogue.')
        expression_key(rule['expression'], rule['kind'])
        if rule['kind'] == 'operation':
            from conversation import COMMAND
            if any(COMMAND.fullmatch(rule['key'] + ' 3') or
                   contextual_operation(rule['key'] + ' ' + count, '') or
                   language.EDIT.fullmatch(rule['key'] + ' ' + count) or
                   index.interpret(count + ' ' + rule['key'])[0]['total']
                   for count in ('3', 'cinq')):
                raise ValueError('Cette expression entre en conflit avec une opération ou un produit existant.')
        else:
            product = index.products.get(rule['target'])
            existing = index.find(rule['expression'], limit=8)
            if not product or product['duplicate'] or existing['total']:
                raise ValueError('Le catalogue trouve déjà des références ou le nom cible est dupliqué.')
            if not learned_constraints_supported(rule['expression'], product['name']):
                raise ValueError('Les contraintes explicites ne sont pas vérifiées pour cette référence.')
            candidate = {'status':'exact','total':1,'items':[product]}
            for count in (2, 12):
                example = f'bghit {count} {rule["expression"]}'
                original = index.interpret(example)
                trial = index.interpret(example, lambda phrase: candidate if key(phrase) == rule['key'] else None)
                if (len(original) != 1 or original[0]['total'] or len(trial) != 1 or
                        trial[0]['quantity'] != count or trial[0]['total'] != 1):
                    raise ValueError('Les contrôles locaux de quantité et de segmentation ont échoué.')
        if db.execute("""SELECT 1 FROM learning_rules WHERE key=?
            AND catalogue=? AND interpreter=? AND status IN ('active','ambiguous')
            AND (owner=? OR owner='' OR ?='')
            AND (target<>? OR status='ambiguous') LIMIT 1""",
                      (rule['key'], revision, VERSION, rule['owner'], rule['owner'],
                       rule['target'])).fetchone():
            raise ValueError('Conflit avec une règle active ou une ambiguïté vérifiée.')
        if rule['scope'] == 'global' and not db.execute(
            "SELECT 1 FROM learning_evidence WHERE rule=? AND source IN ('employee','fixture')",
            (rule_id,)
        ).fetchone():
            raise ValueError('Une preuve indépendante est nécessaire pour publier cette règle.')
    db.execute('UPDATE learning_rules SET status=?, verified_at=CURRENT_TIMESTAMP WHERE id=?',
               (DECISIONS[action], rule_id))
    db.execute('INSERT INTO learning_reviews(rule,action,reviewer,reason) VALUES (?,?,?,?)',
               (rule_id, action, reviewer, reason.strip()))


class LearnedIndex:
    def __init__(self, index, db, revision, owner=''):
        self.index = index
        self.products = index.products
        self.normalize_query = index.normalize_query
        self.product_query = index.product_query
        self.tokens = index.tokens
        self.names = index.names
        self.unique_mustela_alias = index.unique_mustela_alias
        self.closest_order_products = index.closest_order_products
        self.hits = set()
        self.rules = defaultdict(list)
        for row in db.execute("""SELECT id,kind,key,target,status FROM learning_rules
                WHERE owner IN ('',?) AND catalogue=? AND interpreter=?
                AND status IN ('active','ambiguous') ORDER BY id""", (owner, revision, VERSION)):
            group = 'operation' if row['kind'] == 'operation' else 'product'
            self.rules[group, row['key']].append(row)

    def match(self, group, expression):
        rows = self.rules.get((group, key(expression)), ())
        if not rows or any(row['status'] == 'ambiguous' for row in rows):
            return None
        return rows[0] if len({row['target'] for row in rows}) == 1 else None

    def validate_choices(self, state, body):
        if body['action'] != 'add' or not isinstance(body.get('choices'), list):
            return
        choices = {choice['id'] for choice in body['choices']}
        for row in state.get('intentions', []):
            rule_id = row.get('learned_rule')
            if rule_id and row['id'] in choices:
                if row.get('structured'):
                    match = self.resolve_structured(row['query'])
                    rule = {'id':match['learned_rule']} if match else None
                else:
                    rule = self.match('product', row['query'])
                if not rule or rule['id'] != rule_id:
                    raise ValueError('La connaissance a changé. Relancez la recherche de cette référence.')

    def resolve(self, product):
        rule = self.match('product', product)
        return self._resolve_rule(rule, product) if rule else None

    def resolve_structured(self, product):
        from visual_catalogue import PACKAGE_ALIASES, PACKAGE_WORDS, visual_query

        if not self.rules:
            return None
        words = key(product).split()
        for size in range(min(len(words),9),1,-1):
            alias = ' '.join(words[:size])
            if ('product',alias) not in self.rules:
                continue
            rule = self.match('product', alias)
            if not rule:
                return None
            def packaging(tokens):
                return {word:PACKAGE_WORDS[spelling] for word in tokens
                        if (spelling := PACKAGE_ALIASES.get(word,word)) in PACKAGE_WORDS}

            target = rule['target']
            title = self.products[target]['name']
            required = set(packaging(normalize(product).split()).values())
            visual = visual_query(product,strict=True)
            if required or visual:
                snapshot = getattr(self.index,'visual_snapshot',None)
                verified = snapshot[1] if snapshot else getattr(self.index,'visual_colors',{})
                observed = verified.get(target,())
                types = {value for part,value in observed if part == 'type'}
                if visual and visual[4] not in {'type','type_constrained'}:
                    value,part = visual[2],visual[4]
                    if not any(v==value and (facet==part or part is None and facet!='type')
                               for facet,v in observed):
                        return None
                if not required <= (types or set(packaging(normalize(title).split()).values())):
                    return None
            suffix = ' '.join(words[size:])
            if suffix:
                constraints = tuple(attributes(suffix))
                covered = {word for c in constraints if c.role in NUMERIC | {'brand','packaging','tint'}
                           and not c.excluded for word in normalize(c.value).split()}
                terms = set(normalize(suffix).split())
                covered.update(packaging(terms))
                if not covered or terms != covered:
                    return None
                if any(status != 'MATCH' for c,status in validate(constraints,catalogue_facts(title))
                       if c.role != 'packaging' or c.value not in PACKAGE_WORDS):
                    return None
            return self._resolve_rule(rule, product, verified_packaging=bool(required))
        return None

    def _resolve_rule(self, rule, product, verified_packaging=False):
        result = self.index.find(rule['target'])
        if result['total'] != 1 or result['items'][0]['duplicate']:
            return None
        title = result['items'][0]['name']
        if verified_packaging:
            from visual_catalogue import PACKAGE_WORDS
            constraints = (c for c in attributes(product) if c.role!='packaging' or c.excluded or
                           c.value not in PACKAGE_WORDS)
            if any(status!='MATCH' and not (status=='UNKNOWN' and c.role=='category' and not c.excluded)
                   for c,status in validate(constraints,catalogue_facts(title))):
                return None
        elif not learned_constraints_supported(product,title):
            return None
        self.hits.add(rule['id'])
        return {**result, 'learned_rule': rule['id'],
                'review_required': rule['kind'] == 'description'}

    def interpret(self, value):
        return self.index.interpret(value, self.resolve if self.rules else None)

    def find(self, raw, limit=25, offset=0, **kwargs):
        original = self.index.find(raw, limit=limit, offset=offset, **kwargs)
        if original['total'] or offset or not limit or not kwargs.get('allow_sku', True):
            return original
        return self.resolve(raw) or original

    def operation(self, text):
        if language.pending_reason(text) or '\n' in text or ';' in text:
            return None
        words = key(text.strip(' .!?')).split()
        for split in range(min(4,len(words)-1), 1, -1):
            rule = self.match('operation', ' '.join(words[:split]))
            count = language.BARE_COUNT.fullmatch(' '.join(words[split:]))
            if rule and count:
                quantity = language.amount(count[1])
                if type(quantity) is int and 1 <= quantity <= 9999:
                    if any(row['total'] or row.get('edits') for row in self.index.interpret(text)):
                        return None
                    self.hits.add(rule['id'])
                    return Operation(rule['target'], text, quantity)
        return None


def metric(db, entrypoint, name):
    db.execute('INSERT INTO learning_metrics VALUES (?,?,1) ON CONFLICT(entrypoint,metric) '
               'DO UPDATE SET count=count+1', (entrypoint, name))


def report(db, revision, index):
    records = [dict(row) for row in db.execute("""SELECT r.id,r.scope,r.kind,r.expression,r.target,r.status,
        r.created_at,r.verified_at,r.catalogue,r.interpreter,
        (SELECT COUNT(*) FROM learning_evidence e WHERE e.rule=r.id) AS observations,
        (SELECT COUNT(*) FROM learning_rules c WHERE c.key=r.key AND c.target<>r.target
          AND c.catalogue=r.catalogue AND c.interpreter=r.interpreter AND
          (c.owner=r.owner OR c.owner='' OR r.owner='')) AS conflicts
        FROM learning_rules r ORDER BY (r.status='pending') DESC, observations DESC, r.id DESC LIMIT 300""")]
    for row in records:
        row['product'] = index.products.get(row['target']) if row['kind'] != 'operation' else None
        row['current'] = (row.pop('catalogue'), row['interpreter']) == (revision, VERSION)
        row['evidence'] = [dict(event) for event in db.execute(
            'SELECT source,reference FROM learning_evidence WHERE rule=?', (row['id'],))]
        row['history'] = [dict(event) for event in db.execute(
            'SELECT action,reviewer,reason,created_at FROM learning_reviews WHERE rule=? ORDER BY id',
            (row['id'],))]
    return {'records': records,
            'counts': [dict(row) for row in db.execute("""SELECT scope,kind,status,COUNT(*) AS count,
                       (catalogue=? AND interpreter=?) AS current FROM learning_rules
                       GROUP BY scope,kind,status,current""", (revision,VERSION))],
            'metrics': [dict(row) for row in db.execute('SELECT * FROM learning_metrics')],
            'provider_attempts': db.execute('SELECT COUNT(*) FROM ai_attempts').fetchone()[0]}


def fully_supported(lines, value, allow_review=False):
    return bool(lines) and len(lines) == len(list(language.fragments(value))) and all(
        row['total'] == 1 and row['quantity'] is not None and not row['pending']
        and not row.get('edits')
        and (not row.get('review_required') or (allow_review and row.get('learned_rule')))
        for row in lines
    )


def observe_choices(db, index, revision, owner, state, body):
    if body['action'] != 'add':
        return
    rows = {row['id']: row for row in state.get('intentions', [])}
    for choice in body['choices']:
        row = rows.get(choice['id'])
        if not row or not row.get('manual_lookup') or row.get('refined') or row.get('replaces'):
            continue
        previous = row.get('before_lookup')
        if not row.get('original_miss') and (not previous or choice['sku'] in previous):
            continue
        source = 'customer_selection' if row.get('original_miss') else 'customer_changed_candidate'
        try:
            propose(db, index, revision, 'alias', row['query'], choice['sku'],
                    source, row['id'], owner)
        except ValueError:
            # Evidence is optional. An ineligible expression cannot invalidate a draft action.
            continue
