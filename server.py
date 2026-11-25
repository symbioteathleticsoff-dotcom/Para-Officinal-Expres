import argparse
from collections import deque
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from catalogue import ROOT, Search, connect

STATIC = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript')}
EMPTY = {'cart': {}, 'favorites': [], 'lists': [], 'bulk': ''}

class Conflict(Exception):
    pass

def read_workspace(db, token):
    row = db.execute('SELECT revision,state FROM workspaces WHERE token=?', (token,)).fetchone()
    return {'revision': row['revision'], **EMPTY, **json.loads(row['state'])}

def save_workspace(db, token, revision, state):
    count = db.execute('UPDATE workspaces SET revision=revision+1,state=? WHERE token=? AND revision=?',
                       (json.dumps(state), token, revision)).rowcount
    if not count:
        raise Conflict

def validate_cart(cart, products, previous=None):
    if not isinstance(cart, dict) or len(cart) > 300:
        raise ValueError
    for sku, quantity in cart.items():
        if type(quantity) is not int or not 1 <= quantity <= 9999:
            raise ValueError
        if sku not in products and quantity > (previous or {}).get(sku, 0):
            raise ValueError
    return cart

def validate_state(body, products, previous):
    cart = validate_cart(body['cart'], products, previous['cart'])
    favorites, lists, bulk = body['favorites'], body['lists'], body['bulk']
    if not isinstance(favorites, list) or len(favorites) > 500 or any(
        not isinstance(sku, str) or (sku not in products and sku not in previous['favorites'])
        for sku in favorites
    ):
        raise ValueError
    if not isinstance(lists, list) or len(lists) > 50 or not isinstance(bulk, str) or len(bulk) > 24000:
        raise ValueError
    for index, item in enumerate(lists):
        if not isinstance(item['name'], str) or not 1 <= len(item['name']) <= 80:
            raise ValueError
        old_list = previous['lists'][index] if index < len(previous['lists']) else None
        old_cart = old_list['cart'] if old_list and old_list['name'] == item['name'] else None
        validate_cart(item['cart'], products, old_cart)
    return {'cart': cart, 'favorites': favorites, 'lists': lists, 'bulk': bulk}

class SimulatedOrders:
    @staticmethod
    def confirm(db, token, revision, products):
        existing = db.execute('SELECT id FROM simulated_orders WHERE token=? AND draft_revision=?',
                              (token, revision)).fetchone()
        if existing:
            return existing['id']
        state = read_workspace(db, token)
        if state.pop('revision') != revision:
            raise Conflict
        cart = validate_cart(state['cart'], products)
        if not cart:
            raise ValueError
        identifier = 'SIM-' + secrets.token_hex(8).upper()
        lines = [{**products[sku], 'quantity': quantity, 'confirmed': True}
                 for sku, quantity in cart.items()]
        db.execute('INSERT INTO simulated_orders(id,token,draft_revision,lines) VALUES (?,?,?,?)',
                   (identifier, token, revision, json.dumps(lines)))
        state['cart'] = {}
        save_workspace(db, token, revision, state)
        return identifier

class LocalRateLimit:
    def __init__(self):
        self.events = {'read': deque(), 'write': deque()}
        self.lock = Lock()

    def allow(self, kind):
        now = monotonic()
        limit = 360 if kind == 'read' else 240
        with self.lock:
            events = self.events[kind]
            while events and events[0] <= now - 60:
                events.popleft()
            if len(events) >= limit:
                return False
            events.append(now)
            return True

