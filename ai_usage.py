"""Local accounting and concurrent admission control for OpenAI Standard requests."""
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from html import escape
import hashlib
import json
import os
import secrets

from catalogue import connect, DB

# USD per million tokens. Standard, short context, 30-minute cache writes.
PRICES = {
    'gpt-6-luna': ('0.10','0.01','0.125','0.50'),
    'gpt-6.1-terra': ('1','0.05','1.25','5'),
    'gpt-6.2-sol': ('2','0.10','2.50','10'),
    'gpt-6.2-astra': ('8','0.40','10','40'),
}

class UsageLimit(ValueError):
    pass

def env_int(name, default, ceiling):
    value = int(os.getenv(name,str(default)))
    if not 1 <= value <= ceiling:
        raise ValueError(f'{name} must be between 1 and {ceiling}')
    return value

def usd_limit(name, default):
    try:
        value = Decimal(os.getenv(name,default))
        if value.is_finite() and 0 <= value <= 100000:
            return int(value*1_000_000)
    except InvalidOperation:
        pass
    raise ValueError(f'Invalid {name}')

@dataclass(frozen=True)
class Limits:
    daily: int
    monthly: int
    requests_per_minute: int
    max_request_bytes: int
    max_output_tokens: int

    @classmethod
    def from_environment(cls):
        return cls(usd_limit('EXPRESS_AI_DAILY_USD','5'),
                   usd_limit('EXPRESS_AI_MONTHLY_USD','25'),
                   env_int('EXPRESS_AI_REQUESTS_PER_MINUTE', 12, 120),
                   env_int('EXPRESS_AI_MAX_REQUEST_BYTES', 24000, 64000),
                   env_int('EXPRESS_AI_MAX_OUTPUT_TOKENS', 4000, 16000))

def token_usage(raw):
    input_details = raw.get('input_tokens_details') or {}
    output_details = raw.get('output_tokens_details') or {}
    values = {
        'input_tokens':raw.get('input_tokens'), 'output_tokens':raw.get('output_tokens'),
        'cached_tokens':input_details.get('cached_tokens'),
        'cache_write_tokens':input_details.get('cache_write_tokens',input_details.get('cache_creation_tokens')),
        'reasoning_tokens':output_details.get('reasoning_tokens'),
    }
    for key, value in values.items():
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f'Invalid token count: {key}')
    if values['input_tokens'] is None or values['output_tokens'] is None:
        raise ValueError('Missing total token usage')
    if values['reasoning_tokens'] is not None and values['reasoning_tokens'] > values['output_tokens']:
        raise ValueError('Reasoning tokens exceed total output')
    if (values['cached_tokens'] or 0)+(values['cache_write_tokens'] or 0) > values['input_tokens']:
        raise ValueError('Cache details exceed total input')
    return values

def estimated_microusd(model, usage):
    base, cache, write, output = map(Decimal,PRICES[model])
    cached, written = usage['cached_tokens'] or 0, usage['cache_write_tokens'] or 0
    actual = (usage['input_tokens']-cached-written)*base + cached*cache + written*write + usage['output_tokens']*output
    return int(actual.to_integral_value(rounding=ROUND_CEILING))

