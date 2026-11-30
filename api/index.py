from contextlib import closing
from functools import lru_cache
import sqlite3
import hmac
import json
import os
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlsplit

from catalogue import ROOT, Search, normalize
from hosted_storage import Connection
from interpretation_provider import ProviderConfig
from server import Handler, configure_server, load_stock_snapshot
from visual_catalogue import title_hash


ROUTES = frozenset({'workspace', 'search', 'conversations', 'message',
                    'interpret', 'intentions', 'confirm', 'transcribe'})


@lru_cache(maxsize=1)
def hosted_server():
    with closing(Connection()) as database:
        rows = database.execute('SELECT sku,name FROM products WHERE visible=1 ORDER BY sku')
        index = Search([{'sku': row['sku'], 'name': row['name'], 'normalized': normalize(row['name'])}
                        for row in rows])
    if not index.products:
        raise RuntimeError('The test catalogue is empty')
    state = SimpleNamespace()
    configure_server(state, index, ProviderConfig('deterministic'))
    project = os.getenv('EXPRESS_HOSTED_CHIRP_PROJECT')
    credentials_json = os.getenv('EXPRESS_HOSTED_CHIRP_CREDENTIALS')
    if project and credentials_json:
        from google.auth.exceptions import GoogleAuthError
        from google.oauth2.service_account import Credentials
        from chirp_transcription import HostedChirpTranscriber

        try:
            info = json.loads(credentials_json)
            if (isinstance(info, dict) and info.get('type') == 'service_account'
                    and info.get('project_id') == project
                    and info.get('token_uri') == 'https://oauth2.googleapis.com/token'):
                credentials = Credentials.from_service_account_info(
                    info, scopes=['https://www.googleapis.com/auth/cloud-platform'],
                )
                state.transcriber = HostedChirpTranscriber(project, credentials)
                state.transcription_provider = 'chirp3'
        except (GoogleAuthError, TypeError, ValueError):
            pass

    manifest = ROOT / 'preview-photos.json'
    if manifest.is_file():
        state.photo_by_sku = {
            sku: digest for sku, (name_hash, digest) in json.loads(manifest.read_text()).items()
            if sku in index.products and title_hash(index.products[sku]['name']) == name_hash
        }
    stock_manifest = ROOT / 'preview-stock.json'
    if stock_manifest.is_file():
        state.stock_by_sku = load_stock_snapshot(stock_manifest, index.products)
    state.review_signing_key = hmac.digest(os.environ['TURSO_AUTH_TOKEN'].encode(),
                                         b'para-officinal-bulk-review', 'sha256')
    return state


class handler(Handler):
    request_scheme = 'https'
    connect_database = Connection

    def allowed_host(self):
        return self.headers.get('Host') in {
            os.environ.get('VERCEL_URL'),
            os.environ.get('VERCEL_BRANCH_URL'),
            os.environ.get('VERCEL_PROJECT_PRODUCTION_URL'),
        }

    def dispatch(self, method):
        url = urlsplit(self.path)
        if url.path in {'/api/index', '/api/index.py'}:
            parameters = dict(parse_qsl(url.query, keep_blank_values=True))
            route = parameters.pop('expressRoute', '')
            self.path = '/api/' + route + '?' + urlencode(parameters)
        else:
            route = url.path.removeprefix('/api/')
        if route not in ROUTES:
            return self.reply(404, {'error': 'Page introuvable.'})
        if not self.allowed_host():
            return self.reply(403, {'error': 'Accès refusé.'})
        environment = os.environ.get('VERCEL_ENV')
        production_simulator = (environment == 'production'
                                and os.environ.get('EXPRESS_PRODUCTION_SIMULATOR') == '1')
        if environment != 'preview' and not production_simulator:
            return self.reply(503, {'error': 'Service de test indisponible.'})
        try:
            self.server = hosted_server()
        except (OSError, RuntimeError, ValueError, KeyError, sqlite3.Error):
            return self.reply(503, {'error': 'Service de test indisponible.'})
        method(self)

    def do_GET(self):
        self.dispatch(Handler.do_GET)

    def do_POST(self):
        self.dispatch(Handler.do_POST)
