# Phase 9 — Advanced retrieval and continuous intelligence

## Checkpoint and result

The recoverable Phase 8 source is [phase8-source.tar.gz](../output/phase9/phase8-source.tar.gz), SHA-256 `7d4ba43acbaceb16e5e6ddd85d1c0aa4a6659e96472e93f6d30b475a3cc6067d`. It excludes local databases, credentials and outputs. Extract to a separate directory and import the original catalogue CSV to reproduce the starting code.

Two brand-scoped catalogue abbreviation repairs raised displayed candidate recall on the 100-line fixture from **77/100 to 85/100**. All 100 quantities and 690 units survived. The full development benchmark remained at **186/320** strict passes. Broad BM25 and weighted fusion remain local experimental tools. The active ordering path retains deterministic search, existing reviewed learning, and explicit confirmation. This phase made zero paid API requests and zero production connections.

## BM25 methodology and hybrid retrieval

The Phase 8 frozen queries come from actual deterministic interpretation of each development utterance. The harness takes the parsed product text and applies the regular query normalizer. The expected SKU is used for scoring only. The previous result is a case-level best rank across parsed lines, so it can credit a candidate found on another line. Targets include unreviewed and disputed labels. A hit can coexist with ambiguous wording, an incorrect quantity, or an unsupported product variant.

Phase 9 searched the entire original utterance as a single query and independently searched each frozen parsed product query. The 16,159-record catalogue contains original names and reference strings. No oracle names or SKUs were appended to either query. Weighted reciprocal rank fusion uses existing lexical candidates, local SQLite FTS5 BM25, and optional approved learned candidates. Existing lexical and reviewed alias channels carry twice the ranking weight of BM25. The eligibility filter evaluates inferred facts separately from rank.

| Retrieval channel (318 case-level targets) | R@1 | R@3 | R@5 | R@10 | R@20 |
|---|---:|---:|---:|---:|---:|
| BM25 on original full request | 250 | 307 | 312 | 315 | 316 |
| BM25 on parsed product text | 296 | 316 | 317 | 318 | 318 |
| Existing lexical search, widened for measurement | 280 | 282 | 282 | 282 | 286 |
| Weighted fusion, eligible candidates only | 286 | 292 | 292 | 292 | 294 |

A separate set of 12 handwritten requests and independently written product intentions recovered 12/12 at rank one for raw text, the supplied product intentions and eligible fusion. These are local smoke probes, including familiar products. They were judged against the supplied catalogue and were authored within this project. They provide no blind customer sample. Earlier Phase 8 character n-gram tests remain the comparison for the extra channel. No embedding service or additional dependency was introduced.

BM25 allows partial lexical evidence to contribute, helping when a request contains extraneous words or a catalogue abbreviation. Parsing removes purchase words and separates products, increasing the chance the right reference ranks first. The stricter filter loses 24 targets by depth 20 relative to parsed BM25. This trade-off rules out treating the recall gain as an automatic-selection gain. [Retrieval measurements](../output/phase9/retrieval.json), [handwritten probes](../output/phase9/handwritten.json).

## Constraint and provenance model

`candidate_retrieval.py` stores constraint type, normalized value, source text and exclusion polarity. It derives candidate facts from the current original catalogue title, leaving the original identifiers and names unchanged. Recognizers cover a bounded brand and range vocabulary, product categories, volume, weight, concentration, dimensions, SPF, tint, packaging, pack and needle gauge. Only roles evidenced in the request are assessed. Each applicable constraint receives MATCH, CONTRADICTION or UNKNOWN. Unmentioned roles are not applicable. A detected contradiction puts a candidate in the contradictory group. Missing evidence remains in the unknown group. A conflict between positive and negative title evidence stays unresolved.

The assessment is conservative and lexical. It cannot prove that all product characteristics are present in a title. In particular, category terms can describe several products in a bundle. Some packaging colours, unlisted uses, manufacturer information, implicit ranges, or combined dimensions cannot be verified from this source. The title extraction is a derived assertion and is not employee or manufacturer verification. The prototype carries source evidence and maintains separate eligible, unknown and contradictory lists. Approximate matches and exact duplicate names remain review-only. This phase did not install the experimental ranker in customer ordering.

