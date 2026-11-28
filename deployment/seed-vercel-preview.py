"""Seed the dedicated preview database from a freshly imported SQLite catalogue."""
from contextlib import closing
from itertools import islice
from pathlib import Path
import sqlite3
import sys

from hosted_storage import Connection


def migration_statements(path):
    sql = ''
    for line in path.read_text().splitlines(keepends=True):
        sql += line
        if sqlite3.complete_statement(sql):
            yield sql
            sql = ''
    if sql.strip():
        raise ValueError(f'Incomplete SQL in {path.name}')


def main(local_catalogue):
    with closing(sqlite3.connect(local_catalogue.as_uri() + '?mode=ro', uri=True)) as source:
        digest = source.execute('SELECT digest FROM imports').fetchall()
        if len(digest) != 1:
            raise ValueError('Expected a fresh catalogue import')
        with closing(Connection()) as target:
            target.execute('CREATE TABLE IF NOT EXISTS preview_migrations (version INTEGER PRIMARY KEY)')
            for migration in sorted(Path('migrations').glob('*.sql')):
                number = int(migration.stem)
                with target:
                    target.execute('BEGIN IMMEDIATE')
                    if target.execute('SELECT 1 FROM preview_migrations WHERE version=?',
                                      (number,)).fetchone():
                        continue
                    for sql in migration_statements(migration):
                        target.execute(sql)
                    target.execute('INSERT INTO preview_migrations VALUES (?)', (number,))
            previous = target.execute('SELECT digest FROM imports').fetchall()
            if previous and [row[0] for row in previous] != [digest[0][0]]:
                raise ValueError('Preview database already contains a different catalogue')
            for table, columns in (
                    ('imports', 'digest,filename,imported_at'),
                    ('source_rows', 'digest,line,sku,name'),
                    ('products', 'sku,name,visible'),
                    ('search_names', 'sku,normalized')):
                placeholders = '(' + ','.join('?' for _ in columns.split(',')) + ')'
                rows = iter(source.execute(f'SELECT {columns} FROM {table}'))
                while batch := list(islice(rows, 200)):
                    values = ','.join([placeholders] * len(batch))
                    target.execute(f'INSERT INTO {table} ({columns}) VALUES {values} '
                                   'ON CONFLICT DO NOTHING',
                                   tuple(value for row in batch for value in row))
                remote_count = target.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                local_count = source.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                if remote_count != local_count:
                    raise RuntimeError(f'Preview catalogue count differs for {table}')
            print('Hosted catalogue rows:', target.execute('SELECT count(*) FROM products').fetchone()[0])


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(strict=True))
