"""Deterministic conversation turns over verified catalogue and workspace state."""
import re
from copy import deepcopy
from dataclasses import replace
from uuid import uuid4

from catalogue import normalize
from visual_catalogue import add_visual_candidates
from product_identification import identify, refresh_saved_candidates
import order_language as language
from order_state import DECREMENT_WORDS, DraftState, Operation, contextual_operation

UUID = re.compile(r'[a-f0-9]{32}')
COUNT = r'(?P<count>.+?)'
COMMAND = re.compile(
    rf"^(?P<verb>zid(?: lia)?|ajoute(?:-moi)?|{DECREMENT_WORDS}|retire|enlève|dir(?: ghi)?|mets(?:-en)?) "
    + COUNT + r"(?: (?:de |du |la |le |dyal )?(?P<target>.+))?$", re.I
)
FORMAT_MEASURE = r'\d+(?:[.,]\d+)?\s*(?:ml|cc|cl|litres?|l|g|kg)'
FORMAT = re.compile(r'^(?:(?:le |la )?(?:grand|petit)(?: format)?|' + FORMAT_MEASURE
                    + r'|bla teinte|sans teinte)$')
REPLACEMENT = re.compile(r'(?:remplacez?|beddel|bdel|بدل)(?:\s+(?:lia|liya|li|ليا))?'
                         r'\s+(.+?)\s+(?:par|b|ب)\s+(.+)')
KEEP_QUANTITY = re.compile(r'(?:\s*[,،;]\s*|\s+)(?:khlli|khli|kheli|garde[rz]?)\s+'
                           r'(?:(?:la )?meme|nafs)\s+(?:quantite|lquantite|l quantite)\s*$')
ADD_BACK = re.compile(r'(?:add(?:\s+it)?\s+back|remets?\s+de\s+nouveau|rajoute\s+de\s+nouveau)\s+(.+)')


def pending(state):
    return state.setdefault('intentions', [])


def messages(db, token):
    return [dict(row) for row in db.execute(
        'SELECT request,customer,assistant,event,seconds,created_at FROM conversation_messages '
        'WHERE conversation=? ORDER BY rowid', (token,)
    )]


def active_targets(state, products):
    rows = [{'id': sku, 'query': products.get(sku, {}).get('name', sku),
                 'quantity': quantity, 'cart': True}
                for sku, quantity in state['cart'].items()]
    return rows + [row for row in pending(state) if not row.get('replaces')]


def selected(rows, target):
    target = language.fold(target).strip()
    if target in {'le premier', 'la premiere', 'dak louwel'}:
        return rows[:1]
    if target in {'le deuxieme', 'la deuxieme'}:
        return rows[1:2]
    if target in {'les deux derniers', 'les deux dernieres'}:
        return rows[-2:] if len(rows) >= 2 else []
    if not target or target in {'en', 'mno', 'le', 'la', 'lui', 'ce produit', 'celui-la', 'celle-la'}:
        return rows if len(rows) == 1 else []
    terms = set(normalize(target).split())
    return [row for row in rows if terms and terms <= set(normalize(row['query']).split())]


