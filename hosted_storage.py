"""SQLite-style access to the hosted simulator's Turso database."""
from itertools import islice
import json
import os
import sqlite3
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class Result:
    def __init__(self, result):
        columns = [column['name'] for column in result['cols']]
        types = {'integer': int, 'float': float, 'text': str, 'null': lambda _: None}
        self.rows = iter(Row(zip(columns, (types[value['type']](value.get('value'))
                                           for value in row))) for row in result['rows'])
        self.rowcount = result['affected_row_count']

    def __iter__(self):
        return self.rows

    def fetchone(self):
        return next(self.rows, None)

    def fetchall(self):
        return list(self.rows)


def statement(sql, parameters=()):
    args = []
    for value in parameters:
        if value is None:
            args.append({'type': 'null'})
        elif isinstance(value, int):
            args.append({'type': 'integer', 'value': str(int(value))})
        elif isinstance(value, float):
            args.append({'type': 'float', 'value': value})
        elif isinstance(value, str):
            args.append({'type': 'text', 'value': value})
        else:
            raise TypeError('Unsupported SQL argument type')
    return {'type': 'execute', 'stmt': {'sql': sql, 'args': args}}


class Connection:
    def __init__(self):
        origin = urlsplit(os.environ['TURSO_DATABASE_URL'])
        if (origin.scheme not in ('https', 'libsql') or not origin.hostname
                or not origin.hostname.endswith('.turso.io') or origin.username
                or origin.password or origin.port or origin.path not in ('', '/')
                or origin.query or origin.fragment):
            raise ValueError('Expected a Turso Cloud database origin')
        self.url = 'https://' + origin.hostname + '/v2/pipeline'
        self.headers = {'Authorization': 'Bearer ' + os.environ['TURSO_AUTH_TOKEN'],
                        'Content-Type': 'application/json'}
        self.baton = None

    def pipeline(self, requests):
        payload = json.dumps({'baton': self.baton, 'requests': requests}).encode()
        with urlopen(Request(self.url, payload, self.headers), timeout=15) as response:
            reply = json.load(response)
        self.baton = reply.get('baton')
        if reply.get('base_url'):
            host = urlsplit(reply['base_url'])
            if (host.scheme != 'https' or not host.hostname
                    or not host.hostname.endswith('.turso.io') or host.username
                    or host.password or host.port):
                raise sqlite3.OperationalError('Unexpected Turso stream host')
            self.url = 'https://' + host.hostname + '/v2/pipeline'
        for result in reply['results']:
            if result['type'] == 'error':
                error = result['error']
                if error.get('code', '').startswith('SQLITE_CONSTRAINT'):
                    raise sqlite3.IntegrityError(error['message'])
                raise sqlite3.OperationalError(error['message'])
        return reply['results']

    def execute(self, sql, parameters=()):
        answer = self.pipeline([statement(sql, parameters)])[0]
        command = sql.split(maxsplit=1)[0].upper()
        if command in {'BEGIN', 'COMMIT', 'ROLLBACK'}:
            self.transaction = command == 'BEGIN'
        return Result(answer['response']['result'])

    def executemany(self, sql, parameters):
        rows = iter(parameters)
        while batch := list(islice(rows, 80)):
            self.pipeline([statement(sql, row) for row in batch])

    def commit(self):
        if self.in_transaction:
            self.execute('COMMIT')

    def rollback(self):
        if self.in_transaction:
            self.execute('ROLLBACK')

    @property
    def in_transaction(self):
        return self.transaction

    transaction = False

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if kind is None:
            self.commit()
        else:
            self.rollback()

    def close(self):
        if self.baton is not None:
            self.pipeline([{'type': 'close'}])
