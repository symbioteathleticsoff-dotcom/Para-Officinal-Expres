# Accuracy recovery and realistic customer benchmark

## Dataset and provenance

The 500-case evaluation is a newly authored synthetic benchmark grounded in the supplied catalogue. It is independent of the historical development fixtures and was frozen before the V1 baseline or any parser edit. Its SHA-256 is `42d8e5e9317ff062101f41854ed9d3fd7684c187fb3ed6cad8ded0c2e5784639`. The V1 source checkpoint is `78f5a463c49ec4be46d1117292439696d0a1f9e9f0139c458b6a3230ed754679`. Both are local artifacts. Runtime code has no dependency on the 500 requests or answers.

The five 100-case cohorts cover ordinary French, ordinary Moroccan Darija, mixed French–Darija, explicit corrections and multi-instruction orders, and difficult or ambiguous descriptions. Input contains catalogue names and edited catalogue phrases with natural count words, varied punctuation, borrowed French product names in Darija, and controlled spelling variation. Product references in the oracle use exact SKUs and original names. Requests do not use SKU ordering. Each cohort includes orders of 1, 3, 5, 10, 20, 50 and 100 references. These are generated catalogue-based scenarios with constructed answers. No case has authenticated customer provenance or an employee label. Catalogue family ambiguity and the acceptability of some colloquial expressions require field review before making customer-level claims.

See the [frozen fixtures](../tests/fixtures/customer-orders-v1.jsonl), [generation source](../tests/customer_accuracy_fixtures.py), [scorer](../tests/customer_accuracy.py), [V1 checkpoint](../output/accuracy-recovery/v1-source.tar.gz), [V1 observations](../output/accuracy-recovery/customer-v1-observations.jsonl) and [metrics JSON](../output/accuracy-recovery/customer-v1-summary.json).

## V1 baseline

Strict scoring requires the intended SKU and exact fresh quantity on each clear row, all specified options on intentionally ambiguous rows, safe withholding where clarification is required, and no extra active rows. A complete order is representative only of its authored synthetic scenario. Line-level metrics use one-to-one alignment based on catalogue candidate membership and source text match. Product identification is an exact singleton. Quantity accuracy permits lexical alignment for a missing product candidate and requires the authored amount or an explicitly unknown count. Candidate recall credits an aligned shortlist containing an acceptable SKU. Missing candidates and unaligned mentions are reported separately.

A clarification is counted when a row is held or has no selected candidate under the deterministic bulk preselection criteria. Unnecessary clarification counts clear expected rows with such a hold. Its denominator is clear expected rows, and unaligned missing mentions are separately reported. Wrong automatic choices count observable SKU and quantity errors before explicit addition. Final employee-assisted accuracy is unmeasured. Latency is warm in-process computation on this Mac. The run used the plain deterministic local baseline and made no provider calls.

| Cohort | Strict orders | SKU identified | Correct quantity | SKU + quantity | Candidate recall | Missing candidates / unaligned mentions | Wrong auto SKU / qty | Necessary clarification caught | Unnecessary clarification | P50 / P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| French | 53/100 | 567/671 | 625/671 | 567/671 | 624/671 | 47 / 41 | 0 / 0 | 0/0 | 63/671 | 13.87 / 113.161 |
| Darija | 52/100 | 566/671 | 621/671 | 564/671 | 623/671 | 48 / 21 | 0 / 3 | 0/0 | 85/671 | 14.037 / 143.088 |
| French–Darija | 46/100 | 547/671 | 616/671 | 546/671 | 610/671 | 61 / 27 | 0 / 1 | 0/0 | 98/671 | 16.037 / 115.937 |
| Complex | 39/100 | 564/671 | 613/671 | 539/671 | 637/671 | 34 / 21 | 1 / 23 | 0/0 | 89/671 | 17.524 / 153.693 |
| Difficult | 43/100 | 551/638 | 622/671 | 550/671 | 617/671 | 54 / 39 | 0 / 1 | 49/66 | 55/605 | 15.001 / 120.177 |


