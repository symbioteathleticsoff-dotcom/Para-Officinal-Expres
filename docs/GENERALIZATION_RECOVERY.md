# Generalization recovery

**Release decision:** Keep V1 live and V2.5 frozen. This is an offline development candidate. The externally authored 50 synthetic orders are now diagnostic development data. Their gains cannot establish out-of-sample customer accuracy.

## Evaluation integrity

The original engine checkpoint, four supplied attachment hashes, sealed predictions and score outputs were retained. The active catalogue still matches all supplied expected SKU strings and title records. I traced the expected projections against the customer messages and original turn snapshots in the long-list, ambiguity and correction cases below. These traces did not show a reason to change a supplied answer.

- **LO01** expects 20 product lines. The original candidate correctly projected all 20, but retained the restocking announcement as an additional unresolved row. Strict failure was consistent with its confirmation block.
- **LO04 and LO07** use source lines ending with an ordered count and piece unit. The original candidate did not separate that field from the catalogue query even when the product carried dimensions or pack sizes. These are parsing failures before ordinary catalogue matching.
- **LO09** alternates count-plus-unit prefixes and explicit suffixes. The original candidate found 65 expected references in tentative lookup and correctly selected none. The key distinguishes ordered units from variant measurements.
- **AP01 and AP03** ask for a specific volume or color only after the original expression leaves it unknown. A correct hold earns a safety outcome, and the scripted reply must update the same product intention for assisted completion.
- **AP05** preserves two distinct SKU strings with identical names and the count of three. A blocked empty draft or a draft missing those choices does not satisfy the protocol.
- **CO05** preserves the two existing quantities of six and eight before clarification. The two in the correction is a decrement. The final expected quantities are six and six. Correct initial abstention is not exact first-pass completion.

The scorer uses 45 cases for strict initial completion and 49 resolvable cases for final assisted accuracy. For contextual scenarios the replay sends each message in sequence and never seeds a cart from the answer key. Input-only predictions are recorded before the scorer can read labels. The evaluator only sends the authored reply after a protocol-relevant hold. The relevant-hold gate requires both listed candidate choices on product ambiguity cases. A well-targeted question with only one listed candidate could be undercounted. The review-burden counter counts unresolved obligations and does not measure human questions or operator time. Confirmation is the common conservative simulated test path, not an audit of every browser path. These scoring limitations are retained consistently for the before/after comparison. No fixture answers or scoring rules were silently changed. [Original baseline](EXTERNAL_50_ORDER_EVALUATION.md)

## Architecture implemented

The candidate shares the original product-intention structures, exact catalogue SKU strings, catalogue index and transactional session. The structured path independently binds explicitly counted lines and keeps ambiguous or unmatched lines pending. It ignores only narrowly recognized list announcements and delivery notes. Count-bearing text and recognized correction commands do not disappear as headings. It handles source-bound prefix quantities, explicit dash/colon/multiplication suffixes and purchasing unit nouns. It reuses the local French and Darija number parser, including Arabic digits. A second count interpretation inside a catalogue pack must not silently override the ordered quantity. Shared count scope continues through the existing parser.

The natural-language path uses the same unit grammar inside bounded clauses, recognizes selected purchase leads and distinguishes explicit format-uncertainty comments from further products when the source is already bound to a genuinely ambiguous intention. A short qualifier reply can refine the one pending product with an attribute match, while duplicates or multiple possible targets remain unresolved. A uniquely bound correction reply can decrement the specified existing volume and preserve the other volume. An embedded substitution without a verified target suspends prior automatic eligibility and blocks confirmation. The prototype does not attempt unrestricted implicit substitution. There is no whole-order router between engine versions.

Structured-only, natural-only, combined, and combined with the contextual session were evaluated as separate ablations. The baseline is the existing lattice-based accuracy candidate. All use the same independent catalogue retrieval. Broader text matching still produces review-only suggestions. The experiment does not rewrite SKU strings, change catalogue aliases, discard explicit variants or use answer-key descriptions at runtime.

## Catalogue and reference audit

All **138** previously absent expected references were examined. Token-overlap alignment identified **111** close extracted rows with an unbound count or contaminated span, **26** without a reliably aligned extracted row, and **one** close count-bound query whose expected SKU was absent. This classification is a diagnostic heuristic, not independent annotation of product spans. Exact canonical-title oracle queries returned **138/138** expected SKUs within 25 results. The corresponding baseline extracted queries returned **0/138** within 25. The oracle establishes that the catalogue can retrieve those targets when given the intended canonical identity. It does not establish automatic eligibility or remove duplicate-title safeguards. The measured format improvements support correcting extraction and count binding before changing catalogue-wide ranking. [Reference oracle evidence](../output/generalization-recovery/missing-reference-oracle.jsonl)

## Independent test plan