class Ledger:
    def __init__(self, limits=None, path=DB, experiment=None):
        self.path = path
        self.limits = limits or Limits.from_environment()
        self.experiment = experiment

    def start(self, scope, model, effort, request):
        digest = hashlib.sha256(request).hexdigest()
        with closing(connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            same = db.execute("""SELECT id,status,proposal FROM ai_sessions
                WHERE scope=? AND request_hash=? AND
                (status='accepted' OR created_at >= datetime('now','-2 minutes'))
                ORDER BY rowid DESC LIMIT 1""",(scope,digest)).fetchone()
            if same:
                if same['status'] == 'accepted':
                    return same['id'],json.loads(same['proposal'])
                raise UsageLimit('Identical request is running or cooling down')
            identifier = secrets.token_hex(16)
            db.execute('INSERT INTO ai_sessions(id,scope,request_hash,model,effort,status) VALUES (?,?,?,?,?,?)',
                       (identifier,scope,digest,model,effort,'running'))
            return identifier,None

    def reserve(self, identifier, attempt, model, request_bytes, max_output):
        limits = self.limits
        if request_bytes > limits.max_request_bytes:
            raise UsageLimit('Remote request too large')
        base, _, write, output = map(Decimal,PRICES[model])
        reserve = int((max(base,write)*(request_bytes+1024)+output*max_output)
                      .to_integral_value(rounding=ROUND_CEILING))
        with closing(connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if self.experiment is not None:
                prefix, request_cap, spend_cap = self.experiment
                scope = db.execute('SELECT scope FROM ai_sessions WHERE id=?',(identifier,)).fetchone()
                if not scope or not scope[0].startswith(prefix):
                    raise UsageLimit('Invalid experiment scope')
                requests, spend = db.execute("""SELECT COUNT(*),
                    COALESCE(SUM(COALESCE(a.cost_microusd,a.reserved_microusd)),0)
                    FROM ai_attempts a JOIN ai_sessions s ON s.id=a.session_id
                    WHERE substr(s.scope,1,length(?))=?""",(prefix,prefix)).fetchone()
                if requests >= request_cap or spend+reserve > spend_cap:
                    raise UsageLimit('Experiment request or expenditure ceiling reached')
            totals = db.execute("""SELECT
                COALESCE(SUM(CASE WHEN created_at >= date('now') THEN COALESCE(cost_microusd,reserved_microusd) ELSE 0 END),0),
                COALESCE(SUM(CASE WHEN created_at >= date('now','start of month') THEN COALESCE(cost_microusd,reserved_microusd) ELSE 0 END),0),
                COUNT(CASE WHEN created_at >= datetime('now','-1 minute') THEN 1 END)
                FROM ai_attempts WHERE created_at >= date('now','start of month') OR created_at >= datetime('now','-1 minute')""").fetchone()
            if totals[0]+reserve > limits.daily or totals[1]+reserve > limits.monthly:
                raise UsageLimit('Estimated spend limit reached')
            if totals[2] >= limits.requests_per_minute:
                raise UsageLimit('Remote request rate limit reached')
            return db.execute("""INSERT INTO ai_attempts(session_id,attempt,status,reserved_microusd)
                                  VALUES (?,?,?,?)""",(identifier,attempt,'in_flight',reserve)).lastrowid

    def settle(self, attempt_id, model, status, latency, usage=None, request_id=None, zero=False):
        usage = usage or {}
        cost = estimated_microusd(model,usage) if usage else 0 if zero else None
        with closing(connect(self.path)) as db, db:
            db.execute("""UPDATE ai_attempts SET status=?,cost_microusd=?,latency_ms=?,input_tokens=?,
                cached_tokens=?,cache_write_tokens=?,output_tokens=?,reasoning_tokens=?,provider_request_id=? WHERE id=?""",
                (status,cost,latency,usage.get('input_tokens'),usage.get('cached_tokens'),
                 usage.get('cache_write_tokens'),usage.get('output_tokens'),usage.get('reasoning_tokens'),
                 request_id,attempt_id))
        return cost

    def finish(self, identifier, status, proposal=None):
        with closing(connect(self.path)) as db, db:
            db.execute('UPDATE ai_sessions SET status=?,proposal=? WHERE id=?',
                       (status,json.dumps(proposal,ensure_ascii=False) if proposal is not None else None,identifier))

    def grade(self, identifier, interpretation, order):
        with closing(connect(self.path)) as db, db:
            db.execute('UPDATE ai_sessions SET interpretation_score=?,order_score=? WHERE id=?',
                       (interpretation,order,identifier))

def usd(value):
    return '—' if value is None else f'${value/1_000_000:.4f}'

def dashboard(db):
    rows = db.execute("""SELECT model,effort,COUNT(*) sessions,
       SUM(status='accepted') interpreted,
       SUM(COALESCE(cost,0)) cost, SUM(COALESCE(reserve,0)) outstanding,
       COUNT(DISTINCT order_id) confirmed, AVG(interpretation_score) interpretation_accuracy,
       AVG(order_score) final_accuracy, COUNT(order_score) graded
       FROM ai_sessions s LEFT JOIN (
           SELECT session_id,SUM(cost_microusd) cost,
                  SUM(CASE WHEN cost_microusd IS NULL THEN reserved_microusd ELSE 0 END) reserve
           FROM ai_attempts WHERE created_at>=date('now','start of month') GROUP BY session_id
       ) a ON a.session_id=s.id
       LEFT JOIN ai_confirmations c ON c.session_id=s.id
       WHERE s.created_at>=date('now','start of month')
       GROUP BY model,effort ORDER BY model,effort""").fetchall()
    total = sum(row['cost'] for row in rows)
    accepted = sum(row['interpreted'] for row in rows)
    confirmed = db.execute("""SELECT COUNT(DISTINCT c.order_id) FROM ai_confirmations c
                              JOIN ai_sessions s ON s.id=c.session_id
                              WHERE s.created_at>=date('now','start of month')""").fetchone()[0]
    html = ['<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
            '<title>Usage IA · Para Officinal Express</title><link rel="stylesheet" href="/style.css">',
            '<main><p><a href="/">Retour aux achats</a></p><h1>Usage et coûts IA</h1>',
            '<p><a href="/internal/learning">Revue et suivi des connaissances</a></p>',
            '<p>Mois en cours (UTC). Estimations API en USD.</p>',
            f'<p>Dépenses estimées <strong>{usd(total)}</strong> · Réservations ouvertes {usd(sum(row["outstanding"] for row in rows))}</p>',
            f'<p>Coût par interprétation aboutie {usd(total/accepted if accepted else None)} · Coût par commande simulée confirmée {usd(total/confirmed if confirmed else None)}</p>',
            '<table class="usage-table"><thead><tr><th>Modèle</th><th>Effort</th><th>Sessions</th><th>Interprétées</th><th>Confirmées</th><th>Coût</th><th>Exactitude interprétation</th><th>Exactitude commande projetée</th><th>Évaluées</th></tr></thead><tbody>']
    def accuracy(value):
        return '—' if value is None else f'{100*value:.1f} %'
    for row in rows:
        cells = (row['model'],row['effort'],row['sessions'],row['interpreted'],row['confirmed'],usd(row['cost']),
                 accuracy(row['interpretation_accuracy']),accuracy(row['final_accuracy']),row['graded'])
        html.append('<tr>'+''.join(f'<td>{escape(str(cell))}</td>' for cell in cells)+'</tr>')
    html.append('</tbody></table><h2>Derniers appels</h2><table class="usage-table"><thead><tr>'
                '<th>Session</th><th>Modèle</th><th>Tentative</th><th>État</th><th>Entrée</th>'
                '<th>Cache lu</th><th>Cache écrit</th><th>Sortie</th><th>Raisonnement</th>'
                '<th>Latence (ms)</th><th>Coût</th></tr></thead><tbody>')
    attempts = db.execute("""SELECT a.*,s.model FROM ai_attempts a JOIN ai_sessions s ON a.session_id=s.id
                             ORDER BY a.id DESC LIMIT 50""")
    for row in attempts:
        cells = (row['session_id'][:12],row['model'],row['attempt'],row['status'],row['input_tokens'],
                 row['cached_tokens'],row['cache_write_tokens'],row['output_tokens'],row['reasoning_tokens'],
                 round(row['latency_ms']) if row['latency_ms'] is not None else None,usd(row['cost_microusd']))
        html.append('<tr>'+''.join(f'<td>{escape(str(cell) if cell is not None else "—")}</td>' for cell in cells)+'</tr>')
    html.append('</tbody></table><p>Les scores proviennent des cas évalués. Une confirmation simulée ne mesure pas l’exactitude.</p></main></html>')
    return ''.join(html).encode()