The 500 orders contain 3,355 intended references. V1 passed 233 orders and recalled 3,111 aligned references. It produced wrong automatic selections in 28 cases, including 23 complex orders. These are parser/review-output errors. No order was submitted and existing confirmation remains required.

| Customer language across all cohorts | Strict orders | Correct SKU and quantity | Recall |
|---|---:|---:|---:|
| French | 79/200 | 1105/1357 | 1249/1357 |
| Darija | 83/150 | 839/999 | 937/999 |
| French–Darija | 71/150 | 822/999 | 925/999 |


Language across all cohorts follows the authored message framing. Darija product mentions often retain French commercial names. The cohorts and language slices serve different purposes and should not be added together.

| Difficulty | Strict complete orders |
|---|---:|
| Ordinary | 151/300 (50.3%) |
| Complex | 39/100 (39.0%) |
| Difficult | 43/100 (43.0%) |


| References per order | Strict complete orders | SKU and quantity | Candidate recall | Wrong automatic cases | P50 / P95 ms |
|---|---:|---:|---:|---:|---:|
| 1 | 152/220 | 144/220 | 177/220 | 10 | 6.098 / 13.631 |
| 3 | 56/120 | 272/360 | 312/360 | 5 | 17.184 / 25.234 |
| 5 | 22/75 | 283/375 | 318/375 | 3 | 27.824 / 54.859 |
| 10 | 3/40 | 329/400 | 374/400 | 3 | 59.119 / 81.402 |
| 20 | 0/25 | 433/500 | 477/500 | 2 | 115.937 / 147.062 |
| 50 | 0/10 | 428/500 | 476/500 | 3 | 283.688 / 505.291 |
| 100 | 0/10 | 877/1000 | 977/1000 | 2 | 578.617 / 912.38 |


Ordinary synthetic orders are not reliably complete at the tested mix. They pass 151/300 overall. Longer orders compound individually unresolved references. In the historical 188/320 result, the hard stratum supplied 61 of the 132 failures despite representing 80 of 320 cases. Its strict score was 19/80 against 169/240 across the other three strata. The hard stratum disproportionately affected that result, but the new ordinary sample still exposes a substantial gap.

## All 132 historical development failures

The original historical score was 188/320. Replaying the checkpointed V1 with the same strict scorer reproduced 189/320 because the repository already includes the Phase 12 allocation improvement for H026. Each of the 132 archival failures has a diagnostic record with raw input, expected result, parser output, span graph, candidate and quantity alignment, potential brand or variant losses, correction evidence, and counterfactual results. The primary labels sum to 132.

| Primary evidence | Cases |
|---|---:|
| Fixture semantics, context or ambiguity need independent adjudication | 79 |
| Ambiguity or candidate selection gate | 21 |
| Expected product absent from candidates, cause unresolved | 17 |
| Segmentation intervention sufficient | 12 |
| Canonical description intervention sufficient | 1 |
| Combined or unresolved | 1 |
| Already recovered by current V1 | 1 |

Darija or mixed-language span evidence, brand and variant retention, count alignment, target scope, contextual references, validation, and clarification appear as secondary signals. A semantic directive or an unaligned span can account for more than one observed failure. Actual cause cannot be uniquely identified from the fixture alone for the 79 flagged cases. In particular, forced selection and reclassifying a pending line can answer a fixture without establishing that a customer intended that variant.

The controlled interventions apply to 53 mechanically scorable archived failures. Effects count only additional passes over V1. They overlap and are optimistic diagnostics.

| Intervention | Additional strict passes |
|---|---:|
| Align and preserve intended product spans | 12 |
| Supply canonical product description | 1 |
| Correct parsed quantity alone | 0 |
| Remove pending-state gate alone | 0 |
| Add missing candidate for review alone | 0 |
| Put expected candidate first alone | 0 |
| Force correct selection where present | 8 |
| Span alignment and quantity combined | 13 |
| Span alignment, canonical description and quantity | 34 |
| All interventions combined | 52 |

The canonical description is an oracle substitution, and the forced selection is a diagnostic only. The lack of a quantity-only win does not mean quantity accuracy is adequate. The alignment and clean-description interventions expose larger upstream problems, and 23 complex synthetic orders had a wrong automatic selection. See the [case evidence](../output/accuracy-recovery/historical-132-failures.jsonl) and [oracle totals](../output/accuracy-recovery/development-summary.json).