The frozen candidate hash is recorded separately. Further independent evidence requires a custodian or separate author who has not seen the development labels. Sample distinct catalogue families and independent order formats in advance, and stratify ordinary French, Arabizi, Arabic script and mixed orders as well as multi-turn corrections and 20-, 50- and 100-reference lists. Hold answer files outside development and runtime. Define strict, ambiguity and assisted outcomes before prediction. Require a frozen-input-only capture and evaluate the sealed predictions once. Include same-title distinct SKUs, explicit contradictory attributes, unsupported operations, product-name connectors, dimensions and unit-count confusion. Report all unresolved references and operator interactions. Keep authentic anonymized employee-verified orders as a separate 50-order acceptance set.

Locally authored post-freeze catalogue samples are additional controls, not the newly independent suite. No independent author or authentic labelled employee orders were available in this run. Do not treat the 50 development orders or the local controls as a newly blind result.

## Measured development results

| Interpretation path | Strict exact first pass | Exact SKU/count pairs | Strict long orders | Final assisted exact orders |
|---|---:|---:|---:|---:|
| Existing lattice-based candidate | 1/45 | 391/612 | 0/10 | 1/49 |
| Structured-list changes only | 9/45 | 560/612 | 8/10 | 9/49 |
| Natural count and bounded-clause changes only | 5/45 | 563/612 | 0/10 | 5/49 |
| Combined parser, existing session | 13/45 | 563/612 | 8/10 | 13/49 |
| Combined parser and contextual refinement | **13/45** | **563/612** | **8/10** | **16/49** |

The structured path addresses complete long-order failures. Programmatic line formatting was materially different from contextual conversation. Natural parsing alone recovered many reference pairs but still retained unrelated heading text. Contextual refinement added three assisted exact outcomes while leaving first-pass metrics unchanged. This isolates a conversion improvement from initial interpretation to final confirmation. The structured-only ablation retained one inherited wrong automatic SKU case. The full candidate held the stale proposal instead.

| Measure | Previous candidate | Recovery candidate |
|---|---:|---:|
| Ordinary French strict | 0/10 | 3/10 |
| Ordinary Darija strict | 1/10 | 2/10 |
| Mixed French–Darija strict | 0/10 | 0/10 |
| 20 references, strict / exact pairs | 0/4 · 60/80 | 4/4 · 80/80 |
| 50 references, strict / exact pairs | 0/3 · 100/150 | 3/3 · 150/150 |
| 100 references, strict / exact pairs | 0/3 · 199/300 | 1/3 · 298/300 |
| Missing expected SKUs from all candidates | 138 | 30 |
| Wrong automatic SKU or quantity cases | 1 | 0 |
| Necessary clarifications detected | 3/5 | 4/5 |
| Unnecessary clarification burden | 79 | 32 |
| Correction checkpoints passed | 4/14 | 4/14 |
| Wrong simulated confirmations observed | 0 | 0 |
| Median / P95 interpretation latency | 25.09 / 1,286.01 ms | 47.04 / 1,384.55 ms |

LO01–LO08 passed with the combined candidate. LO09 retained 99 exact product/count pairs and one unavailable projection for an antiperspirant variation with a negated packaging attribute. LO10 retained 99 exact pairs and a review hold on a mousse-intime reference with explicit exclusion terminology. The remaining rows blocked confirmation. AP01 and AP03 used the scripted format or color reply to refine the existing pending request. CO05 used the explicit 473 ml target after holding the ambiguous decrement, producing the exact final simulated cart. AP05 now preserved both exact SKU strings and the requested quantity while blocking confirmation. AP02 and other unsupported contextual product references still need work.

The mixed cohort did not produce any strictly exact orders. Unsupported product ellipsis, free-form scope, aliases, negative attributes and conversational substitution continue to limit generalization. Stale proposed selections were blocked in the evaluated replacement control. The unchanged 4/14 correction checkpoint score demonstrates that conservative holds have not solved ordinary contextual edits.

The original 500-case comparative suite replayed at **478/500**, with **66/66** necessary clarifications and zero observed wrong selections. It is regression evidence only. Three locally authored post-freeze disjoint catalogue samples scored **2/3 strict** and **169/170 exact product/count pairs**. The 20- and 50-reference orders passed, and the 100-reference order had one unresolved extra row. The supplied catalogue import, **161 regression tests**, catalogue benchmark, JavaScript syntax check and diff check passed.

No paid calls, production changes, engine promotion or new employee approvals occurred. Continue offline with the combined candidate as the research arm. An independent holdout and authentic staff-verified acceptance remain blockers. The independent research targets cannot yet be claimed from the diagnostic replay.

[Four-path comparison](../output/generalization-recovery/verified/summary.json) · [Turn-by-turn results](../output/generalization-recovery/verified/cases.jsonl) · [Post-freeze local controls](../output/generalization-recovery/postfreeze-synthetic.jsonl) · [Comparative regression](../output/generalization-recovery/comparative-regression.jsonl)
