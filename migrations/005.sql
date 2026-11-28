CREATE TABLE IF NOT EXISTS visual_feedback (
    owner TEXT NOT NULL,
    intention TEXT NOT NULL,
    candidate_set TEXT NOT NULL,
    sku TEXT NOT NULL REFERENCES products(sku),
    color TEXT NOT NULL,
    evidence_kind TEXT NOT NULL CHECK(evidence_kind IN ('confirmed_candidate')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(owner, intention, candidate_set)
);
