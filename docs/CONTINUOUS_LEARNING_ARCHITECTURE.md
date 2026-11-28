# Para Officinal Express continuous learning

## Decision and research

Use a reviewed SQLite knowledge base and deterministic rules. Product rules bind an entire extracted product phrase to an active SKU. An operation rule binds a short phrase to a fixed operation with a quantity slot. The application parses the slot from the current request and resolves its target in the current conversation. This keeps the skill reusable when word order, quantity, customer or target changes.

| Technique | Decision |
|---|---|
| Persistent knowledge, alias learning and normalization | Use versioned, scoped exact phrase mappings. Case, accents and whitespace normalize at lookup. Keep original catalogue text and review evidence separate. |
| Parameterized interpretation templates | Support standalone set, increment and decrement phrases with the original quantity grammar and exactly one eligible draft target. |
| Exact request and interpretation caching | Keep existing provider request admission and deduplication. Store reusable product phrases and operation slots. Whole-message or completed-order caching would confer little benefit on changed quantities and contexts. |
| Semantic caching and case-based reasoning | Use recorded cases as review evidence. Similarity can help staff find examples, while execution requires a reviewed rule and fresh validation. Research on general-purpose semantic cache hit rates does not establish an acceptable SKU error rate for pharmacy ordering. |
| Retrieval-augmented knowledge and ranking | Retrieve reviewed aliases and descriptions only on catalogue misses. Phase 8 already evaluated BM25, trigram search and rank fusion. Broad retrieval raised candidate recall but returned results for impossible volumes until numeric filters were applied. |
| Active learning and human feedback | Surface recurring unresolved lookups with evidence counts and flag conflicting mappings. Give staff authority to approve, reject or mark ambiguity. |
| Supervised models, knowledge distillation and continual training | Defer training until verified, independently evaluated examples justify it. Weight updates require a model lifecycle, stable benchmarking and defenses against forgetting. |

