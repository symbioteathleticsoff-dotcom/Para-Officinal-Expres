"""Convert a verified controlled AI result into pending local knowledge."""
from hashlib import sha256
import json
import re

import learning
import order_language as language
from interpretation_provider import (ProviderConfig, project_operations,
                                     proposal_request_body, validate_proposals)

CONFIG = ProviderConfig('ai', model='gpt-6.1-terra',effort='low',revised_prompt=True,schema_version=2)
MAX_OUTPUT = 350


def import_verified(db,index,body,reviewer):
    identifier = body['session']
    case_id = body['case']
    text = body['input'].strip()
    sku = body['sku']
    quantity = body['quantity']
    reason = body['reason'].strip()
    if (not re.fullmatch(r'[a-f0-9]{32}',identifier)
            or not re.fullmatch(r'TEACH-[0-9]{2}',case_id) or len(text)>240 or language.redact(text)!=text
            or re.search(r'\b\S+@\S+\.',text) or not 8<=len(reason)<=250
            or type(quantity) is not int or not 1<=quantity<=9999 or sku not in index.products):
        raise ValueError('Contrôlez le dossier anonyme, le SKU et la quantité.')
    sources = [original for original,_ in language.fragments(text)]
    if len(sources)!=1:
        raise ValueError('Cette expérience exige une seule demande.')
    summary = db.execute("""SELECT proposal,request_hash FROM ai_sessions
        WHERE id=? AND scope=? AND model=? AND effort=? AND status='accepted'
        AND EXISTS(SELECT 1 FROM ai_attempts WHERE session_id=ai_sessions.id
                   AND status='completed' AND provider_request_id IS NOT NULL)""",
                         (identifier,'phase12-teaching:'+case_id,CONFIG.model,CONFIG.effort)).fetchone()
    digest = sha256(proposal_request_body(CONFIG,sources,MAX_OUTPUT)).hexdigest()
    if not summary or summary['request_hash']!=digest:
        raise ValueError('Aucun résultat externe enregistré pour cette demande et ce protocole.')
    local = index.interpret(text)
    if len(local)!=1 or local[0]['pending'] or local[0]['items'] or local[0]['quantity']!=quantity:
        raise ValueError('Le dossier doit montrer un seul produit introuvable et une quantité localement comprise.')
    operations = validate_proposals({'operations':json.loads(summary['proposal'])['operations']},1,CONFIG.schema_version)
    projection = project_operations(index,sources,operations)
    if (len(projection)!=1 or projection[0]['pending'] or projection[0]['quantity']!=quantity
            or projection[0]['total']!=1 or [item['sku'] for item in projection[0]['items']]!=[sku]):
        raise ValueError('La proposition ne reproduit pas la référence et la quantité vérifiées.')
    revision = learning.catalogue_version(index)
    rule = learning.propose(db,index,revision,'alias',local[0]['query'],sku,'ai_verified',case_id+'/'+identifier)
    # The employee attestation is evidence only. Activation still requires a separate review.
    learning.propose(db,index,revision,'alias',local[0]['query'],sku,'employee',reviewer+'/'+case_id+' '+reason)
    return rule