def apply_quantity(state, rows, operation, multiple=False):
    if not rows or (len(rows) > 1 and not multiple):
        return 'Quelle référence souhaitez-vous modifier ? Précisez son nom.'
    changes = []
    for row in rows:
        if operation.action == 'half' and (not row['quantity'] or row['quantity'] % 2):
            return 'Indiquez une quantité entière pour cette référence.'
        draft = DraftState(normalize)
        draft.append({**row, 'intention_kind': 'product', 'pending': None})
        edit = replace(operation, target='', target_id=1)
        if edit.action == 'half':
            edit = replace(edit, action='set', quantity=row['quantity'] // 2)
        if not draft.edit(edit):
            return 'Précisez une quantité entière valide pour cette référence.'
        changes.append((row, draft.rows[0]['quantity']))
    for row, quantity in changes:
        if row.get('cart'):
            if quantity:
                state['cart'][row['id']] = quantity
            else:
                del state['cart'][row['id']]
        elif quantity:
            row['quantity'] = quantity
            row.pop('quantity_invalid', None)
            if row.get('pending') == 'invalid_quantity':
                row['pending'] = None
        else:
            pending(state).remove(row)
    return 'Brouillon mis à jour.'


def add_intentions(state, lines, replaces=None):
    for line in lines:
        if line.get('intention_kind') == 'note' or line.get('pending') in {'cancelled', 'rejected'}:
            continue
        if not replaces and line['items'] and line['quantity'] is not None and language.dash_list_entry(line['original']):
            # Replace an unchanged, unparsed copy of this same line on retry.
            pending(state)[:] = [row for row in pending(state) if not (
                row.get('original_miss') and not row['skus'] and row['quantity'] is None
                and not row.get('manual_lookup') and not row.get('replaces')
                and row['original'] == line['original'] and row['query'] == line['original'])]
        key = (normalize(line['query']), tuple(item['sku'] for item in line['items']))
        if not line.get('structured') and not replaces and any(not row.get('replaces') and
                                key == (normalize(row['query']), tuple(row['skus'])) for row in pending(state)):
            # Identical subsequent requests need an explicit increment or a separate review.
            existing = next(row for row in pending(state)
                            if not row.get('replaces') and key == (normalize(row['query']), tuple(row['skus'])))
            if line['quantity'] and existing['quantity'] and line['quantity'] + existing['quantity'] <= 9999:
                existing['quantity'] += line['quantity']
                continue
        if len(pending(state)) >= 300:
            raise ValueError('Too many pending intentions')
        pending(state).append({
            'id': uuid4().hex, 'query': line['query'], 'original': line['original'],
            'quantity': line['quantity'] if type(line['quantity']) is int and 1 <= line['quantity'] <= 9999 else None,
            'skus': [item['sku'] for item in line['items']], 'total': line['total'],
            'pending': line.get('pending'), 'review_required': bool(line.get('review_required') or replaces),
            'learned_rule': line.get('learned_rule'),
            **({'quantity_invalid': True} if line.get('quantity_invalid') else {}),
            **({'brand_suggestion':line['brand_suggestion']} if line.get('brand_suggestion') else {}),
            **({field:line[field] for field in ('structured', 'source_span', 'product_span', 'quantity_span')}
               if line.get('structured') else {}),
            **({'visual':line['visual'], 'candidate_set':uuid4().hex, 'visual_skus':[item['sku'] for item in line['items']],
                 'visual_supported_skus':[item['sku'] for item in line['items'] if item.get('visual_match')],
                 'visual_proposed_skus':[item['sku'] for item in line['items'] if item.get('visual_compatibility')=='proposed'],
                 'visual_unknown_skus':[item['sku'] for item in line['items'] if item.get('visual_compatibility')=='unknown']}
               if line.get('visual') else {}),
            'original_miss': not line['total'] and not line.get('pending'),
            'replaces': replaces
        })


def merge_sku_intentions(index, state):
    """Combine requests for the same resolved catalogue reference."""
    rows = pending(state)
    if len(rows) < 2:
        return
    by_sku = {}
    merged = []
    for row in rows:
        merged.append(row)
        if (row.get('pending') not in {None, 'clarification', 'invalid_quantity'}
                or any(row.get(flag) for flag in ('replaces', 'visual', 'learned_rule'))):
            continue
        candidates = {**row, 'items': [index.products[sku] for sku in row['skus']
                                      if sku in index.products]}
        refresh_saved_candidates(index, candidates)
        quantity = candidates.get('quantity')
        if quantity is None and not any(candidates.get(flag) for flag in
                                        ('pending', 'quantity_invalid', 'quantity_span')):
            quantity = 1
        candidates['quantity'] = quantity
        items = candidates['items']
        sku = row.get('selected_sku')
        if 'selected_sku' not in row and candidates['total'] == len(items) == 1 and not items[0].get('duplicate'):
            sku = items[0]['sku']
        if not any(item['sku'] == sku for item in items):
            continue
        previous = by_sku.get(sku)
        if previous is None:
            by_sku[sku] = (row, candidates)
            continue
        target, original = previous
        count = min(9999, original['quantity'] + quantity) if None not in (original['quantity'], quantity) else None
        target.update(query=index.products[sku]['name'], skus=[sku], total=1,
                      selected_sku=sku, original_miss=False, quantity=count,
                      pending='clarification' if count is None else None,
                      review_required=bool(target.get('review_required') or candidates.get('review_required')))
        original['quantity'] = target['quantity']
        merged.pop()
    rows[:] = merged


def turn(index, state, text, structured=None, history=None):
    merge_sku_intentions(index, state)
    clean = language.redact(language.normalize_input(text))
    folded = language.fold(clean).strip(' .!?')
    rows = active_targets(state, index.products)
    before = turn_snapshot(state)
    undo = draft_snapshot(state)
    restore = ADD_BACK.fullmatch(folded)
    if restore:
        target = restore[1].removeprefix('the ')
        reply, event = restore_removed(index, state, rows, target, history() if history else ())
    else:
        reply, event = interpret_turn(index, state, clean, folded, rows, structured, text)
    merge_sku_intentions(index, state)
    after = turn_snapshot(state)
    if before != after:
        event['operations'] = [{'target':key,'before':before.get(key),'after':after.get(key)}
                               for key in dict.fromkeys([*before,*after]) if before.get(key)!=after.get(key)]
        state.pop('draft_undo', None)
        if any(operation['before'] for operation in event['operations']):
            state['draft_undo'] = undo
    original = language.redact(text) if event.get('route') == 'structured' else clean
    return original, reply, event


def draft_snapshot(state):
    return {'cart':dict(state['cart']), 'intentions':deepcopy(pending(state))}


def restore_removed(index, state, rows, target, history):
    if selected([row for row in rows if row.get('cart') or not row.get('original_miss')], target):
        return 'Cette référence figure déjà dans le brouillon.', {}
    consumed = set()
    for request, event in history:
        consumed.update(tuple(key) for key in event.get('restored_removals', ()))
        matches = []
        for operation in event.get('operations', ()):
            key, before = operation['target'], operation['before']
            if not before or operation['after'] is not None or (request, key) in consumed:
                continue
            sku = key.removeprefix('cart:') if key.startswith('cart:') else None
            product = index.products.get(sku) if sku else None
            if sku and not product:
                continue
            query = product['name'] if product else before.get('query', '')
            if selected([{'query':query}], target):
                matches.append((key, sku, query, before))
        if len(matches) > 1:
            return 'Quelle référence souhaitez-vous rétablir ? Précisez son format.', {}
        if matches:
            key, sku, query, before = matches[0]
            quantity = before['quantity']
            if sku:
                state['cart'][sku] = quantity
            elif (before.get('pending') is None and before.get('skus')
                  and all(sku in index.products for sku in before['skus'])):
                items = [index.products[sku] for sku in before['skus']]
                add_intentions(state, [{'query':query, 'original':query, 'quantity':quantity,
                                       'items':items, 'total':len(items), 'review_required':True}])
            else:
                return 'Précisez la référence et la quantité à rétablir.', {}
            return 'Référence rétablie dans le brouillon.', {'restored_removals':[(request,key)]}
    return 'Aucun retrait correspondant trouvé dans cette conversation. Indiquez la quantité souhaitée.', {}


def turn_snapshot(state):
    return {
        **{f'cart:{sku}':{'quantity':quantity} for sku,quantity in state['cart'].items()},
        **{row['id']:{'quantity':row['quantity'],'query':row['query'],
                      'pending':row['pending'],'skus':tuple(row['skus'])} for row in pending(state)},
    }

def interpret_turn(index, state, clean, folded, rows, structured=None, source=None):
    if folded in {'bonjour', 'salam', 'salut', 'bonsoir', 'salam alaykom'}:
        return 'Bonjour ! Quels produits souhaitez-vous préparer ?', {}
    if folded in {"safi", "c'est bon", 'c’est bon', 'valide', 'confirme', 'confirmer', 'valider la commande'}:
        return 'Vérifiez les références et les quantités avant de confirmer.', {'action': 'review'}
    if folded in {'resume', 'recapitulatif', 'resume de ma commande', 'ou en est ma commande'}:
        return f"{len(state['cart'])} référence(s) dans le brouillon et {len(pending(state))} demande(s) à traiter.", {}
    if folded in {'annule tout', 'annule koulchi', 'annule la commande entiere'}:
        return 'Voulez-vous vider ce brouillon et retirer ses demandes en attente ?', {'action': 'clear'}
    if re.fullmatch(r'(?:enregistre|sauvegarde)(?: mon| le)? brouillon', folded):
        return 'Votre brouillon est enregistré dans cette conversation.', {}
    if re.fullmatch(r'(?:.* )?(?:assistance|un humain|un conseiller|une conseillere)', folded):
        return 'Ouvrez Aide pour consulter les options de cette session de test.', {}
    if re.match(r'^(?:recommande|renouvelle|refais)\b', folded):
        return 'Vous pouvez reprendre les références d’une commande simulée.', {'action': 'orders'}
    info = re.fullmatch(r"^(?:est-ce que )?(?:vous avez|avez-vous|cherch(?:e|er)|identifi(?:e|er)|"
                    r"decris|description de|quel est le prix de|c.est quoi)\s+(.+)", folded)
    if info:
        result = index.find(info[1], limit=6)
        reply = ('Voici les références du catalogue. Prix et stocks indisponibles.'
                 if result['items'] else 'Aucune référence trouvée. Précisez le nom ou le format.')
        return reply, {'skus': [item['sku'] for item in result['items']]}
    if FORMAT.fullmatch(folded):
        targets = [row for row in pending(state) if row['total'] != 1 or row['pending'] or row['review_required']]
        if len(targets) != 1:
            return 'À quel produit correspond cette précision ?', {}
        row = targets[0]
        if row['pending'] in {'condition','information','exclusion'}:
            return 'Cette demande est conditionnelle ou exclue. Reformulez la demande avant de l’ajouter.', {}
        if folded.startswith(('bla ', 'sans ')):
            result = index.interpret(row['query'] + ' sans teinte')[0]
        else:
            base = re.sub(r'\s+li\s+(?:khder|khdar|zreq|byed|7mer)$', '', row['query'], flags=re.I)
            if 'grand' in folded or 'petit' in folded:
                result = index.find(base, limit=25)
                volumes = [(item, [int(value) for value in re.findall(r'\b(\d+)\s*ml\b', item['name'], re.I)])
                           for item in result['items']]
                measured = [(item, max(values)) for item, values in volumes if values]
                if not measured or result['total'] > len(result['items']):
                    return 'Quel volume recherchez-vous ? Indiquez par exemple « 473 ml ».', {}
                edge = (max if 'grand' in folded else min)(volume for _, volume in measured)
                matches = [item for item, volume in measured if volume == edge]
                result = {'items': matches[:8], 'total': len(matches)}
            else:
                measurement = normalize(folded)
                result = index.find(base + ' ' + measurement, limit=25)
                matches = [item for item in result['items']
                           if measurement in index.names[item['sku']].split()]
                result = {'items': matches[:8], 'total': len(matches)}
        if not result['items']:
            return 'Aucun format correspondant trouvé. Cette demande reste en attente.', {}
        row.update(skus=[item['sku'] for item in result['items']], total=result['total'],
                   pending=None, review_required=True, suggested=None, refined=True, learned_rule=None)
        row.pop('candidate_set', None)
        row.pop('selected_sku', None)
        if not folded.startswith(('bla ', 'sans ')) and base != row['query']:
            return 'Le format est affiché dans le brouillon. La couleur reste à vérifier.', {}
        return 'Vérifiez le format dans le brouillon et choisissez la référence.', {}
    if folded in {'le premier', 'le deuxieme', 'le dernier'}:
        visual_rows = [row for row in pending(state) if row.get('candidate_set')]
        choices = ([row for row in visual_rows if len(row['skus']) > 1 and row['visual_skus']==row['skus']]
                   if visual_rows else [row for row in pending(state) if len(row['skus']) > 1])
        if visual_rows and len(visual_rows) != 1:
            return 'À quelle demande correspond ce choix ?', {}
        if len(choices) == 1:
            index_in_list = {'le premier': 0, 'le deuxieme': 1, 'le dernier': -1}[folded]
            row = choices[0]
            row['suggested'] = row['skus'][index_in_list]
            row.pop('selected_sku', None)
            return 'Vérifiez la référence proposée dans le brouillon avant de l’ajouter.', {}
    replacement = REPLACEMENT.fullmatch(KEEP_QUANTITY.sub('', folded))
    if replacement and replacement[2] not in {"l'autre", 'l’autre'}:
        matches = selected(rows, replacement[1].removeprefix('le ').removeprefix('la '))
        if len(matches) != 1:
            return 'Quelle référence souhaitez-vous remplacer ?', {}
        target = matches[0]
        if target.get('pending') in {'condition','information','exclusion'}:
            return 'Cette demande doit être reformulée avant son remplacement.', {}
        query = replacement[2]
        if re.fullmatch(FORMAT_MEASURE, query):
            old_terms = normalize(target['query']).split()
            source_terms = set(normalize(replacement[1]).split())
            measures = [term for term in old_terms if re.fullmatch(r'\d+(?:\.\d+)?(?:ml|g)',term)]
            specified = [term for term in measures if term in source_terms]
            if len(specified or measures) != 1:
                return 'Quel format souhaitez-vous remplacer ?', {}
            old_measure = (specified or measures)[0]
            new_measure = normalize(query)
            terms = [new_measure if term == old_measure else term for term in old_terms]
            query = ' '.join(terms)
            pool = set.intersection(*(set(index.tokens.get(term, ())) for term in terms))
            exact = [sku for sku in sorted(pool) if sorted(index.names[sku].split()) == sorted(terms)]
            skus = exact or sorted(pool)
            if not skus:
                return 'Aucun format correspondant trouvé. Précisez la référence de remplacement.', {}
            result = {'items':[index.products[sku] for sku in skus[:8]],'total':len(skus)}
        else:
            result = index.find(query, limit=8)
        if not result['items'] and not target.get('cart'):
            return 'Aucune référence trouvée pour le remplacement. Précisez le nom ou le format.', {}
        if target.get('cart'):
            if any(row.get('replaces') == target['id'] for row in pending(state)):
                return 'Un remplacement est déjà en attente pour cette référence.', {}
            add_intentions(state, [{**result, 'query': query, 'original': clean,
                                   'quantity': target['quantity']}], replaces=target['id'])
        else:
            target.update(query=query, skus=[item['sku'] for item in result['items']],
                          total=result['total'], pending=None, review_required=True, suggested=None, refined=True, learned_rule=None)
            target.pop('candidate_set', None)
            target.pop('selected_sku', None)
        if not result['items']:
            return 'Aucune référence trouvée pour le remplacement. Précisez le nom ou le format.', {}
        return 'Vérifiez la référence de remplacement dans le brouillon.', {}
    if folded in {'la machi hadak', "remplace-le par l'autre", 'remplace le par l autre'}:
        suggested = [row for row in pending(state) if row.get('suggested')]
        if len(suggested) == 1:
            row = suggested[0]
            alternatives = [sku for sku in row['skus'] if sku != row['suggested']]
            row['suggested'] = alternatives[0] if len(alternatives) == 1 else None
        return 'Choisissez une autre référence dans le brouillon ou précisez le produit à remplacer.', {}
    removal_text = re.sub(r'^finalement(?:\s*[,،]\s*|\s+)', '', folded)
    removal = re.fullmatch(r'(?:hiyed|7yed|retire|supprime|enleve)\s+(.+)', removal_text)
    one_fragment = len(list(language.fragments(clean))) == 1
    operation = contextual_operation(clean, clean) if one_fragment else None
    if not operation and '\n' not in clean and ';' not in clean:
        command_text = re.sub(r'^(?:la|non)[, ]+\s*(?=dir|mets)', '', clean.strip(' .!?'), flags=re.I)
        command = COMMAND.fullmatch(command_text) if one_fragment else None
        if command:
            count = language.BARE_COUNT.fullmatch(command['count'])
            if count:
                verb = language.fold(command['verb'])
                action = ('increment' if verb.startswith(('zid', 'ajoute')) else
                          'decrement' if re.fullmatch(DECREMENT_WORDS, verb) or verb in {'retire','enleve'} else 'set')
                operation = Operation(action, clean, language.amount(count[1]), command['target'] or '')
    if operation and operation.quantity is not None:
        targets = selected(rows, operation.target)
        # Explicit named additions of a different product still use catalogue interpretation.
        reference = language.fold(operation.target)
        if (targets or not reference or operation.action != 'increment' or
                re.match(r'^(?:ce produit|celui|celle|daa?k|l.autre|les deux)\b', reference)):
            return apply_quantity(state, targets, operation), {}
    if removal and len(list(language.fragments(removal_text))) == 1:
        target = removal[1]
        return apply_quantity(state, selected(rows, target), Operation('set', clean, 0),
                              multiple=target.startswith('les deux dernier')), {}
    if folded in {'noss lquantite', 'la moitie', 'divise par deux'}:
        return apply_quantity(state, selected(rows, ''), Operation('half', clean)), {}
    bare = language.BARE_COUNT.fullmatch(clean.strip(' .!?'))
    if bare:
        targets = [row for row in pending(state) if row['quantity'] is None]
        if clean not in index.products:
            return apply_quantity(state, targets, Operation('set', clean, language.amount(bare[1]))), {}
    learned_operation = getattr(index, 'operation', None)
    operation = learned_operation(clean) if learned_operation else None
    if operation:
        targets = selected(rows, '')
        response = apply_quantity(state, targets, operation)
        return response, {'learned_applied': response == 'Brouillon mis à jour.'}
    lines = structured(index, source) if structured else None
    if lines is not None:
        suggest_missing_products(index, lines)
        add_intentions(state, lines)
        event = {'route':'structured'}
        if len(lines) == 1 and lines[0].get('visual'):
            row = pending(state)[-1]
            event.update(visual_intention=row['id'], candidate_set=row['candidate_set'])
        if len(lines)==1 and lines[0].get('brand_suggestion') and not lines[0]['items']:
            return brand_question(lines[0]), event
        return f'{len(lines)} demande(s) à vérifier dans le brouillon.', event
    lines = index.interpret(clean)
    if structured:
        for line in lines:
            identify(index, line)
    elif len(lines) == 1:
        add_visual_candidates(index,lines[0])
    notes = [row for row in lines if row.get('intention_kind') == 'note']
    suggest_missing_products(index, lines)
    add_intentions(state, lines)
    count = sum(row.get('intention_kind') != 'note' and row.get('pending') not in {'cancelled', 'rejected'}
                for row in lines)
    if count:
        if len(lines)==1 and lines[0].get('brand_suggestion') and not lines[0]['items']:
            return brand_question(lines[0]), {}
        current = pending(state)
        if len(lines)==1 and lines[0].get('visual'):
            row = next((item for item in reversed(current) if item['query']==lines[0]['query']
                        and item.get('candidate_set')),None)
            if row:
                return ('Choisissez la référence ou précisez son format. Vérifiez les caractéristiques visuelles.'
                        if row['skus'] else 'Précisez le produit ou son format. Aucun résultat visuel vérifié.'), {
                            'visual_intention':row['id'],'candidate_set':row['candidate_set']}
        if len(current) == 1 and current[0]['total'] != 1 and not current[0]['pending']:
            if len(normalize(current[0]['query']).split()) <= 1:
                return 'Quel produit de cette gamme souhaitez-vous ?', {}
            if current[0]['total'] == 0:
                return 'Précisez le nom du produit ou son format.', {}
            return 'Quel produit ou format souhaitez-vous ?', {}
        return f'{count} demande(s) à vérifier dans le brouillon.', {}
    skus = list(dict.fromkeys(item['sku'] for row in notes if row.get('pending') == 'information'
                             for item in row['items']))
    if skus:
        return 'Voici les références du catalogue. Prix et stocks indisponibles.', {'skus': skus[:8]}
    return 'Précisez le produit, son format ou la quantité souhaitée.', {}


def suggest_missing_products(index, lines):
    for line in lines:
        if line['total'] or line.get('pending') or line.get('visual') or line.get('brand_suggestion'):
            continue
        items = index.closest_order_products(line['query'])
        if items:
            line.update(items=items, total=len(items), status='candidate',
                        review_required=True)


def brand_question(row):
    return f"Vous vouliez dire {row['brand_suggestion']} ? Précisez le produit ou le format."


def change_draft(state, body, index):
    products = index.products
    merge_sku_intentions(index, state)
    rows = pending(state)
    action = body['action']
    if action == 'undo':
        undo = state.pop('draft_undo', None)
        if not undo:
            raise ValueError
        state.update(undo)
        return
    undo = draft_snapshot(state) if action == 'remove' else None
    state.pop('draft_undo', None)
    if action == 'clear':
        state.update(cart={}, intentions=[], bulk='', bulk_notes=[], ai_sessions=[])
        return
    if action == 'discard':
        state['intentions'] = []
        state['bulk_notes'] = []
        state['bulk'] = ''
        return
    choices = body['choices']
    if not isinstance(choices, list) or not 1 <= len(choices) <= 300:
        raise ValueError
    by_id = {row['id']: row for row in rows}
    handled = set()
    for choice in choices:
        key = choice['id']
        if key in handled:
            raise ValueError
        handled.add(key)
        row = by_id[key]
        if action in {'add', 'select'}:
            sku = choice['sku']
            candidates = {**row, 'items': [products[key] for key in row['skus'] if key in products]}
            refresh_saved_candidates(index, candidates)
            if (row['pending'] not in {None, 'invalid_quantity', 'clarification'} or
                    (not (action == 'select' and sku is None)
                     and not any(item['sku'] == sku for item in candidates['items']))):
                raise ValueError
            if action == 'select':
                row['selected_sku'] = sku
                row.pop('suggested', None)
                continue
            quantity = choice['quantity']
            if type(quantity) is not int or not 1 <= quantity <= 9999:
                raise ValueError
            replaces = row.get('replaces')
            if replaces:
                if replaces not in state['cart']:
                    raise ValueError
                del state['cart'][replaces]
            state['cart'][sku] = state['cart'].get(sku, 0) + quantity
            rows.remove(row)
        elif action == 'visual_choice':
            if (not row.get('candidate_set') or choice['candidate_set']!=row['candidate_set']
                    or row['visual_skus']!=row['skus'] or choice['sku'] not in row['skus']
                    or choice['sku'] not in products or row.get('pending') is not None):
                raise ValueError
            row['suggested'] = choice['sku']
            row.pop('selected_sku', None)
        elif action == 'quantity':
            quantity = choice['quantity']
            if type(quantity) is not int or not 1 <= quantity <= 9999:
                raise ValueError
            row['quantity'] = quantity
            if row['pending'] == 'invalid_quantity':
                row['pending'] = None
        elif action == 'remove':
            rows.remove(row)
        elif action in {'search','reidentify'}:
            if row['pending'] not in {None,'invalid_quantity','clarification'}:
                raise ValueError
            query = choice['query'] if action == 'search' else row['query']
            if not isinstance(query, str) or not 1 <= len(query.strip()) <= 240:
                raise ValueError
            result = index.find(query, limit=8)
            if action == 'reidentify':
                result.update(query=query, intention_kind='product', quantity=row['quantity'])
                identify(index, result)
            if row.get('learned_rule'):
                row['before_lookup'] = list(row['skus'])
            row.update(skus=[item['sku'] for item in result['items']], total=result['total'],
                   pending=result.get('pending') or ('invalid_quantity' if row.get('quantity_invalid') else None),
                   review_required=True, suggested=None,
                   manual_lookup=action == 'search', learned_rule=None)
            row.pop('candidate_set', None)
            row.pop('brand_suggestion', None)
            if action == 'search' or row.get('selected_sku') not in row['skus']:
                row.pop('selected_sku', None)
            if action == 'reidentify':
                for field in ('visual', 'visual_skus', 'visual_supported_skus',
                              'visual_proposed_skus','visual_unknown_skus'):
                    row.pop(field, None)
                if result.get('visual'):
                    row['visual'] = result['visual']
                    for tag, status in (('supported','match'), ('proposed','proposed'), ('unknown','unknown')):
                        row[f'visual_{tag}_skus'] = [item['sku'] for item in result['items']
                                                    if item.get('visual_compatibility') == status]
        else:
            raise ValueError
    merge_sku_intentions(index, state)
    if undo:
        state['draft_undo'] = undo
