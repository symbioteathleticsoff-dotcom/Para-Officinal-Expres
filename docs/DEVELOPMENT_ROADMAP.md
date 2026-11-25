# Roadmap and pilot plan

## Product requirements

Serve Moroccan pharmacies and parapharmacies working mainly at a pharmacy counter. Let users identify products from imperfect expressions and assemble accurate draft orders using the least possible navigation. Success requires evidence from actual purchase tasks and customer terminology.

| Phase | Status |
|---|---|
| 0–1 Discovery and catalogue | Local design, audit, import, schema and deterministic search normalization implemented |
| 2 Search | Exact, lexical, fuzzy, aliases and measured synthetic baseline implemented. Approved held-out evaluation, semantic comparison and calibration pending |
| 3 Workstation | Responsive local ordering, browser persistence, favorites, reusable lists and simulated order history implemented. Account authentication and cross-device recovery pending |
| 4 Bulk ordering | Deterministic parsing with per-line candidate review and saved unresolved input implemented. Provider-based interpretation and richer editing pending |
| 5 Administration | Versioned enrichment review, verified alias management, correction workflow and RBAC pending |
| 6 Voice | Optional browser dictation and editable transcript. Recorded upload, provider comparison and speaker validation pending |
| 7 Conversational identification | Explicit candidate selection available. Guided attribute questions and conversation pending |
| 8 Pilot | Local automated tests and browser checks. Protected deployment, formal audits and real-customer pilot pending |
| 9–10 Enhancements and integration | Planning only |

## AI and voice evaluation

A future interpretation provider should return original line IDs, extracted terms and proposed quantities in validated structured output. Catalogue search should resolve candidates independently. Keep provider operations separate from order submission and log model and prompt version for reviewed enrichment. Store evidence, verification and confidence separately. Add batch resumption and rollback before employee use.

For speech evaluation, recruit consenting Moroccan speakers and test French, Darija and mixed orders with catalogue names and spoken decimals. Measure product term error, quantity exactness, candidate recall and correction effort. Compare browser dictation and a recorded-audio provider using the same approved corpus. Document processing and retention before adding real audio. Current browser dictation is experimental.

## Pilot

Recruit pharmacy buyers and call center reviewers. Collect consented anonymized expressions, include duplicate SKUs and look-alike variants, and hold out an approved query set. Compare accuracy and elapsed time against the current workflow. Initial hypotheses are ten references in under two minutes, fifty in under eight, and a hundred with every line accounted for. Require zero silent substitutions. Exercise interruption, stale drafts, accessibility and mobile usage before a protected pilot. Production integration requires separate owner approval.

## Changelog

- Initial local increment includes catalogue audit, deterministic search and bulk parsing, responsive purchasing workspace and local simulated orders.