## Alternatives and release decision

| Approach | Strict development passes | Correct candidate recalled | Correct SKU and quantity |
|---|---:|---:|---:|
| V1 deterministic pipeline | 189/320 | 282/318 | 279/318 |
| Source-bound same-product repeat operation, implemented | 190/320 | 283/318 | 280/318 |
| Typed, review-only alternative retrieval, experimental | 189/320 | 296/318 | 280/318 |

A source-bound graph operation recovers one explicit repeat phrase where an otherwise unresolved line contains a clear preceding product and count. It reuses the existing local interpretation and increment validator, requires a sole reliable catalogue candidate, retains the original combined expression, and refuses to infer an ambiguous product or exceed the quantity limit. On development it repairs F076 from unresolved to five Novobac units. On four separately authored transfer probes with different catalogue products and counts, V1 passed 0/4 and V2 passed 4/4. These probes exercise the same phrase family. Both V1 and V2 produced identical output on the 500-case evaluation and 80 older held-out fixtures. The narrow change does not establish a lift on realistic customer requests.

The alternative typed retriever combines lexical retrieval and BM25 with independently verified matching title constraints. Its fourteen additional expected candidates stay review-only. It did not change automatic selections or reach one additional strict complete-order pass. Keep it experimental until line-level false positives and assisted outcomes are independently evaluated.

For a larger advance, compare a span-first structured parser with the current fragment-first engine. Represent products, quantities, variant attributes and order operations as separate source spans. Attach each quantity or edit to a unique product intention and abstain when multiple links remain plausible. A constrained decoder can retain alternatives and enforce count and variant requirements before candidate selection. Lightweight local learning is a plausible later comparison for span boundaries and link scoring. A segmental CRF can use span features and catalogue similarity. A supervised link classifier would need adjudicated source spans and relationship labels by language. Catalogue names alone do not train correction scope or customer intentions. No model was trained in this stage. [Segmental CRF research](https://proceedings.neurips.cc/paper/2004/file/eb06b9db06012a7a4179b8f3cb5384d3-Paper.pdf)

See the [offline alternative comparison](../output/accuracy-recovery/alternative-summary.json), [runtime comparison](../output/accuracy-recovery/runtime-comparison.json), and [scope transfer probes](../output/accuracy-recovery/repeat-transfer-probes.json).

## AI evidence and engineering direction

The archived AI evidence shows failures from shortening descriptions to generic product terms, omitting brands or explicit variants, proposing edits without a valid earlier target or quantity, and confusing contextual conditions with product identification. Retaining source brands recovered 7 exact projections on the 113-response historical replay, from 72 to 79, which measures deterministic grounding on fixed responses. The later 132-response archive still had 38 multi-line/oracle problems, 78 requests where existing candidates or ambiguity already explained the case, and 16 with unresolved local context/count alignment. Those archives do not justify sending complete orders to another model or using generated proposals as labels. Keep paid AI disabled. A future narrow experiment needs independently adjudicated source spans and must show a clear incremental benefit on a known failure class. [Phase 8 replay analysis](LANGUAGE_PHASE8_ACCURACY.md) · [Phase 10 archive audit](LANGUAGE_PHASE10_ACCURACY_AND_LEARNING.md)

The next accuracy milestone is 224/320. V2 is at 190/320, and the remaining gap is 34 strict passes. First adjudicate the 79 flagged historical cases, recording product spans, count spans, edit targets, and when clarification is required. Build separate development examples for scope, ellipsis and corrections. Compare source-aligned segmentation and binding before tuning retrieval. Require parity on both held-out sets and lower wrong automatic selection rates before increasing automatic coverage. Keep exact SKU, positive bounded quantities, and explicit order confirmation authoritative.

The final local suite passed 85 Python tests, the catalogue benchmark, JavaScript syntax and diff checks. No production settings, image acquisition, audio, UI, or paid AI was changed or used. All order flows remain simulated.
