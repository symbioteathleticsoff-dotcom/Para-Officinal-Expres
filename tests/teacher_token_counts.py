"""Count the frozen V2.6 inputs using the free Responses count endpoint."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import ssl
from tempfile import NamedTemporaryFile

from teacher_run import CAP, INPUT, MODEL, OUTPUT, RESERVE, body, packet, verify_counts

ENDPOINT = '/v1/responses/input_tokens'
INPUT_FIELDS = {'model', 'input', 'instructions', 'reasoning', 'text', 'tools', 'truncation'}
GENERATION_ONLY = {'max_output_tokens': OUTPUT, 'store': False, 'service_tier': 'default'}


def count_body(frozen_body):
    request = json.loads(frozen_body)
    if (request.keys() != INPUT_FIELDS | GENERATION_ONLY.keys()
            or request['model'] != MODEL or request['truncation'] != 'disabled'
            or any(request[k] != v for k, v in GENERATION_ONLY.items())):
        raise ValueError('Frozen inference parameters cannot be mapped to exact count inputs')
    return json.dumps({key: value for key, value in request.items() if key in INPUT_FIELDS},
                      ensure_ascii=False, sort_keys=True).encode()


def provider_count(key, data):
    connection = http.client.HTTPSConnection('api.openai.com', timeout=30,
                                             context=ssl.create_default_context())
    try:
        try:
            connection.request('POST', ENDPOINT, body=data,
                               headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
        except ValueError:
            raise ValueError('Invalid provider request configuration') from None
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f'Provider counting endpoint returned HTTP {response.status}')
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError('Unexpectedly large token-count response')
        return json.loads(raw), response.getheader('x-request-id')
    finally:
        connection.close()


def collect(rows, count):
    prepared = [(row['id'], body(row)) for row in rows]
    queries = [(identifier, frozen, count_body(frozen)) for identifier, frozen in prepared]
    evidence = {'model': MODEL, 'source': 'provider_verified_exact', 'endpoint': ENDPOINT, 'cases': {}}
    for identifier, frozen, query in queries:
        try:
            reply, request_id = count(query)
        except ValueError as error:
            raise ValueError(f'{identifier}: {error}') from None
        if not isinstance(reply, dict):
            raise ValueError(f'{identifier}: invalid provider count response')
        tokens = reply.get('input_tokens')
        if (reply.get('object') != 'response.input_tokens' or reply.get('model', MODEL) != MODEL
                or type(tokens) is not int or not 0 < tokens <= INPUT):
            raise ValueError(f'{identifier}: invalid provider count, model or token bound')
        evidence['cases'][identifier] = {
            'input_tokens': tokens, 'body_sha256': sha256(frozen).hexdigest(),
            'count_body_sha256': sha256(query).hexdigest(), 'model': MODEL,
            'counted_at': datetime.now(timezone.utc).isoformat(), 'provider_request_id': request_id,
        }
    verify_counts(rows, evidence)
    return evidence


def expenditure(evidence):
    counted = sum(item['input_tokens'] for item in evidence['cases'].values())
    output = len(evidence['cases']) * OUTPUT
    standard = (Decimal('0.75') * counted + Decimal('4.50') * output) / 1_000_000
    reserved = len(evidence['cases']) * RESERVE
    if reserved > CAP:
        raise ValueError('Experiment reservation exceeds hard cap')
    return standard, standard * Decimal('1.10'), Decimal(reserved) / 1_000_000


def save(path, evidence):
    with NamedTemporaryFile(mode='w', dir=path.parent, prefix='.v26-counts-', delete=False) as f:
        temporary = Path(f.name)
        try:
            json.dump(evidence, f, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    key = os.getenv('OPENAI_API_KEY', '').strip()
    if not key:
        parser.error('OPENAI_API_KEY is required for provider counting')
    if not args.output.parent.is_dir():
        parser.error('Output parent directory must exist')
    try:
        evidence = collect(packet(), lambda data: provider_count(key, data))
        standard, conservative, reservation = expenditure(evidence)
        save(args.output, evidence)
    except (ValueError, OSError, http.client.HTTPException) as error:
        # Avoid surfacing transport diagnostics that might contain sensitive values.
        parser.exit(1, f'Count stopped ({type(error).__name__}). '
                    + (str(error) if type(error) is ValueError else 'No complete evidence written.')+'\n')
    print(f'20 provider counts validated. Maximum inferred charge '
          f'${standard:.8f} standard, ${conservative:.8f} with margin. '
          f'Ledger reserve ${reservation:.4f}.')


if __name__ == '__main__':
    main()
