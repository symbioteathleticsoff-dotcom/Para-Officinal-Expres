import argparse
from collections import Counter, deque
from contextlib import closing
from hashlib import sha256
from http.cookies import SimpleCookie
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import secrets
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from catalogue import ROOT, Search, connect, migrate, refresh_search_names
from order_language import normalize_input, redact
from interpretation_provider import OpenAIInterpreter, ProviderConfig, route_interpretation
from ai_usage import Ledger, dashboard
import conversation
import learning
import visual_catalogue
from visual_proposals import read_proposals
import photo_review
import learning_evidence_import
from transcription import LocalTranscriber, normalize_voice_transcript
from structured_order import StructuredOrders, structured_input
from product_identification import identify, refresh_saved_candidates
from resolution_review import load_review, record_review
from bulk_confirmation import reviewed_list, sign, verified_bulk

STATIC = {'/para-officinal-logo.png': ('para-officinal-logo.png', 'image/png'),
          '/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript'),
          '/conversation.js': ('conversation.js', 'text/javascript'),
          '/learning.js': ('learning.js', 'text/javascript'),
          '/internal/learning': ('learning.html', 'text/html')}
EMPTY = {'cart': {}, 'favorites': [], 'lists': [], 'bulk': '', 'ai_sessions': [], 'bulk_notes': []}

class Conflict(Exception):
    pass

class StockUnavailable(ValueError):
    pass


def validate_stock(cart, products, inventory, previous=None):
    if inventory is None:
        return
    messages = []
    for sku, quantity in cart.items():
        if previous is not None and quantity <= previous.get(sku, 0):
            continue
        name = products[sku]['name']
        stock = inventory.get(sku, {}).get('stock')
        if stock is None:
            messages.append(f'Stock non renseigné pour « {name} ».')
        elif stock == 0:
            messages.append(f'Stock indisponible pour « {name} ».')
        elif quantity > stock:
            messages.append(f'Le stock disponible pour « {name} » est de {stock}.')
    if messages:
        raise StockUnavailable(' '.join(messages))


class ServiceUnavailable(Exception):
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

def validate_state(body, products, previous, db=None, token=None):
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
    bulk_notes = body.get('bulk_notes', [])
    if not isinstance(bulk_notes,list) or len(bulk_notes)>120 or any(
        not isinstance(note,dict) or not isinstance(note.get('source'),str) or len(note['source'])>240
        or type(note.get('paused')) is not bool
        or (note.get('quantity') is not None and (
            type(note['quantity']) is not int or not 1<=note['quantity']<=9999))
        for note in bulk_notes
    ):
        raise ValueError
    bulk_notes = [{'source':redact(normalize_input(note['source'])),
                   'quantity':note.get('quantity'),'paused':note['paused']} for note in bulk_notes]
    sessions = body.get('ai_sessions',previous.get('ai_sessions',[]))
    if not isinstance(sessions,list) or len(sessions) > 300 or any(
        not isinstance(session,str) or not re.fullmatch(r'[0-9a-f]{32}',session) for session in sessions
    ):
        raise ValueError
    if sessions and (db is None or any(not db.execute(
        "SELECT 1 FROM ai_sessions WHERE id=? AND scope=? AND status='accepted'",(session,token)
    ).fetchone() for session in sessions)):
        raise ValueError
    undo = {'draft_undo':previous['draft_undo']} if previous.get('draft_undo') and cart == previous['cart'] else {}
    return {**undo, 'intentions': previous.get('intentions', []), 'cart': cart, 'favorites': favorites, 'lists': lists, 'bulk': redact(normalize_input(bulk)),
            'ai_sessions':list(dict.fromkeys(sessions)) if cart else [], 'bulk_notes':bulk_notes}