Research references include [case-based reasoning](https://www.cs.auckland.ac.nz/~ian/CBR/AICom.pdf), [verified semantic caching](https://openreview.net/pdf/6dd63f56b08f7f563ab8e60a9a1d5bc1096e45e4.pdf), [retrieval-augmented generation](https://arxiv.org/abs/2005.11401), [knowledge distillation](https://arxiv.org/abs/1503.02531) and [continual-learning interference](https://doi.org/10.1073/pnas.1611835114). The existing retrieval comparisons are in [Phase 8 accuracy](LANGUAGE_PHASE8_ACCURACY.md).

## Storage, applicability and verification

Migration `004.sql` adds four tables. The catalogue fingerprint hashes sorted active SKU and exact name pairs. `learning.VERSION` versions rule semantics. Bump it when changing extraction or applicability in a way that could change how an existing rule executes.

| Table | Contents |
|---|---|
| `learning_rules` | Stable ID, global or customer scope, browser-owner key, rule type, original phrase, normalized key, SKU or operation, lifecycle status, creation and verification times, catalogue fingerprint and interpreter version. The unique key merges identical proposals within the same scope and versions. |
| `learning_evidence` | Deduplicated observations by rule, source and reference. Sources identify customer selection, changed candidate, independently sourced employee proposal or fixture decision. |
| `learning_reviews` | Append-only review history with server-configured reviewer, action, reason and timestamp. |
| `learning_metrics` | Aggregate search, list and conversation counters. No message text, order contents or customer identifiers. Existing AI ledger measures provider attempts and spend. |

The schema encodes applicability by rule kind. Product phrases must match the whole extracted product, with no added constraints or recognized uncertainty. Operations take a current quantity and resolve against a uniquely eligible current target. Customer rules are filtered by the original browser workspace owner. A private rule has no promotion action. To propose the same expression globally, supply an independent evidence source and review the global record separately. An approved conflicting expression cannot silently take precedence. Staff can mark an expression ambiguous within its scope, which suspends its learned use.

A customer who manually searches to resolve an original catalogue miss, then explicitly adds a verified catalogue selection, can generate a private candidate. A manually changed learned candidate can supply conflicting evidence. Both are unverified observations. Refinements and substitutions remain separate from this path. Evidence stores the extracted phrase and a random intention identifier. It excludes the full transcript, original quantity and entire order. Collection rejects structural instructions, numeric expressions and obvious private-data forms, and is capped at 100 distinct rules per browser owner.

The loopback knowledge page is `/internal/learning`. Set `EXPRESS_LEARNING_REVIEW_TOKEN` to a random secret of at least 32 characters and optionally set `EXPRESS_LEARNING_REVIEWER`. The browser holds the key in page memory. Review API reads and writes require it, and writes require the existing same-origin check. When configured, the existing fixture-review writes require the key too. Staff can inspect source references, current products, status, counts, conflicts and history. They can approve, reject, disable, reopen a disabled record or mark ambiguity. A corrected mapping is a fresh proposal with the old decision retained. Fixture alias imports use the latest qualifying fixture decision and recheck the current catalogue. Previously recorded fixture decisions require staff to independently verify their provenance on import and approval.

Approval rejects known catalogue hits, duplicate catalogue names, incompatible scopes and active conflicts. Product activation probes the original parser at quantities 2 and 12 and requires the existing extraction to preserve quantity and segmentation. Operation activation probes overlap with known commands and catalogue phrases. Broader regressions run offline before releasing parser or rule-semantics changes. Customer feedback alone cannot make a rule executable. The browser still requires explicit candidate addition and order confirmation.

## Runtime and rollback

The original engine extracts quantity, negation, attributes and product spans. A rule is consulted on a catalogue miss under the same constraints. Description matches require manual choice and make no packaging claim in customer-facing output. Typed attributes and extended phrases remain under catalogue validation. Search also consults reviewed exact phrases after normal retrieval fails.

Conversation supports a learned standalone correction when existing command handling leaves it unhandled. The original operation executor validates arithmetic and applies it to the only current target. More than one possible target leads to a clarification. Rules do not store old quantities or contextual identifiers.

Deterministic mode remains the default. In an already configured experimental list route, a fully supported learned batch bypasses the provider. For a mixed batch with a single eligible unresolved product, only that source fragment may be sent through the existing provider interface and usage safeguards. The suggestion must pass existing catalogue and source grounding, preserve the local quantity and require manual selection. Failure keeps the local rows. Context-rich or multiple unresolved fragments in such a mixed batch stay local for review. Existing provider routes for requests without learned results keep their prior behavior. Customer chat remains local.

Disable a rule to remove it from subsequent requests. Catalogue or interpreter version changes invalidate it until a new proposal is verified. A stale learned conversation candidate is blocked at draft addition and can be searched again manually. The review history survives rollback. The application builds a scoped rule snapshot per request from SQLite, so no cross-customer cache or long-lived invalidation is needed.

## Evaluation and latency

Run `PYTHONPATH=. python3 -B tests/evaluate_continuous_learning.py` after importing the catalogue. It uses a separate temporary database and an external provider stub that fails if called. No evaluation rule was installed in the workstation database. The example phrase `sabon novobak` already retrieves a catalogue candidate in Phase 8, so the experiment used a spelling distinct enough to reproduce an actual baseline miss.

| Evaluation cohort | Before | With reviewed rules | Configured provider routes bypassed |
|---|---:|---:|---:|
| Exact replay of two synthetic teaching requests across two owners | 0/4 | 4/4 | 4 |
| New wording and quantities across four synthetic owners | 0/6 | 6/6 | 6 |
| Frozen Phase 8 development set | 320 baseline projections | 320 identical | Not measured |
| Frozen Phase 8 held-out set, separate from rule selection | 80 baseline projections | 80 identical | Not measured |

The alias recovered Novobac with fresh counts of 3, 12 and 20. The description rule surfaced the reviewed CeraVe 473 ml candidate with fresh counts of 2, 7 and 9 and a choice still required. Neither result verifies a packaging attribute. A synthetic operation rule changed the quantity to three on two distinct existing catalogue products and asked for clarification in a two-target draft. These are controlled examples. The frozen held-out run measures behavioral parity, and customer-level generalization remains unmeasured.

Baseline parser median/P95 was **4.753/13.786 ms**. The learned path including its SQLite rule snapshot was **5.259/17.132 ms**, from three passes over the same 400 fixtures. These timings are local and exclude HTTP and provider time. The evaluation exercised **zero provider attempts**. Ten configured routes were bypassed under the controlled setup. Dollar savings and actual live avoided executions have no measured counterfactual. The dashboard reports bypasses separately from the real provider ledger and leaves dollar savings unmeasured.

Regression coverage includes altered volume and brand, negation, concurrent scopes, conflicting feedback, invalid and inconsistent model proposals, outage fallback, changed catalogue, restart, rollback, stale draft suggestions, and 100-reference input. Existing simulated-order checks continue to apply.

## Remaining limitations and longer-term strategy

The learning store supports SKU aliases, identifying description mappings and three controlled operations. It does not yet maintain independent packaging attribute facts, general brand or category substitutions, or arbitrary language patterns. Free-text evidence can require independent source verification. The historical AI archives can inform employee proposals, and this experiment used synthetic reviewed mappings because independent employee labels were unavailable. Local browser identity and a shared employee credential remain appropriate only for this loopback setup. Authenticated employee accounts, owner lifecycle and retention controls, and a representative blinded evaluation are needed before a multi-user pilot.

Accumulate adjudicated examples and measure held-out performance by pharmacy, lexical family, language and catalogue revision. Compare compact local models first on narrow advisory tasks such as extracting product spans or proposing candidate ranks. Keep SKU validation, quantity and negation checks, and order confirmation in the deterministic application. Verify data rights, provider terms and privacy obligations before assembling any training corpus. No model training or paid experiment was run.

## Phase 10 acquisition audit and visual evidence

The [archived-response audit](../output/phase10/archived-learning-audit.jsonl) replays 132 genuine saved proposals locally and logs each source, projected candidates, applicable source constraints and the qualification gate. There were 38 complex-oracle, 78 already-candidate-or-ambiguous, and 16 unverified local alignment, context or quantity outcomes. None became a verified teaching example. The projection and model output are separate from the source of any approval. See [Phase 10 accuracy and learning](LANGUAGE_PHASE10_ACCURACY_AND_LEARNING.md) for the proposed paid diagnostic and acceptance criteria.

A color term such as `khder` is reusable linguistic vocabulary. A green cap is a reviewed image-level attribute tied to a source hash and an exact SKU mapping. A customer who chooses a particular photograph is ordinary private clarification evidence. Migration 005 records confirmed visual candidate choices under the local owner with an intention and candidate-set ID. It stores no quantity, raw customer message, global alias or inferred preference. The app records no choice merely because a model returns a candidate. Existing authorized reviewer workflows, version binding, rollback and private isolation still govern publishable aliases and operations.

The startup photo index applies active catalogue names and verified associations. Proposed image analysis is excluded from ranking. Reviewed color observations contribute only to candidate ordering after ordinary catalogue retrieval and explicit-brand filtering. Feedback cannot override a brand, format or quantity. A customer’s identity and order context remain private. Versioned review of richer visual facts and private-feedback triage in `/internal/learning` remain outstanding. An evaluation benchmark must remain write-isolated from production of approved rules until its independent score has been recorded. No genuine new external AI teaching run was executed in Phase 10.

## Phase 12 controlled acquisition of reusable interpretations

The protected review action `import_verified_ai` accepts only a scoped teaching session with a completed metered provider attempt. It reconstructs the exact request hash for the frozen anonymized expression, checks the local failure with a known quantity, validates actual proposed operations, and checks the independently attested SKU and quantity against the projected result. It creates a pending alias proposal with separate provider and reviewer evidence. Existing approval and conflict checks are still required before local activation. This was tested using a synthetic temporary ledger. No real teaching requests were made and genuine learning remains unverified.

The proposed trial has 16 independently reviewed unfamiliar requests and one GPT-6.1 Terra Responses API call per case, low reasoning, schema v2, no retries, at most 1,400 input tokens and 350 output tokens. Eight should be teachable single-product misses, four should deliberately have an ambiguity or contradictory variant, and four are reserved for scope or alignment failures in the evaluation of targeted proposals. Only cases meeting the single-product teaching gate are eligible for import. At the planning limits, the Standard token estimate is **$0.0504** and proposed hard expenditure cap is **$0.10**. Use the ledger and stop on provider access or spending limits. Separate approval is required to run this experiment. [Official model and pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra).

Freeze the local baseline and blind evaluation expressions before any training activity. Have reviewers verify the actual SKU, quantity, explicit attributes and whether alternatives remain valid. Verify exact replay, new quantities, independent customers, changed wording, unrelated products, contradictory variants, restart and rollback with provider access disabled. Preserve evidence with the revision and enforce that the approved mapping has no stored order quantity. Do not train on the independent benchmark. Visual candidate families may be reused through shared reviewed attributes. A private selection among compatible alternatives is not authorization to resolve a global alias to one SKU.
