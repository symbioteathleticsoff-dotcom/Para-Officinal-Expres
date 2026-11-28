"""Offline contract for a narrow, advisory interpretation experiment."""
from order_language import redact

def candidate_packet(lines, target_index):
    if not 0 <= target_index < len(lines):
        raise ValueError('Unknown mention')
    target = lines[target_index]
    if target.get('confirmed') or target.get('pending') in {'cancelled','exclusion','information','condition'}:
        raise ValueError('Target is outside assisted resolution scope')
    if target['total'] == 1 and target['quantity'] and not target.get('pending') and not target.get('review_required'):
        raise ValueError('Already resolved locally')
    return {
        'target_id':target.get('mention_id',target_index+1),
        'quantity':target['quantity'],
        'context':[{'id':line.get('mention_id',index+1),'source':redact(line['original'])}
                   for index,line in enumerate(lines) if abs(index-target_index)<=2],
        'candidates':[{key:item[key] for key in ('sku','name')} for item in target['items'][:8]],
    }

def verify_archived_hint(packet, candidate_sku, requested_quantity):
    """Require a visible candidate already retrieved from the source intention."""
    permitted = {item['sku'] for item in packet['candidates']}
    if candidate_sku not in permitted or packet['quantity'] is None or requested_quantity != packet['quantity']:
        return None
    return {'target_id':packet['target_id'],'sku':candidate_sku,'quantity':requested_quantity,
            'review_required':True}
