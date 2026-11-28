"""Bind bulk confirmation to the catalogue candidates returned for a saved list."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from collections import Counter
from hashlib import sha256
import hmac
import json

from order_language import normalize_input, redact


def source_digest(text):
    return sha256(redact(normalize_input(text)).encode()).hexdigest()


def sign(secret, value):
    data = urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).decode()
    return data + '.' + hmac.digest(secret, data.encode(), 'sha256').hex()


def unsign(secret, receipt):
    data, separator, signature = receipt.partition('.')
    if not separator or not hmac.compare_digest(signature, hmac.digest(secret, data.encode(), 'sha256').hex()):
        raise ValueError('Réidentifiez les références de la liste.')
    return json.loads(urlsafe_b64decode(data))


def reviewed_list(secret, scope, text, lines, session):
    entries = [{
        'source': line['original'],
        'edits': [edit['source'] for edit in line.get('edits', ())],
        'candidates': [item['sku'] for item in line['items']],
        'pending': line.get('pending'),
        'rule': line.get('learned_rule'),
    } for line in lines]
    return sign(secret, ['bulk', scope, source_digest(text), entries, session])


def verified_bulk(secret, scope, state, submitted, products):
    kind, owner, digest, entries, session = unsign(secret, submitted['receipt'])
    if kind != 'bulk' or owner != scope or digest != source_digest(state['bulk']):
        raise ValueError('Réidentifiez les références de la liste.')
    choices, notes = submitted['choices'], submitted['notes']
    if not isinstance(choices, list) or not choices or not isinstance(notes, list):
        raise ValueError
    selected = set()
    additions = Counter()
    saved_notes = list(state.get('bulk_notes', ()))
    paused = set()
    for position, entry in enumerate(entries):
        for i, note in enumerate(saved_notes):
            if note['source'] == redact(normalize_input(entry['source'])):
                if note['paused']:
                    paused.add(position)
                saved_notes.pop(i)
                break
    for choice in choices:
        position, sku, quantity = choice['line'], choice['sku'], choice['quantity']
        if (type(position) is not int or not 0 <= position < len(entries) or position in selected
                or sku not in products or type(quantity) is not int or not 1 <= quantity <= 9999):
            raise ValueError
        entry = entries[position]
        if entry['pending'] or position in paused:
            raise ValueError
        if sku not in entry['candidates']:
            if unsign(secret, choice.get('manual_proof', '')) != ['manual', scope, sku]:
                raise ValueError
        selected.add(position)
        additions[sku] += quantity
    remaining = [entry for position, entry in enumerate(entries) if position not in selected]
    if [note['source'] for note in notes] != [entry['source'] for entry in remaining]:
        raise ValueError
    bulk = '\n'.join(fragment for entry in remaining for fragment in [entry['source'], *entry['edits']])
    checked_choices = [
        {'source':entries[choice['line']]['source'], 'sku':choice['sku'], 'quantity':choice['quantity'],
         'manual':choice['sku'] not in entries[choice['line']]['candidates'],
         'rule':entries[choice['line']]['rule']}
        for choice in choices
        if entries[choice['line']]['rule'] or choice['sku'] not in entries[choice['line']]['candidates']
    ]
    return additions, bulk, notes, checked_choices, session