The active learned resolver and publication check now evaluate explicitly recognized constraints against the target catalogue title. Brand, range and variant mismatches or unverified identifying constraints block reuse. A known category contradiction also blocks reuse. A reviewer can still attest to a category description where the title has no recognized category. Phase 8's provider source-brand guard remains in place. Current numbers and context still come from the current message and conversation.

## Negative controls

Fourteen minimal controlled cases cover wrong brand, category, volume, weight, concentration, SPF, tint, dimensions, gauge, pack size, promotional packs, an explicit exclusion, ambiguous use and a nonexistent product. Thirteen surfaced a broad candidate. Twelve were flagged contradictory, one remained unknown, and one returned no result. **Zero incorrect eligible candidates and zero automatic selections** were observed on those controls. A separate pair of identical catalogue names remained review-only. The deliberately unresolved different-use case shows the need for verified usage evidence. These controls are independent of the earlier full-catalogue 50-volume comparison, where broad BM25 ignored the unsupported volume. [Negative-control results](../output/phase9/negative-controls.json).

## Continuous learning and AI-to-local verification

Existing knowledge approval, private rules, revision binding and rollback remain in use. The test suite covers evidence review, private-customer isolation, cross-customer reuse of approved global rules, rule conflicts, catalogue revisions, rollback, and invalidating pending decisions based on a suspended rule. Catalogue and interpreter revision mismatches prevent reuse. There is no separate time-based rule expiration. Customer corrections supply private pending evidence only. The current publishable rule categories remain aliases, descriptions and scoped operations. Verified product attributes, negative cases, ambiguous phrases and quantity expressions are research or review evidence. They are not new global rule types.

The controlled 100-request experiment used one teaching key for each of ten associations. Evaluation used ten previously unused message templates per association, Arabic-script and Arabizi input, French, different quantities, leading and trailing counts, and four isolated session identifiers. The aliases were selected to represent local misses, so the natural baseline was deliberately weak. New wording means a new surrounding message using the same approved alias. It does not establish transfer to a new synonym or typo. The 100 messages were generated from authored templates, and the separate 12 manual probes are the independently written sample. A 100-request independent, employee-reviewed challenge set remains outstanding.

| Configuration | Correct candidate | Exact first pass |
|---|---:|---:|
| Original engine | 0/100 | 0/100 |
| Original with reviewed aliases | 100/100 | 100/100 |
| Advanced constrained retrieval alone | 20/100 | Review-only |
| Advanced constrained retrieval with reviewed aliases | 70/100 | Review-only |

The fused system loses 30 learned candidates because experimental eligibility requires explicit supported fields and abstains on descriptions with no recognizable constraints. This is evidence to keep reviewed exact aliases on their existing independent path. All 100 counts were correct, no wrong automatic selections occurred on either active-path variant, and 100 eligible configured hybrid routes were bypassed. A provider stub failed the evaluation if called. These are avoided route invocations, with zero billed requests. The earlier exact-repeat and context tests reproduced 4/4 exact replays, 6/6 variations, and unchanged outputs across 320 development and 80 previously exposed hold-out cases. The latter serve as regression cases. [Generalization observations](../output/phase9/generalization.jsonl), [frozen regression](../output/phase9/frozen-learning.json).

The genuine-response archive screen covered 132 retained proposals. Of those, 38 require a more complex oracle, 78 already have local candidates or ambiguity, and 16 cannot establish a clean local quantity or context for a reusable single-line rule. No proposal met the strict criteria for independent single-product teaching. The isolated approval, activation, reuse and rollback lifecycle was exercised with synthetic evidence, and the existing targeted-assist test exercises the provider interface with a mock. Genuine AI assistance through employee verification and local reuse was not established end to end. No real employee decision was fabricated. [Archive screen](../output/phase9/archive-summary.json).

## Large-order audit

