"""Loopback-only access to the synthetic fixture review queue."""
from contextlib import closing
import json
import sqlite3

from catalogue import ROOT

QUEUE = ROOT/'output/phase3/review-queue.jsonl'
STORE = ROOT/'data/fixture-review.sqlite3'
MEASURED = ROOT/'output'/'phase7'/'after.jsonl'
DECISIONS = ('approve','revise','ambiguous','clarify','quantity_unclear','catalogue_missing')

def connect_review():
    db = sqlite3.connect(STORE)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, reviewer TEXT NOT NULL, decision TEXT NOT NULL,
        assessment TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    return db

def open_queue():
    if not QUEUE.is_file():
        return {}
    return {row['id']:row for row in map(json.loads,QUEUE.read_text().splitlines())}

def load_review(case_id):
    queue = open_queue()
    with closing(connect_review()) as db:
        if case_id is None:
            reviewed = {row[0] for row in db.execute('SELECT DISTINCT case_id FROM decisions')}
            return {'cases':[{'id':key,'reviewed':key in reviewed} for key in queue]}
        case = queue[case_id]
        events = [dict(row) for row in db.execute('SELECT * FROM decisions WHERE case_id=? ORDER BY id',(case_id,))]
    for event in events:
        event['assessment'] = json.loads(event['assessment'])
    observation = None
    if MEASURED.is_file():
        for raw in MEASURED.read_text().splitlines():
            row = json.loads(raw)
            if row['id'] == case_id:
                observation = row['observation']['payload']['lines']
                break
    return {'case':case,'events':events,'observed_lines':observation}

def record_review(body, products):
    case_id, decision = body['case'], body['decision']
    if case_id not in open_queue() or decision not in DECISIONS:
        raise ValueError
    fields = {}
    for name, maximum in [('reviewer',80),('meaning',1000),('notes',1000)]:
        value = body[name].strip()
        if not value or len(value)>maximum:
            raise ValueError
        fields[name] = value
    candidates, quantity = body['candidates'], body['quantity']
    if (not isinstance(candidates,list) or len(candidates)>15 or any(
        not isinstance(sku,str) or sku not in products for sku in candidates
    ) or quantity is not None and (type(quantity) is not int or not 1<=quantity<=9999)):
        raise ValueError
    aliases = body.get('aliases', [])
    attributes = body.get('identifying_attributes', '')
    clarified = body.get('clarification_required')
    if (not isinstance(aliases, list) or len(aliases) > 10 or any(
        not isinstance(alias, str) or not 3 <= len(alias.strip()) <= 100 for alias in aliases
    ) or not isinstance(attributes, str) or len(attributes) > 500
        or clarified is not None and type(clarified) is not bool):
        raise ValueError
    if aliases and (decision not in {'approve', 'revise'} or len(set(candidates)) != 1
                    or clarified is not False or not attributes.strip()):
        raise ValueError
    with closing(connect_review()) as db, db:
        reviewer = fields.pop('reviewer')
        fields.update(schema_version=2,quantity=quantity,quantity_unknown=quantity is None,
                      aliases=list(dict.fromkeys(alias.strip() for alias in aliases)),
                      identifying_attributes=attributes.strip(),
                      clarification_required=clarified,
                      candidates=[products[sku] for sku in dict.fromkeys(candidates)])
        db.execute('INSERT INTO decisions(case_id,reviewer,decision,assessment) VALUES (?,?,?,?)',
                   (case_id,reviewer,decision,json.dumps(fields,ensure_ascii=False)))
    return load_review(case_id)
