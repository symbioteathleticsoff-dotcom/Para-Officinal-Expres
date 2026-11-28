CREATE TABLE IF NOT EXISTS ai_sessions (
  id TEXT PRIMARY KEY, scope TEXT NOT NULL, request_hash TEXT NOT NULL,
  model TEXT NOT NULL, effort TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status TEXT NOT NULL, proposal TEXT, interpretation_score REAL, order_score REAL
);
CREATE INDEX IF NOT EXISTS ai_sessions_dedupe ON ai_sessions(scope,request_hash,created_at);
CREATE TABLE IF NOT EXISTS ai_attempts (
  id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES ai_sessions(id),
  attempt INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status TEXT NOT NULL, reserved_microusd INTEGER NOT NULL, cost_microusd INTEGER,
  latency_ms REAL, input_tokens INTEGER, cached_tokens INTEGER, cache_write_tokens INTEGER,
  output_tokens INTEGER, reasoning_tokens INTEGER, provider_request_id TEXT,
  UNIQUE(session_id,attempt)
);
CREATE INDEX IF NOT EXISTS ai_attempts_time ON ai_attempts(created_at);
CREATE TABLE IF NOT EXISTS ai_confirmations (
  order_id TEXT NOT NULL REFERENCES simulated_orders(id),
  session_id TEXT NOT NULL UNIQUE REFERENCES ai_sessions(id),
  PRIMARY KEY(order_id,session_id)
);