class SimulatedOrders:
    @staticmethod
    def confirm(db, token, revision, products, pending_choice=None, conversational=False,
                choices=None, index=None, prepare_bulk=None, inventory=None):
        existing = db.execute('SELECT id FROM simulated_orders WHERE token=? AND draft_revision=?',
                              (token, revision)).fetchone()
        if existing:
            return existing['id']
        state = read_workspace(db, token)
        if state.pop('revision') != revision:
            raise Conflict
        if prepare_bulk:
            state = prepare_bulk(state)
        if choices:
            if not conversational or index is None:
                raise ValueError
            conversation.change_draft(state, {'action':'add', 'choices':choices}, index)
        if conversational and any(row.get('replaces') for row in state.get('intentions', [])):
            raise ValueError('Résolvez ou retirez les remplacements en attente avant de confirmer.')
        if conversational and (state.get('intentions') or state.get('bulk_notes') or state.get('bulk')):
            if pending_choice != 'keep':
                raise ValueError
        cart = validate_cart(state['cart'], products)
        validate_stock(cart, products, inventory)
        if not cart:
            raise ValueError
        identifier = 'SIM-' + secrets.token_hex(8).upper()
        lines = [{**products[sku], 'quantity': quantity, 'confirmed': True}
                 for sku, quantity in cart.items()]
        db.execute('INSERT INTO simulated_orders(id,token,draft_revision,lines) VALUES (?,?,?,?)',
                   (identifier, token, revision, json.dumps(lines)))
        db.executemany('INSERT OR IGNORE INTO ai_confirmations(order_id,session_id) VALUES (?,?)',
                       ((identifier,session) for session in state.get('ai_sessions',[])))
        state['cart'] = {}
        state['ai_sessions'] = []
        state.pop('draft_undo', None)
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