class Handler(BaseHTTPRequestHandler):
    timeout = 10
    def reply(self, status, content, mime='application/json', cookie=None):
        if mime == 'application/json':
            content = json.dumps(content, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy', 'no-referrer')
        if cookie:
            self.send_header('Set-Cookie', f'express={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000')
        self.end_headers()
        self.wfile.write(content)

    def token(self, db):
        cookies = SimpleCookie(self.headers.get('Cookie', ''))
        token = cookies['express'].value if 'express' in cookies else ''
        if re.fullmatch(r'[a-f0-9]{64}', token) and db.execute(
            'SELECT 1 FROM workspaces WHERE token=?', (token,)
        ).fetchone():
            return token
        return None

    def allowed_host(self):
        return self.headers.get('Host') in self.server.allowed_hosts

    def do_GET(self):
        if not self.allowed_host():
            return self.reply(403, {'error': 'Accès local requis.'})
        url = urlsplit(self.path)
        if url.path in STATIC:
            name, mime = STATIC[url.path]
            return self.reply(200, (ROOT / 'web' / name).read_bytes(), mime)
        if url.path == '/favicon.ico':
            return self.reply(204, b'', 'image/x-icon')
        if not self.server.rate_limit.allow('read'):
            return self.reply(429, {'error': 'Trop de demandes. Réessayez dans un instant.'})
        if url.path == '/api/search':
            params = parse_qs(url.query)
            query = params.get('q', [''])[0]
            try:
                offset = int(params.get('offset', ['0'])[0])
                if not 0 <= offset <= 20000 or len(query) > 240:
                    raise ValueError
            except ValueError:
                return self.reply(400, {'error': 'Recherche invalide.'})
            index = self.server.index
            if query.strip():
                return self.reply(200, index.find(query, offset=offset))
            return self.reply(200, {'total': len(index.products), 'status': 'browse',
                                    'items': self.server.browse[offset:offset+25]})
        if url.path == '/api/workspace':
            with closing(connect()) as db:
                token = self.token(db)
                cookie = None
                if token is None:
                    token = cookie = secrets.token_hex(32)
                    with db:
                        db.execute('INSERT INTO workspaces(token) VALUES (?)', (token,))
                rows = db.execute('SELECT id,lines,created_at FROM simulated_orders WHERE token=? '
                                  'ORDER BY rowid DESC LIMIT 100', (token,))
                orders = [{'id': row['id'], 'lines': json.loads(row['lines']), 'date': row['created_at']}
                          for row in rows]
                state = read_workspace(db, token)
                keys = set(state['cart']) | set(state['favorites'])
                for item in state['lists']:
                    keys.update(item['cart'])
                products = {sku: self.server.index.products[sku] for sku in keys
                            if sku in self.server.index.products}
                missing = keys - products.keys()
                for sku in missing:
                    row = db.execute('SELECT name FROM products WHERE sku=?', (sku,)).fetchone()
                    if row:
                        products[sku] = {'sku': sku, 'name': row['name'], 'retired': True}
                return self.reply(200, {**state, 'orders': orders, 'products': products}, cookie=cookie)
        self.reply(404, {'error': 'Page introuvable.'})

    def do_POST(self):
        if not self.allowed_host() or self.headers.get('Origin') != 'http://' + self.headers['Host']:
            return self.reply(403, {'error': 'Origine refusée.'})
        if not self.server.rate_limit.allow('write'):
            return self.reply(429, {'error': 'Trop de demandes. Réessayez dans un instant.'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 180000 or self.headers.get_content_type() != 'application/json':
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            with closing(connect()) as db, db:
                token = self.token(db)
                if not token:
                    return self.reply(403, {'error': 'Rechargez votre espace de test.'})
                path = urlsplit(self.path).path
                index = self.server.index
                if path == '/api/interpret':
                    value = body['text']
                    if not isinstance(value, str) or len(value) > 24000 or (
                        sum(bool(line.strip()) for line in value.splitlines()) > 120
                    ) or any(len(line) > 240 for line in value.splitlines()):
                        raise ValueError
                    response = {'lines': index.interpret(value)}
                elif path in {'/api/workspace', '/api/confirm'}:
                    revision = body['revision']
                    if type(revision) is not int or revision < 0:
                        raise ValueError
                    db.execute('BEGIN IMMEDIATE')
                    if path == '/api/workspace':
                        previous = read_workspace(db, token)
                        if previous['revision'] != revision:
                            raise Conflict
                        save_workspace(db, token, revision, validate_state(body, index.products, previous))
                        response = {'revision': revision + 1}
                    else:
                        if body.get('confirmed') is not True:
                            raise ValueError
                        identifier = SimulatedOrders.confirm(db, token, revision, index.products)
                        response = {'id': identifier, 'simulated': True}
                else:
                    return self.reply(404, {'error': 'Action introuvable.'})
            return self.reply(200, response)
        except Conflict:
            return self.reply(409, {'error': 'Le brouillon a changé dans un autre onglet. Rechargez-le.'})
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return self.reply(400, {'error': 'Vérifiez les références, quantités et limites de saisie.'})

    def log_message(self, *args):
        return

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    index = Search.load()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        server.rate_limit = LocalRateLimit()
        server.index = index
        server.browse = sorted(index.products.values(), key=lambda product: product['name'].casefold())
        server.allowed_hosts = {f'{host}:{args.port}' for host in ('127.0.0.1','localhost')}
        print(f'Para Officinal Express · http://127.0.0.1:{args.port}', flush=True)
        server.serve_forever()

if __name__ == '__main__':
    main()