The measured fixture uses the 100 natural-name lines of the corrected H098 oracle. All 100 catalogue targets exist. All 23 original misses have line-level evidence with the old result, parsed text, lexical rank, BM25 rank, constraint statuses and the current displayed result. The Mustela `bébé → BB` and Uriage `premier/première → 1ER` repairs run only after ordinary matching fails. They preserve the requested numeric format and mark every repaired candidate for review. Eight of the 23 misses are now displayed. Fifteen still require retrieval or clarification. BM25 found 100/100 by depth ten and the experimental eligible list found 94/100 at the same depth. Neither result proves that the descriptions uniquely identify products.

The original H097 and H098 expectations contain 19 and 69 structured-to-text disagreements respectively. These include row 32, where the earlier structured list expects Condor minoxidil and the corresponding product wording describes white perforated Sediplast. The original fixture files and the corrected oracle were retained. The audit records both values, their titles and the original directives. None of these corrections was counted as a new strict pass. [All 23 original misses](../output/phase9/large-order-misses.jsonl), [fixture conflicts](../output/phase9/large-fixture-conflicts.json).

## Full benchmark and failure ceiling

| Strict development measure | Before | After |
|---|---:|---:|
| Exact complete orders | 186/320 | 186/320 |
| Displayed candidate recall | 282/318 | 282/318 |
| SKU and quantity recovery | 279/318 | 279/318 |
| Ambiguity detected | 26/37 | 26/37 |
| Wrong automatic SKU or quantity on comparable plain cases | 0 | 0 |
| Automatic selection on annotated information-only cases | 0/13 | 0/13 |

All per-case automatic selections were unchanged. The two plain-case row deficits remain. On the full suite, SKU-and-quantity recovery is a joint score and does not isolate quantities for all unambiguous lines. The 100-line fixture and 100 synthetic alias requests each scored 100/100 on their explicit quantities. Strict results on the original 85 semantic-review-flagged fixtures stayed at 6/85 and unflagged cases stayed at 180/235. No employee-reviewed independent benchmark was available.

All 134 remaining nonpasses have dated run evidence in the Phase 9 matrix. The first observable groups were intent or fixture review (79), segmentation or context (38), ambiguity or projection (8), retrieval or query construction (5), quantity or alignment (3), and intent constraints or context (1). These are triage labels. The user’s intended item cannot be reconstructed from all disputed fixtures. A generous retrieval-only oracle can add at most 12 passes under its stated rule, yielding **198/320**. It may repair candidate lists only and requires the current line count, quantity multiset and pending state to be compatible. It can still overcredit a wrong quantity-to-product alignment. It is a theoretical ceiling for this oracle and these retained spans.

The unchanged strict run measured about 4.08 ms median and 11.90 ms P95 per case after the changes. Experimental hybrid discovery and validation measured about 5.60 ms median and 14.01 ms P95 per case, excluding initialization. The frozen learned-index harness measured median/P95 of 4.71/13.92 ms without learning and 5.22/15.98 ms with learning. These are separate local timings with differing inputs and setup. No concurrency or production throughput claim follows. [Baseline](../output/phase9/before.jsonl), [after](../output/phase9/after.jsonl), [134 failure classifications](../output/phase9/failure-matrix.jsonl).

## Verification and next experiments

All 61 Python tests passed, along with the catalogue import check, catalogue search benchmark, JavaScript syntax check and diff whitespace check. No new browser claim is made for this phase. Deterministic order processing, quantity validation, knowledge authorization and rollback, explicit confirmation, and simulated order isolation retain their existing test coverage.

The next experiment needs individually authored, line-aligned customer wording with independent employee judgements and contradictory controls. It should include attribute provenance, contextual corrections, negation, alternative variants, and genuinely unfamiliar aliases. Use it to decide whether to expose a review-only shortlist from BM25 and to measure when recovered candidates become correct orders after clarification. Keep genuine AI teaching trials on hold until there is verified evidence for the proposed teaching example and separate authorization for any paid call. Complete-order accuracy and independently verified recall remain below or unmeasured against the acceptance objectives.