def refresh_photo_snapshot(server, force=False):
    now = monotonic()
    if not force and now < server.photo_next_check:
        return
    with server.photo_lock:
        if not force and now < server.photo_next_check:
            return
        server.photo_next_check = now + 5
        path = visual_catalogue.STORE
        def stamp_for(file):
            try:
                return file.stat().st_mtime_ns
            except FileNotFoundError:
                return None
        stamp = (stamp_for(path),stamp_for(path.with_name(path.name+'-wal')))
        if not force and stamp == server.photo_stamp:
            return
        photos = visual_catalogue.photo_index(server.index)
        observations = visual_catalogue.indexed_colors(photos)
        server.index.visual_photos = photos
        server.index.visual_colors = observations
        if getattr(server,'structured_orders',False):
            proposals = read_proposals(photos,path)
            server.index.visual_snapshot = (photos,observations,proposals)
        server.photo_by_sku = photos
        server.photo_digests = set(photos.values())
        server.photo_stamp = stamp


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    request_scheme = 'http'
    connect_database = staticmethod(connect)
    def reply(self, status, content, mime='application/json', cookie=None):
        if mime == 'application/json':
            content = json.dumps(content, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; media-src 'self' blob:")
        self.send_header('Referrer-Policy', 'no-referrer')
        if cookie:
            self.send_header('Set-Cookie', f'express={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000'
                             + ('; Secure' if self.request_scheme == 'https' else ''))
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

    def conversation_token(self, db, owner):
        identifier = self.headers.get('X-Express-Conversation')
        if not identifier:
            return owner
        if not conversation.UUID.fullmatch(identifier) or not db.execute(
            'SELECT 1 FROM conversations WHERE id=? AND owner=? AND archived=0',
            (identifier, owner)
        ).fetchone():
            raise KeyError
        return identifier

    def validate_draft_stock(self, cart, previous):
        validate_stock(cart, self.server.index.products,
                       getattr(self.server, 'stock_by_sku', None), previous)

    def catalogue_item(self, product):
        digest = getattr(self.server,'photo_by_sku',{}).get(product['sku'])
        stock = getattr(self.server, 'stock_by_sku', {}).get(product['sku'], {})
        photo = {'photo': '/catalogue-photo/' + digest + '.jpg'} if digest else {}
        return {**product, **stock, **photo} if stock or photo else product

    def workspace_payload(self, db, owner, token):
        state = read_workspace(db, token)
        account = read_workspace(db, owner) if owner != token else state
        state.update(favorites=account['favorites'], lists=account['lists'],
                     account_revision=account['revision'])
        orders = db.execute(
            'SELECT id,lines,created_at FROM simulated_orders WHERE token=? OR token IN '
            '(SELECT id FROM conversations WHERE owner=?) ORDER BY rowid DESC LIMIT 100',
            (owner, owner)
        )
        state['orders'] = [{'id': row['id'], 'lines': json.loads(row['lines']), 'date': row['created_at']}
                           for row in orders]
        keys = set(state['cart']) | set(state['favorites'])
        for item in state['lists']:
            keys.update(item['cart'])
        items = {sku: self.catalogue_item(self.server.index.products[sku]) for sku in keys if sku in self.server.index.products}
        for sku in keys - items.keys():
            row = db.execute('SELECT name FROM products WHERE sku=?', (sku,)).fetchone()
            if row:
                items[sku] = {'sku': sku, 'name': row['name'], 'retired': True}
        state['products'] = items
        index = self.server.index
        conversation.merge_sku_intentions(index, state)
        for row in state.get('intentions', []):
            row['items'] = [index.products[sku] for sku in row['skus'] if sku in index.products]
            refresh_saved_candidates(index, row)
            row['items'] = [self.catalogue_item(item) for item in row['items']]
            if (row['review_required'] and row['total'] == len(row['items']) == 1
                    and not any(row.get(flag) for flag in ('pending','refined','manual_lookup',
                                                          'replaces','visual','learned_rule','structured'))
                    and index.exact_mustela_alias(row['query'],row['items'][0]['sku'])):
                row['review_required'] = False
        state['transcription_ready'] = self.server.transcriber.ready
        state['transcription_provider'] = getattr(self.server, 'transcription_provider', 'whisper')
        state['transcription_max_seconds'] = getattr(self.server.transcriber, 'MAX_SECONDS', 300)
        state['undo_available'] = bool(state.pop('draft_undo', None))
        state['voice_ordering_enabled'] = getattr(self.server, 'voice_ordering_enabled', False)
        state['usage_dashboard'] = self.server.usage_dashboard
        state['messages'] = conversation.messages(db, token)
        for message in state['messages']:
            message['event'] = json.loads(message['event'])
            message['event']['items'] = [self.catalogue_item(index.products[sku])
                                         for sku in message['event'].get('skus', [])
                                         if sku in index.products]
            for operation in message['event'].get('operations', ()):
                sku = operation['target'].removeprefix('cart:')
                if operation['target'].startswith('cart:') and sku in index.products:
                    operation['name'] = index.products[sku]['name']
        state['conversations'] = [dict(row) for row in db.execute(
            'SELECT id,title,archived,updated_at FROM conversations WHERE owner=? AND archived<2 '
            'ORDER BY updated_at DESC,rowid DESC', (owner,)
        )]
        return state

    def manage_conversation(self, db, owner, body):
        action = body['action']
        if action == 'create':
            identifier = secrets.token_hex(16)
            if body.get('resume_legacy') and not db.execute(
                'SELECT 1 FROM conversations WHERE owner=?', (owner,)
            ).fetchone():
                legacy = read_workspace(db, owner)
                revision = legacy.pop('revision')
                save_workspace(db, owner, revision, {**EMPTY, 'favorites': legacy['favorites'],
                                                      'lists': legacy['lists']})
                legacy.update(favorites=[], lists=[])
            else:
                legacy = {}
            db.execute('INSERT INTO workspaces(token,state) VALUES (?,?)',
                       (identifier, json.dumps(legacy)))
            db.execute('INSERT INTO conversations(id,owner,title) VALUES (?,?,?)',
                       (identifier, owner, 'Nouvelle commande'))
            return {'id': identifier}
        identifier = body['id']
        row = db.execute('SELECT archived FROM conversations WHERE id=? AND owner=?',
                         (identifier, owner)).fetchone()
        if not row or row['archived'] == 2:
            raise ValueError
        if action == 'rename':
            title = body['title'].strip()
            if not 1 <= len(title) <= 80:
                raise ValueError
            db.execute('UPDATE conversations SET title=? WHERE id=?', (title, identifier))
        elif action in {'archive', 'restore'}:
            db.execute('UPDATE conversations SET archived=? WHERE id=?', (action == 'archive', identifier))
        elif action == 'delete' and row['archived'] and body.get('confirmed') is True:
            # Preserve the order's owner and immutable history after deleting the conversation.
            if db.execute('SELECT 1 FROM simulated_orders WHERE token=?', (identifier,)).fetchone():
                db.execute('DELETE FROM conversation_messages WHERE conversation=?', (identifier,))
                db.execute("UPDATE workspaces SET state='{}' WHERE token=?", (identifier,))
                db.execute("UPDATE conversations SET archived=2,title='' WHERE id=?", (identifier,))
            else:
                db.execute('DELETE FROM conversations WHERE id=?', (identifier,))
                db.execute('DELETE FROM workspaces WHERE token=?', (identifier,))
        else:
            raise ValueError
        return {'id': identifier}

    def check_bulk_learning(self, db, index, owner, previous, body):
        choices = body['bulk_choices']
        if not isinstance(choices,list) or len(choices)>120:
            raise ValueError
        learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner)
        structured = getattr(self.server,'structured_interpreter',structured_input)
        lines = structured(learned,previous['bulk'])
        if lines is None:
            lines = learned.interpret(previous['bulk'])
        by_source = {row['original']:row for row in lines}
        added = Counter()
        proposed = []
        for choice in choices:
            row = by_source.get(redact(normalize_input(choice['source'])))
            sku,quantity = choice['sku'],choice['quantity']
            if not row or sku not in index.products or type(quantity) is not int or not 1<=quantity<=9999:
                raise Conflict
            added[sku] += quantity
            if choice['rule'] and (choice['rule']!=row.get('learned_rule') or
                    (not choice['manual'] and not any(item['sku']==sku for item in row['items']))):
                raise Conflict
            if choice['manual'] and not row['total'] and not row.get('pending'):
                proposed.append((row['query'],sku,row['original']))
        if any(body['cart'].get(sku,0)-previous['cart'].get(sku,0)<qty for sku,qty in added.items()):
            raise Conflict
        for query,sku,source in proposed:
            # Use opaque evidence identifiers, never store the complete order.
            evidence = learning.key(source)
            try:
                learning.propose(db,index,self.server.catalogue_version,'alias',query,sku,
                                 'customer_selection',sha256(evidence.encode()).hexdigest(),owner)
            except ValueError:
                continue

    def learning_authorized(self):
        configured = getattr(self.server, 'learning_secret', '')
        supplied = self.headers.get('X-Express-Reviewer', '')
        return bool(configured and secrets.compare_digest(configured.encode(), supplied.encode()))

    def learning_action(self, db, index, body):
        revision = self.server.catalogue_version
        operation = body['action']
        if operation == 'propose':
            evidence = body['evidence'].strip()
            if not 8 <= len(evidence) <= 300 or redact(evidence) != evidence:
                raise ValueError('Indiquez une source vérifiée, sans donnée client.')
            learning.propose(db, index, revision, body['kind'], body['expression'],
                             body['target'], 'employee', evidence)
        elif operation == 'import_verified_ai':
            learning_evidence_import.import_verified(db,index,body,self.server.learning_reviewer)
        elif operation == 'import_fixture':
            case = body['case']
            entry = load_review(case)['events'][-1]
            assessment = entry['assessment']
            if (entry['decision'] not in {'approve','revise'} or
                    assessment.get('clarification_required') is not False or
                    len(assessment['candidates']) != 1 or not assessment.get('aliases')):
                raise ValueError('Aucun alias vérifié dans la dernière décision.')
            for alias in assessment['aliases']:
                candidate = assessment['candidates'][0]
                if index.products.get(candidate['sku']) != candidate:
                    raise ValueError('La référence a changé depuis la revue du cas.')
                learning.propose(db, index, revision, 'alias', alias, candidate['sku'],
                                 'fixture', f'{case}/{entry["id"]}')
        else:
            learning.review(db, index, revision, body['id'], operation,
                            self.server.learning_reviewer, body['reason'])
        return learning.report(db, revision, index)

    def allowed_host(self):
        return self.headers.get('Host') in self.server.allowed_hosts

    def do_GET(self):
        if not self.allowed_host():
            return self.reply(403, {'error': 'Accès local requis.'})
        url = urlsplit(self.path)
        if url.path.startswith(('/api/','/catalogue-photo/')):
            refresh_photo_snapshot(self.server)
        photo = re.fullmatch(r'/catalogue-photo/([0-9a-f]{64})\.jpg', url.path)
        if photo:
            if photo[1] in getattr(self.server,'photo_digests', ()):
                try:
                    payload = (visual_catalogue.OBJECTS/(photo[1]+'.jpg')).read_bytes()
                except OSError:
                    pass
                else:
                    return self.reply(200,payload,'image/jpeg')
            return self.reply(404,{'error':'Photographie indisponible.'})
        if url.path in STATIC:
            name, mime = STATIC[url.path]
            return self.reply(200, (ROOT / 'web' / name).read_bytes(), mime)
        if url.path in {'/internal/photo-review','/photo-review.js'}:
            page = url.path.endswith('/photo-review')
            return self.reply(200,(ROOT/'web'/('photo-review.html' if page else 'photo-review.js')).read_bytes(),
                              'text/html' if page else 'text/javascript')
        protected_photo = re.fullmatch(r'/api/photo-evidence/([0-9a-f]{64})',url.path)
        if url.path == '/api/photo-review' or protected_photo:
            if not self.learning_authorized():
                return self.reply(403,{'error':'Accès de revue requis.'})
            if not self.server.rate_limit.allow('read'):
                return self.reply(429,{'error':'Trop de demandes.'})
            if protected_photo:
                try:
                    payload,mime = photo_review.photo_bytes(protected_photo[1])
                except (OSError,ValueError):
                    return self.reply(404,{'error':'Photographie indisponible.'})
                return self.reply(200,payload,mime)
            try:
                offset = int(parse_qs(url.query).get('offset',['0'])[0])
                if not 0<=offset<=100000:
                    raise ValueError
            except ValueError:
                return self.reply(400,{'error':'Page invalide.'})
            try:
                filters = parse_qs(url.query)
                search = filters.get('q',[''])[0]
                if len(search)>120:
                    raise ValueError
                items = photo_review.read_queue(offset,filters.get('status',['all'])[0],
                    grouped=filters.get('group',['0'])[0]=='1',cause=filters.get('cause',['all'])[0],
                    query=search,index=self.server.index,photos=self.server.photo_by_sku)
            except ValueError:
                return self.reply(400,{'error':'Filtre de revue invalide.'})
            return self.reply(200,items)
        if self.server.fixture_review and url.path in {'/internal/fixture-review','/review.js'}:
            html = url.path.endswith('fixture-review')
            return self.reply(200,(ROOT/'web'/('review.html' if html else 'review.js')).read_bytes(),
                              'text/html' if html else 'text/javascript')
        if self.server.fixture_review and url.path == '/api/fixture-review':
            case = parse_qs(url.query).get('case',[None])[0]
            try:
                return self.reply(200,load_review(case))
            except KeyError:
                return self.reply(404,{'error':'Cas introuvable.'})
        if url.path == '/favicon.ico':
            return self.reply(204, b'', 'image/x-icon')
        if not self.server.rate_limit.allow('read'):
            return self.reply(429, {'error': 'Trop de demandes. Réessayez dans un instant.'})
        if url.path == '/api/learning':
            if not self.learning_authorized():
                return self.reply(403, {'error': 'Accès de revue requis.'})
            with closing(self.connect_database()) as db:
                return self.reply(200, learning.report(db, self.server.catalogue_version, self.server.index))
        if url.path == '/internal/ai-usage' and self.server.usage_dashboard:
            with closing(self.connect_database()) as db:
                return self.reply(200,dashboard(db),'text/html')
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
                with closing(self.connect_database()) as db, db:
                    owner = self.token(db)
                    learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner or '')
                    try:
                        manual_scope = self.conversation_token(db, owner) if owner and 'bulk_manual' in params else None
                    except KeyError:
                        return self.reply(404, {'error':'Conversation introuvable.'})
                    result = learned.find(query, offset=offset)
                    if learned.hits:
                        learning.metric(db, 'search', 'learned_match')
                structured_orders = getattr(self.server, 'structured_orders', False)
                if not offset and visual_catalogue.visual_query(query, strict=structured_orders):
                    visual = {'query':query,'intention_kind':'product'}
                    visual_catalogue.add_visual_candidates(index,visual,strict=structured_orders)
                    if visual.get('items') or structured_orders:
                        result = {**visual,'total':len(visual['items'])}
                result['items'] = [self.catalogue_item(item) for item in result['items']]
                if manual_scope:
                    for item in result['items']:
                        item['manual_proof'] = sign(self.server.review_signing_key, ['manual', manual_scope, item['sku']])
                return self.reply(200, result)
            return self.reply(200, {'total': len(index.products), 'status': 'browse',
                                    'items': [self.catalogue_item(item) for item in self.server.browse[offset:offset+25]]})
        if url.path == '/api/workspace':
            with closing(self.connect_database()) as db:
                token = self.token(db)
                cookie = None
                if token is None:
                    token = cookie = secrets.token_hex(32)
                    with db:
                        db.execute('INSERT INTO workspaces(token) VALUES (?)', (token,))
                try:
                    active = self.conversation_token(db, token)
                except KeyError:
                    return self.reply(404, {'error': 'Conversation indisponible.'})
                with db:
                    db.execute('BEGIN')
                    payload = self.workspace_payload(db, token, active)
                return self.reply(200, payload, cookie=cookie)
        self.reply(404, {'error': 'Page introuvable.'})

    def do_POST(self):
        if not self.allowed_host() or self.headers.get('Origin') != self.request_scheme + '://' + self.headers['Host']:
            return self.reply(403, {'error': 'Origine refusée.'})
        if not self.server.rate_limit.allow('write'):
            return self.reply(429, {'error': 'Trop de demandes. Réessayez dans un instant.'})
        if urlsplit(self.path).path == '/api/transcribe':
            return self.transcribe()
        refresh_photo_snapshot(self.server)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 180000 or self.headers.get_content_type() != 'application/json':
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            with closing(self.connect_database()) as db, db:
                path = urlsplit(self.path).path
                index = self.server.index
                if path == '/api/photo-review':
                    if not self.learning_authorized():
                        return self.reply(403,{'error':'Accès de revue requis.'})
                    result = photo_review.decide(index,body,self.server.learning_reviewer)
                    refresh_photo_snapshot(self.server, force=True)
                    return self.reply(200,result)
                if path == '/api/learning':
                    if not self.learning_authorized():
                        return self.reply(403, {'error': 'Accès de revue requis.'})
                    db.execute('BEGIN IMMEDIATE')
                    try:
                        result = self.learning_action(db, index, body)
                    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
                        db.rollback()
                        return self.reply(400, {'error': str(error) if isinstance(error, ValueError)
                                                else 'Proposition ou décision invalide.'})
                    db.commit()
                    return self.reply(200, result)
                token = self.token(db)
                if not token:
                    return self.reply(403, {'error': 'Rechargez votre espace de test.'})
                owner = token
                if path == '/api/conversations':
                    db.execute('BEGIN IMMEDIATE')
                    response = self.manage_conversation(db, owner, body)
                elif path == '/api/interpret':
                    value = body['text']
                    if not isinstance(value, str) or len(value) > 24000:
                        raise ValueError
                    provider = OpenAIInterpreter(self.server.interpretation_config,token,self.server.ai_ledger)
                    learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner)
                    structured = getattr(self.server,'structured_interpreter',structured_input)
                    lines = structured(learned, value) if getattr(self.server, 'structured_orders', False) else None
                    response = ({'lines':lines, 'route':'structured'} if lines is not None else
                                route_interpretation(learned, value, self.server.interpretation_config,provider))
                    for line in response['lines']:
                        if response.get('route') == 'deterministic':
                            if getattr(self.server, 'structured_orders', False):
                                identify(learned, line)
                            else:
                                visual_catalogue.add_visual_candidates(learned,line)
                        line['items'] = [self.catalogue_item(item) for item in line['items']]
                    if learned.hits:
                        learning.metric(db, 'list', 'learned_match')
                    if response.get('learned_bypass'):
                        learning.metric(db, 'list', 'provider_route_bypassed')
                    response['review_receipt'] = reviewed_list(
                        self.server.review_signing_key, self.conversation_token(db, owner), value,
                        response['lines'], response.get('ai_session_id') if response.get('route') == 'ai' else None)
                elif path == '/api/fixture-review' and self.server.fixture_review:
                    if getattr(self.server, 'learning_secret', '') and not self.learning_authorized():
                        return self.reply(403, {'error':'Utilisez la clé de revue pour enregistrer la décision.'})
                    if getattr(self.server, 'learning_secret', ''):
                        body['reviewer'] = self.server.learning_reviewer
                    response = record_review(body,index.products)
                elif path in {'/api/workspace', '/api/confirm', '/api/message', '/api/intentions'}:
                    revision = body['revision']
                    if type(revision) is not int or revision < 0:
                        raise ValueError
                    db.execute('BEGIN IMMEDIATE')
                    token = self.conversation_token(db, owner)
                    previous = read_workspace(db, token)
                    if path == '/api/message':
                        if token == owner or not conversation.UUID.fullmatch(body['request']):
                            raise ValueError
                        duplicate = db.execute(
                            'SELECT 1 FROM conversation_messages WHERE conversation=? AND request=?',
                            (token, body['request'])
                        ).fetchone()
                        if not duplicate:
                            if previous.pop('revision') != revision:
                                raise Conflict
                            value, seconds = body['text'], body.get('seconds')
                            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 24000:
                                raise ValueError
                            if seconds is not None and (type(seconds) is not int or not 1 <= seconds <= 300):
                                raise ValueError
                            try:
                                learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner)
                                clean, reply, event = conversation.turn(learned, previous, value,
                                    structured=getattr(self.server,'structured_interpreter',structured_input)
                                    if getattr(self.server, 'structured_orders', False) else None,
                                    history=lambda: ((row['request'], json.loads(row['event'])) for row in db.execute(
                                        'SELECT request,event FROM conversation_messages WHERE conversation=? '
                                        'ORDER BY rowid DESC', (token,))))
                                if learned.hits:
                                    learning.metric(db, 'conversation', 'learned_match')
                                if event.get('learned_applied'):
                                    learning.metric(db, 'conversation', 'learned_edit')
                            except (RuntimeError, OSError) as error:
                                raise ServiceUnavailable from error
                            saved_cart = read_workspace(db, token)['cart']
                            validate_cart(previous['cart'], index.products, saved_cart)
                            self.validate_draft_stock(previous['cart'], saved_cart)
                            save_workspace(db, token, revision, previous)
                            db.execute(
                                'INSERT INTO conversation_messages(conversation,request,customer,assistant,event,seconds) '
                                'VALUES (?,?,?,?,?,?)', (token, body['request'], clean, reply, json.dumps(event), seconds)
                            )
                            db.execute(
                                "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP,title=CASE "
                                "WHEN title='Nouvelle commande' THEN ? ELSE title END WHERE id=?",
                                (' '.join(clean.split())[:55] or 'Nouvelle commande', token)
                            )
                        response = self.workspace_payload(db, owner, token)
                    elif path == '/api/intentions':
                        if token == owner or previous.pop('revision') != revision:
                            raise Conflict
                        observation_state = {'intentions': list(previous.get('intentions', []))}
                        learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner)
                        try:
                            learned.validate_choices(previous, body)
                        except ValueError as error:
                            return self.reply(409, {'error': str(error)})
                        conversation.change_draft(previous, body, index)
                        visual_catalogue.observe_clarification(db, owner, observation_state, body)
                        learning.observe_choices(db, index, self.server.catalogue_version, owner,
                                                 observation_state, body)
                        saved_cart = read_workspace(db, token)['cart']
                        validate_cart(previous['cart'], index.products, saved_cart)
                        self.validate_draft_stock(previous['cart'], saved_cart)
                        save_workspace(db, token, revision, previous)
                        response = self.workspace_payload(db, owner, token)
                    elif path == '/api/workspace':
                        if previous['revision'] != revision:
                            raise Conflict
                        if body.get('bulk_choices') and getattr(self.server,'structured_orders',False):
                            self.check_bulk_learning(db, index, owner, previous, body)
                        account = read_workspace(db, owner) if owner != token else previous
                        previous.update(favorites=account['favorites'], lists=account['lists'])
                        validated = validate_state(body, index.products, previous, db, owner)
                        self.validate_draft_stock(validated['cart'], previous['cart'])
                        if owner != token:
                            if any(validated[key] != account[key] for key in ('favorites', 'lists')):
                                if body.get('account_revision') != account['revision']:
                                    raise Conflict
                                account.update(favorites=validated['favorites'], lists=validated['lists'])
                                save_workspace(db, owner, account.pop('revision'), account)
                            validated.update(favorites=[], lists=[])
                        save_workspace(db, token, revision, validated)
                        response = {'revision': revision + 1} if owner == token else self.workspace_payload(db, owner, token)
                    else:
                        if body.get('confirmed') is not True:
                            raise ValueError
                        choices = body.get('choices', [])
                        if not isinstance(choices, list):
                            raise ValueError
                        if choices:
                            learned = learning.LearnedIndex(index, db, self.server.catalogue_version, owner)
                            learned.validate_choices(previous, {'action':'add', 'choices':choices})
                        bulk = body.get('bulk_review')
                        def prepare_bulk(state):
                            picked, remaining, notes, checked, session = verified_bulk(
                                self.server.review_signing_key, token, state, bulk, index.products)
                            cart = dict(Counter(state['cart']) + Counter(picked))
                            updated = {**state, 'cart':cart, 'bulk':remaining,
                                       'bulk_notes':notes, 'bulk_choices':checked}
                            if session:
                                updated['ai_sessions'] = [*state.get('ai_sessions', []), session]
                            if updated['bulk_choices'] and getattr(self.server,'structured_orders',False):
                                self.check_bulk_learning(db, index, owner, state, updated)
                            return validate_state(updated, index.products, state, db, owner)
                        identifier = SimulatedOrders.confirm(db, token, revision, index.products,
                                                             body.get('pending_choice'), token != owner,
                                                             choices, index, prepare_bulk if bulk is not None else None,
                                                             getattr(self.server, 'stock_by_sku', None))
                        if choices and previous['revision'] == revision:
                            selection = {'action':'add', 'choices':choices}
                            visual_catalogue.observe_clarification(db, owner, previous, selection)
                            learning.observe_choices(db, index, self.server.catalogue_version, owner,
                                                     previous, selection)
                        response = {'id': identifier, 'simulated': True}
                else:
                    return self.reply(404, {'error': 'Action introuvable.'})
            return self.reply(200, response)
        except StockUnavailable as error:
            return self.reply(422, {'error': str(error)})
        except ServiceUnavailable:
            return self.reply(503, {'error': 'Recherche catalogue indisponible. Réessayez.'})
        except Conflict:
            return self.reply(409, {'error': 'Le brouillon a changé dans un autre onglet. Rechargez-le.'})
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return self.reply(400, {'error': 'Vérifiez les références, quantités et limites de saisie.'})

    def transcribe(self):
        provider = self.server.transcriber
        language = parse_qs(urlsplit(self.path).query, keep_blank_values=True).get('language', ['ar'])[0]
        if language not in provider.LANGUAGES:
            return self.reply(400, {'error': 'Choisissez Darija ou Français pour la transcription.'})
        with closing(self.connect_database()) as db:
            owner = self.token(db)
            if not owner:
                return self.reply(403, {'error': 'Rechargez votre espace de test.'})
            try:
                if self.conversation_token(db, owner) == owner:
                    raise KeyError
                length = int(self.headers.get('Content-Length', '0'))
                mime = self.headers.get_content_type()
                if mime not in provider.FORMATS or not 0 < length <= provider.MAX_BYTES:
                    return self.reply(400, {'error': 'Format ou taille du message vocal invalide.'})
            except (KeyError, ValueError):
                return self.reply(400, {'error': 'Conversation ou message vocal invalide.'})
        if not provider.ready:
            return self.reply(503, {'error': 'Transcription locale non configurée.'})
        try:
            audio = self.rfile.read(length)
            if len(audio) != length:
                raise RuntimeError('Message vocal incomplet.')
            text = provider.transcribe(audio, mime, language)
            return self.reply(200, {'text': normalize_voice_transcript(text, language)})
        except RuntimeError as error:
            return self.reply(503, {'error': str(error)})

    def log_message(self, *args):
        return

