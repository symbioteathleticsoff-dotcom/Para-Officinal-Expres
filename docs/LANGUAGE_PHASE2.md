# Phase 2 language engine evaluation

## Architecture audit

The app posts the raw paste to the loopback interpretation route. The existing `order_language.py` normalizes Unicode, applies Arabic-digit and number-word equivalences, protects compound quantities during segmentation, and classifies a bounded set of informational, conditional and exclusion cues. `Search.interpret` associates a parsed quantity with a product phrase. Lexical candidate retrieval prioritizes exact tokens, measured numeric values, name matches and bounded fuzzy alternatives. It has no verified semantic packaging metadata. The browser preselects a single selectable SKU, leaves multiple matches unselected, and requires a valid quantity and an explicit draft action. Database validation checks exact SKU strings, integer quantities and revision ownership. Final confirmation remains simulated.

The main structural issue was editing the last row directly before establishing which prior mention a correction referred to. The current increment adds an operation executor for named edits, explicit terminal quantities and same-product signed repeats. It records stable mention IDs and source expressions. It refuses a named edit with no matching mention, marks multiple plausible targets for clarification, and checks bounds before changing a quantity. The older parser still handles several recognized local operations and locale forms. Numeric metadata tags explicit product-side volumes, weights, concentrations, SPF, dimensions, gauges, pack counts, prices and discounts where recognized. Bare numerals are tagged as unspecified on the product side. Those tags do not independently create order quantities.

Failure signals from the 320-case Phase 2 baseline are overlapping. The scorer identified 47 cases with at least one expected SKU absent, 8 with a retrieved SKU and a missing or wrong count, 2 with fewer parsed rows than expected, and 85 with compound oracles requiring review. The latter includes linguistic context, conditions and business semantics; the automatic evidence cannot attribute each to one root cause. Identical-name duplicates, valid alternative variants and unsupported product attributes must be distinguished from retrieval failures. Two plain-oracle cases proposed wrong quantities following a revision chain or signed arithmetic. Both now have sequence-level regression tests.

## Fixture audit and corrected oracle

`tests/fixtures/natural-language-oracle-v2.jsonl` contains 400 canonical rows. The generator reads all 400 source fixtures and checks every literal expected SKU, including directive references, against the imported original WooCommerce catalogue. No literal expected SKU was missing or suppressed. The import digest is `c02b25f69a11c3c7de810a68f0255c75fbc0c08fbbc6cb0fbaf192771d99d60c`.

The original JSONL remains unchanged. The versioned artifact records quantity and expected state, catalogue names, directive types, explicitly named ambiguity sets and the source clauses. Its conflict entries record old and new SKU/quantity values and both original catalogue names per affected position. H097 disagrees in 19 positions and H098 in 69. For example, at position 32 the source text asks for Sediplast and the textual result says `0453`, whose catalogue name is **SEDIPLAST PERFORE 1M X 10 CM BLANC**. The legacy array says `0312`, whose name is **MINOXIDIL 2% SOLUTION SPRAY LE CONDOR**. The versioned artifact retains the textual ordering and attaches the complete discrepancy. Case H096 has no structured/text conflict.

127 rows contain directives requiring semantic review, including ambiguous descriptions, pack conversion or conditional behavior. A catalogue name audit establishes identifier integrity, while semantic approval of each constraint requires a reviewer. No competing variant was dropped simply to force a pass. The corrected oracle reproduces the previous 175/320 browser baseline when scored against the saved observations. Its development expectations are identical to the original textual development expectations.

## Architecture comparison

| Approach | Evidence | Decision |
|---|---|---|
| Existing deterministic parser | 175/320 development passes; 2/218 wrong quantities on plain-oracle selected lines | Retain as comparison and maintain the measured deterministic retrieval path |
| Contextual LLM with structured output | Provider schema support reviewed; no configured OpenAI, Anthropic, Google or AI Gateway credentials; no request or cost measurement | Blocked for comparative measurement |
| Deterministic normalization, contextual interpreter, catalogue search and validator | Local operation-based interpreter measured at 177/320; no model-based variant run | Keep the measured local operation changes; compare the remote interpreter only in a controlled evaluation |

A provider experiment should receive a redacted request and a small, constrained schema of source spans, mentions, quantities, conditions and references to earlier mentions. Validate results before retrieval and apply any edit only through the operation executor. There is no reason to transmit the catalogue on every call. Compare end-to-end accuracy, timeouts, fallbacks, output-token use and cost on the same corrected development set before choosing a provider. Cost is currently unmeasured. [OpenAI structured output capability](https://platform.openai.com/overview?lang=fr)

## Comparable local results

Replayed the development set in-process on the same catalogue. The prior UI results were also rescored with the canonical oracle. The Phase 2 browser evidence is a targeted workflow check, not a second full browser sweep.

| Metric | Baseline | Phase 2 |
|---|---:|---:|
| Development full pass | 175/320 | 177/320 |
| Darija / Mixed / French / Advanced | 64 / 42 / 53 / 16 | 64 / 42 / 53 / 18 |
| Expected SKU in candidate results | 267/318 | 267/318 |
| Expected SKU and quantity extracted | 258/318 | 260/318 |
| Full pass on correction subset | 9/17 | 10/17 |
| Ambiguity detected | 26/37 | 26/37 |
| Wrong selected quantity, plain comparable cases | 2/218 | 0/218 |
| Unexpected selected SKU, plain comparable cases | 0/218 | 0/218 |
| Eligible informational intent marked | 6/13 | 6/13 |
| In-process interpretation median / P95 | 3.38 / 10.40 ms | 2.78 / 8.22 ms |

The latency samples include interpretation and catalogue retrieval. No improvement is attributed to an isolated search timing change. Wrong-preselection counts apply to the comparable subset and are not an overall safety guarantee. There is no fresh blind score.

The 1-, 5-, 10-, 20-, 50- and 100-reference regression inputs use catalogue names and natural shorthand. All retained position IDs and requested totals. The known 20/50/100 orders retained 128/344/690 units; expected SKU recall was 19/20, 46/50 and 77/100 with the corrected textual oracle. Their single-run local processing times were approximately 67/199/420 ms. Unresolved rows remain in the bulk flow. Batch resumption and cross-request context are beyond the measured implementation.

## Evaluation protocol and release decision

1. Have a separate reviewer collect a fresh corpus with the established language strata. Keep the original utterances and approved oracles away from developers until the runtime, catalogue digest and benchmark rules have been frozen.
2. Deduplicate near-identical requests against existing cases. Have two reviewers annotate ambiguous variants, exact SKU/quantity, actionable versus informational intent, cancellation, and conditional state. Resolve disagreements against original catalogue evidence with a call-center reviewer.
3. Run the frozen implementation on fresh synthetic, human-reviewed customer-style, and approved anonymized customer samples as separate populations. Record input loss, wrong SKU and quantity selection, scope failures, latency and cost. Publish samples and grading rules only after evaluation.
4. Retain the release gate. Prioritize review of the 127 semantic-oracle rows and catalogue candidate recall, then compare structured provider-based interpretation with the local executor under controlled credentials.

The prototype remains local. No new independent data or model credentials were supplied, and no real order or integration was involved.
