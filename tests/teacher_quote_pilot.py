"""Execute only the separately authorized five-case quote-first experiment."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
import fcntl
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import sqlite3

from teacher_redesign import PILOT, diagnose, local_targets, pilot_cases, pilot_payload
from teacher_run import MODEL
from teacher_token_counts import ENDPOINT, INPUT_FIELDS, provider_count, save

PREVIEW = Path('output/engine-v26/quote-pilot-preview.json')
PREVIEW_HASH = '5075d9860060aaf70023f6c6d4b10841d3de74c1ae15119ffd2d0fc49a09fbd5'
LEDGER = Path('data/v26-quote-pilot.sqlite3')
ORIGINAL = Path('data/v26-teacher.sqlite3')
ORIGINAL_HASH = '7df6f794ed63454294a100ee9d7ebd3add2e3e13d993674c7ed3005311aa51df'
OUTPUT = 700
INPUT = 2000
LIMIT = 5
CAP = 30000  # micro-USD
RESERVE = 5115


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()


def frozen():
    raw = PREVIEW.read_bytes()
    if sha256(raw).hexdigest() != PREVIEW_HASH:
        raise ValueError('Frozen pilot preview digest mismatch')
    preview = json.loads(raw)
    cases = pilot_cases()
    if len(cases) != LIMIT or [r['id'] for r in preview] != [c['id'] for c in cases]:
        raise ValueError('Unexpected pilot case set')
    batch = []
    for case, entry in zip(cases, preview):
        payload = entry['payload']
        if payload != pilot_payload(case) or payload.keys() != INPUT_FIELDS | {
                'max_output_tokens', 'store', 'service_tier'}:
            raise ValueError('Frozen pilot configuration mismatch')
        if (payload['model'], payload['reasoning'], payload['max_output_tokens'],
                payload['store'], payload['tools'], payload['service_tier'],
                payload['truncation']) != (MODEL, {'effort':'none'}, OUTPUT, False, [], 'default', 'disabled'):
            raise ValueError('Unauthorized inference configuration')
        count_payload = {k: v for k, v in payload.items() if k in INPUT_FIELDS}
        batch.append((case, encoded(payload), encoded(count_payload)))
    return batch


def verify(batch, evidence):
    counts = evidence.get('cases', {})
    if (evidence.get('model') != MODEL or evidence.get('endpoint') != ENDPOINT
            or evidence.get('source') != 'provider_verified_exact'
            or evidence.get('preview_sha256') != PREVIEW_HASH
            or set(counts) != {case['id'] for case, _, _ in batch}):
        raise ValueError('Missing provider evidence for the exact frozen pilot')
    for case, payload, count_payload in batch:
        record = counts[case['id']]
        count = record.get('input_tokens')
        if (record.get('body_sha256') != sha256(payload).hexdigest()
                or record.get('count_body_sha256') != sha256(count_payload).hexdigest()
                or record.get('model') != MODEL or not record.get('counted_at')
                or type(count) is not int or not 0 < count <= INPUT):
            raise ValueError(f"{case['id']}: invalid provider token evidence")
    total = sum(record['input_tokens'] for record in counts.values())
    standard = Decimal(75*total + 450*OUTPUT*LIMIT) / 100_000_000
    bounded = standard * Decimal('1.10')
    if LIMIT * RESERVE > CAP or bounded > Decimal(LIMIT*RESERVE)/1_000_000:
        raise ValueError('Pilot reservation exceeds authorized cap')
    return counts, standard, bounded


def count_batch(batch, count):
    evidence = {'model': MODEL, 'endpoint': ENDPOINT, 'source': 'provider_verified_exact',
                'preview_sha256': PREVIEW_HASH, 'cases': {}}
    for case, payload, query in batch:
        reply, request_id = count(query)
        tokens = reply.get('input_tokens') if isinstance(reply, dict) else None
        if (type(tokens) is not int or not 0 < tokens <= INPUT
                or reply.get('object') != 'response.input_tokens' or reply.get('model', MODEL) != MODEL):
            raise ValueError(f"{case['id']}: invalid provider token count")
        evidence['cases'][case['id']] = {
            'input_tokens': tokens, 'model': MODEL, 'counted_at': datetime.now(timezone.utc).isoformat(),
            'body_sha256': sha256(payload).hexdigest(), 'count_body_sha256': sha256(query).hexdigest(),
            'provider_request_id': request_id}
    verify(batch, evidence)
    return evidence


def init(db):
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS attempts '
               '(id TEXT PRIMARY KEY, state TEXT NOT NULL, reserved INTEGER NOT NULL, event TEXT)')


def run(db, batch, counts, targets, send, emit=print):
    init(db)
    for case, payload, _ in batch:
        identifier = case['id']
        with db:
            db.execute('BEGIN IMMEDIATE')
            attempts, reserved, blocked = db.execute(
                "SELECT count(*),coalesce(sum(reserved),0),"
                "coalesce(sum(state!='settled'),0) FROM attempts").fetchone()
            if blocked:
                raise ValueError('Unreconciled attempt. Pilot stopped without retry.')
            if db.execute('SELECT 1 FROM attempts WHERE id=?', (identifier,)).fetchone():
                continue
            if attempts >= LIMIT or reserved + RESERVE > CAP:
                raise ValueError('Pilot attempt or spending cap')
            db.execute('INSERT INTO attempts VALUES (?,?,?,NULL)', (identifier, 'in_flight', RESERVE))
        try:
            emit(f'{identifier} reserved; dispatching')
            reply, request_id = send(payload)
            event = diagnose(case, reply, PILOT[identifier], targets[identifier], request_id)
            event['focus_expression'] = case['focus_expression']
            event['original_outcome'] = 'invalid'
            event['recorded_at'] = datetime.now(timezone.utc).isoformat()
            i, o, r = (event['usage'][k] for k in ('input', 'output', 'reasoning'))
            valid = (isinstance(reply, dict) and reply.get('model') == MODEL
                     and reply.get('service_tier') == 'default'
                     and type(i) is int and 0 <= i <= counts[identifier]['input_tokens']
                     and type(o) is int and 0 <= o <= OUTPUT
                     and (r is None or type(r) is int and r == 0))
            if not valid:
                event.update(outcome='rejected', rejection_reason='unexpected_provider_usage', proposal=None)
            with db:
                db.execute('UPDATE attempts SET state=?,event=? WHERE id=?',
                           ('settled' if valid else 'unexpected_usage',
                            json.dumps(event, ensure_ascii=False), identifier))
        except BaseException:
            with db:
                db.execute("UPDATE attempts SET state='uncertain' WHERE id=? AND state='in_flight'",
                           (identifier,))
            raise
        emit(f"{identifier} {event['outcome']} {event.get('rejection_reason', '')}".rstrip())
        if not valid:
            raise ValueError('Unexpected provider model, tier or usage. Reconciliation required.')
    emit(json.dumps({key: value for key, value in summary(db).items() if key != 'cases'},
                    ensure_ascii=False))


def summary(db):
    records = db.execute('SELECT id,state,reserved,event FROM attempts ORDER BY rowid').fetchall()
    events = [json.loads(event) for _,_,_,event in records if event]
    return {'attempts': len(records), 'reserved_microusd': sum(r[2] for r in records),
            'complete': sum(e['status'] == 'completed' for e in events),
            'parsed': sum(e['parse_result'] == 'parsed' for e in events),
            'structurally_valid': sum(e['schema_valid'] for e in events),
            'source_aligned': sum(e['source_aligned'] for e in events),
            'semantically_verified': None, 'correct_abstentions_verified': None,
            'pending_review': sum(e['outcome'] == 'pending_review' for e in events),
            'abstained': sum(e['outcome'] == 'abstained' for e in events),
            'unreconciled': sum(r[1] != 'settled' for r in records),
            'standard_usage_microusd': sum(e['calculated_standard_microusd'] or 0 for e in events),
            'independently_verified': 0, 'activated': 0, 'cases': events}


def infer(key, data):
    connection = http.client.HTTPSConnection('api.openai.com', timeout=30)
    try:
        try:
            connection.request('POST', '/v1/responses', body=data, headers={
                'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
        except ValueError:
            raise ValueError('Invalid transport configuration') from None
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f'Inference HTTP {response.status}. No retry.')
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError('Unexpected response length')
        return json.loads(raw), response.getheader('x-request-id')
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('count','preflight','execute','report'))
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    batch = frozen()
    if args.mode == 'report':
        if not LEDGER.exists():
            print('No quote-first pilot attempts recorded.')
            return
        with closing(sqlite3.connect(LEDGER.resolve().as_uri()+'?mode=ro', uri=True)) as db:
            print(json.dumps(summary(db), indent=2, ensure_ascii=False))
        return
    if args.evidence is None:
        parser.error('--evidence is required')
    key = os.getenv('OPENAI_API_KEY', '').strip()
    if args.mode in ('count','execute') and not key:
        parser.error('OPENAI_API_KEY is required')
    if args.mode == 'count':
        evidence = count_batch(batch, lambda payload: provider_count(key, payload))
        save(args.evidence, evidence)
    else:
        evidence = json.loads(args.evidence.read_text())
    counts, standard, bounded = verify(batch, evidence)
    print(f'Five exact payloads verified. Standard maximum ${standard:.8f}; '
          f'with margin ${bounded:.8f}; reserved maximum $0.025575.')
    if args.mode != 'execute':
        return
    from catalogue import Search
    from coverage_language import CoverageInterpreter
    if sha256(ORIGINAL.read_bytes()).hexdigest() != ORIGINAL_HASH:
        raise ValueError('Original ledger digest mismatch')
    with closing(sqlite3.connect(ORIGINAL.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        states = dict(db.execute('SELECT id,state FROM attempts'))
    if any(states.get(identifier) != 'invalid' for identifier in PILOT):
        raise ValueError('Original ledger does not show five rejected prior attempts')
    engine = CoverageInterpreter(Search.load())
    targets = {case['id']: local_targets(case, engine) for case, _, _ in batch}
    os.umask(0o077)
    with LEDGER.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(sqlite3.connect(LEDGER)) as db:
            run(db, batch, counts, targets, lambda payload: infer(key, payload),
                lambda line: print(line, flush=True))


if __name__ == '__main__':
    main()