def load_stock_snapshot(path, products):
    return {
        sku: {'stock': stock, 'regular_price_centimes': price}
        for sku, (name_hash, stock, price) in json.loads(path.read_text()).items()
        if sku in products and visual_catalogue.title_hash(products[sku]['name']) == name_hash
    }


def configure_server(server, index, interpretation_config):
    server.rate_limit = LocalRateLimit()
    server.transcriber = LocalTranscriber(
        os.getenv('EXPRESS_WHISPER_CLI', ''), os.getenv('EXPRESS_WHISPER_MODEL', ''),
        os.getenv('EXPRESS_FFMPEG', 'ffmpeg')
    )
    server.index = index
    server.review_signing_key = secrets.token_bytes(32)
    server.voice_ordering_enabled = os.getenv('EXPRESS_TEST_VOICE_ORDERING', '1') == '1'
    server.structured_orders = os.getenv('EXPRESS_STRUCTURED_ORDERS') == '1'
    server.photo_lock = Lock()
    server.photo_stamp = None
    server.photo_next_check = 0
    refresh_photo_snapshot(server, force=True)
    server.catalogue_version = learning.catalogue_version(index)
    secret = os.getenv('EXPRESS_LEARNING_REVIEW_TOKEN', '')
    server.learning_secret = secret if len(secret) >= 32 else ''
    server.learning_reviewer = os.getenv('EXPRESS_LEARNING_REVIEWER', 'employee')[:80]
    server.interpretation_config = interpretation_config
    if server.structured_orders:
        server.structured_interpreter = StructuredOrders(index)
    server.ai_ledger = Ledger()
    server.fixture_review = os.getenv('EXPRESS_FIXTURE_REVIEW') == '1'
    server.usage_dashboard = os.getenv('EXPRESS_AI_USAGE_DASHBOARD') == '1'
    server.browse = sorted(index.products.values(), key=lambda product: product['name'].casefold())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--stock-snapshot', type=Path,
                        default=ROOT / 'data' / 'stock-snapshot.json')
    args = parser.parse_args()
    interpretation_config = ProviderConfig.from_environment()
    migrate()
    refresh_search_names()
    index = Search.load()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        configure_server(server, index, interpretation_config)
        if os.getenv('EXPRESS_TRANSCRIPTION_PROVIDER') == 'chirp3':
            from chirp_transcription import ChirpTranscriber

            server.transcriber = ChirpTranscriber(os.getenv('EXPRESS_GOOGLE_CLOUD_PROJECT', ''),
                                                  os.getenv('EXPRESS_FFMPEG', 'ffmpeg'))
            server.transcription_provider = 'chirp3'
        if args.stock_snapshot.is_file():
            server.stock_by_sku = load_stock_snapshot(args.stock_snapshot, index.products)
        if server.structured_orders:
            server.daemon_threads = False
        server.allowed_hosts = {f'{host}:{args.port}' for host in ('127.0.0.1','localhost')}
        print(f'Para Officinal Express · http://127.0.0.1:{args.port}', flush=True)
        try:
            server.serve_forever()
        finally:
            server.server_close()
            if server.structured_orders:
                server.structured_interpreter.close()

if __name__ == '__main__':
    main()
