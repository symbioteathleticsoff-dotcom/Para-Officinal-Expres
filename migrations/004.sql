CREATE TABLE learning_rules (
    id INTEGER PRIMARY KEY,
    scope TEXT NOT NULL CHECK(scope IN ('global','customer')),
    owner TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('alias','description','operation')),
    expression TEXT NOT NULL,
    key TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','active','rejected','disabled','ambiguous')),
    catalogue TEXT NOT NULL,
    interpreter INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_at TEXT,
    UNIQUE(scope, owner, kind, key, target, catalogue, interpreter),
    CHECK((scope='global' AND owner='') OR (scope='customer' AND owner<>''))
);
CREATE INDEX learning_lookup ON learning_rules(owner, catalogue, interpreter, status);
CREATE TABLE learning_evidence (
    rule INTEGER NOT NULL REFERENCES learning_rules(id),
    source TEXT NOT NULL,
    reference TEXT NOT NULL,
    PRIMARY KEY(rule, source, reference)
);
CREATE TABLE learning_reviews (
    id INTEGER PRIMARY KEY,
    rule INTEGER NOT NULL REFERENCES learning_rules(id),
    action TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE learning_metrics (
    entrypoint TEXT NOT NULL,
    metric TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(entrypoint, metric)
);
