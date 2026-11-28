# Engine V2 language architecture experiment

## What was frozen

The live engine remains V1, including the pre-existing same-product repeat fix that brought historical development accuracy to 190/320. The source checkpoint is [frozen-v1.tar.gz](../output/engine-v2/frozen-v1.tar.gz). SHA-256 is `107f422667888e0058be211b3042fa717b6d47d60c1449c85bc749370589691f`. The supplied export still has 16,159 active SKUs. The two frozen datasets, scorers, production dependencies, order storage, approved learning and visual assets were preserved. The experimental module is imported only by tests and the offline evaluator.

## Competing designs

- **Line-first.** Treat each physical line or semicolon block as a source unit, then split on supported punctuation and typed count connectors. Choose between a leading count, explicit trailing count, weak trailing count, shared quantity and no-count interpretation. Keep exact source offsets for the product and count. The actual catalogue supplies candidate evidence, while the grammar owns count roles and operation scope.
- **Lattice.** Use the same lexical primitives and candidate validation, but search competing boundary partitions in a bounded acyclic graph. Each edge covers a continuous source span and scores candidate availability and count plausibility. Keep two paths per boundary and withhold rows when competing paths differ by less than the margin. The graph compares segmentations. Each edge selects its strongest local count interpretation, so it does not yet jointly decode competing edit and quantity bindings end to end.
- **Local supervised alternative.** Segmental CRFs support span-level features, and span classifiers can score product-to-quantity relationships. A credible local comparison needs independently annotated spans and negative links, especially for Darija and corrections. This cycle did not train an estimator on synthetic oracle answers. [Segmental CRF research](https://proceedings.neurips.cc/paper_files/paper/2004/hash/eb06b9db06012a7a4179b8f3cb5384d3-Abstract.html) · [Span-based relationship extraction](https://arxiv.org/abs/1909.07755)

The experiments reuse catalogue titles, exact SKUs, the authoritative quantity lexicon and numeric-attribute recognition. They do not call V1 parsing or wrap its fragments. Explicit SKU syntax is confined to a standalone line. Uncertain quantities, negative constraints, duplicate titles, ambiguous variants and unresolved operations stay under review. Unknown products stay represented. A named correction must match exactly one prior product query. An unnamed correction requires exactly one prior product intention. Repeats remain visible and are not silently merged. The decoders do not create a cart or order.

The final trial was frozen before the evaluation on 500 customer-style cases and 80 older held-out cases. Historical development used the unchanged strict scorer and the previous answer definitions. Transfer probes were separately authored with original source offsets, fresh quantities and public catalogue names. The 500-case and transfer results are synthetic and carry no employee-verified final outcomes.

## Development and older holdout

| Test | V1 | Line-first | Lattice |
|---|---:|---:|---:|
| Strict historical development | 190/320 | 118/320 | 120/320 |
| Development candidate recall | 283/318 | 207/318 | 207/318 |
| Development correct quantities with candidate | 280 | 181 | 182 |
| Strict older held-out | 16/80 | 9/80 | 10/80 |
| Older held-out candidate recall | 213 | 180 | 180 |
| Wrong automatic SKUs on plain development cases | 0 | 0 | 0 |

The initial experimental runs marked eight wrong automatic SKUs on plain development cases. Inspection identified shorthand packs interpreted as SKU codes and order corrections left outside their target scope. The final development gates brought that count to zero. The plain-case metric applies only to cases with an exact SKU oracle. It does not establish safety on mixed or structurally ambiguous requests.

## Annotated transfer controls

| Metric | V1 | Line-first | Lattice |
|---|---:|---:|---:|
| Complete orders | 6/12 | 8/12 | 8/12 |
| Aligned product mentions | 202/206 | 206/206 | 206/206 |
| Normalized product boundary agreement | 198/206 | 206/206 | 206/206 |
| Exact raw product boundaries | Not emitted | 206/206 | 206/206 |
| Exact raw quantity boundaries | Not emitted | 206/206 | 206/206 |
| Correct final quantity binding | 198/206 | 206/206 | 206/206 |
| Explicit numeric attributes preserved among aligned rows | 123/126 | 127/127 | 127/127 |
| Reviewed target and fresh quantity in annotated correction | Not comparable by source offset | 1/1 | 1/1 |
| Expected candidate recalled | 202/206 | 206/206 | 206/206 |
| Orders with a wrong automatic selection | 2 | 0 | 0 |

The four transfer orders of 20, 20, 50 and 100 references all remained incomplete in every arm. Both experimental decoders preserved all 190 requested references and quantities on those four controlled long lists. V1 recovered 188 candidates and 184 bound quantities. On the 100-reference list, the alternatives bound all 100 quantities, up from 96/100 in V1. The alternatives resolved 92 exact singletons, with the remaining references still requiring review. This isolates a useful long-list binding improvement while showing why it failed to produce a complete order.

See [per-request transfer results](../output/engine-v2/transfer-paired.jsonl) and [the independently authored offsets](../tests/fixtures/engine-v2-transfer.jsonl).

## Frozen customer-style evaluation

| Cohort | V1 strict | Line-first strict | Lattice strict |
|---|---:|---:|---:|
| All orders | 233/500 | 232/500 | 315/500 |
| Ordinary French | 53/100 | 50/100 | 71/100 |
| Ordinary Darija | 52/100 | 58/100 | 58/100 |
| Mixed French–Darija | 46/100 | 14/100 | 64/100 |
| Complex operations | 39/100 | 57/100 | 57/100 |
| Difficult or ambiguous | 43/100 | 53/100 | 65/100 |

The lattice gained 83 cases and lost one relative to V1. The line-first arm gained 79 and lost 80. These are paired comparisons on the same requests. None of the proposed French, Darija, mixed-language, single-reference, or historical targets was reached.

| Component | V1 | Line-first | Lattice |
|---|---:|---:|---:|
| Aligned product mentions | 3206 | 3306 | 3306 |
| Normalized expected product boundary | 3040 | 3245 | 3245 |
| Raw source offsets checked against the input | Not emitted | 3306 | 3306 |
| Correct quantity bound to aligned product | 3097 | 3229 | 3245 |
| Acceptable candidate recalled | 3111 | 3240 | 3240 |
| Exact singleton identification | 2795 | 2955 | 2955 |
| Correct SKU and quantity | 2766 | 2936 | 2952 |
| Extra active rows | 103 | 115 | 4 |
| Numeric attributes preserved / annotated on aligned rows | 2498/2526 | 2569/2569 | 2569/2569 |
| Required clarifications detected | 49 | 48 | 63 |
| Unnecessary holds on clear references | 390 | 351 | 351 |
| Cases with a wrong automatic selection | 28 | 15 | 0 |

There are 3,355 expected references, including 66 requiring clarification. Alignment uses the frozen scorer's one-to-one matching. Normalized boundary agreement is a proxy because the 500-case oracle records product wording and final quantity without independently verified raw offsets. The evaluator checks that experimental offsets reconstruct the emitted source and product. Exact source-boundary and correction-target accuracy come from the annotated transfer controls above.

Both experimental arms produced identical retrieved-candidate totals and normalized product-boundary counts. Most of the lattice advantage comes from evaluating alternate partitions around greetings and quantity ranges. It emitted four extra rows versus 115 for line-first and detected 63 rather than 48 required clarifications. Line-first recorded 15 wrong automatic SKU selections on difficult cases, and the lattice recorded zero wrong automatic selections on this benchmark. Neither result is a safety guarantee outside the fixture distributions.

| References | V1 complete | Line-first complete | Lattice complete | V1 → lattice quantity binding |
|---|---:|---:|---:|---:|
| 1 | 152/220 | 152/220 | 200/220 | 176 → 215 / 220 |
| 3 | 56/120 | 55/120 | 75/120 | 311 → 334 / 360 |
| 5 | 22/75 | 18/75 | 31/75 | 318 → 338 / 375 |
| 10 | 3/40 | 6/40 | 8/40 | 373 → 392 / 400 |
| 20 | 0/25 | 1/25 | 1/25 | 472 → 489 / 500 |
| 50 | 0/10 | 0/10 | 0/10 | 472 → 489 / 500 |
| 100 | 0/10 | 0/10 | 0/10 | 975 → 988 / 1000 |

For 20 or more references, the lattice kept all 2,000 product mentions aligned, retrieved 1,967 intended candidates, and bound 1,966 quantities correctly. Forty-four orders still failed. Every failed long order had at least one hold on a clear reference, and 22 had at least one missing candidate. The lattice added one strict pass, from 0/45 to 1/45. The 100-reference P50 was about 1.09 seconds with lattice versus 0.76 seconds with V1. Full-run warm P50/P95 was 22.5/232.9 ms for V1, 18.6/187.8 ms for line-first and 21.3/181.3 ms for lattice. These are local measurements with separate warm caches per arm. Host load varied, so timing differences are descriptive.

[Paired observations](../output/engine-v2/customer-paired.jsonl) · [component and subgroup metrics](../output/engine-v2/customer-summary.json) · [paired gains, losses and long-order failure counts](../output/engine-v2/paired-customer-deltas.json)

## Release decision and next architecture

Keep V1 live. The lattice is the stronger research architecture for short ordinary requests and as a line-based long-list front end, but it loses 70 strict development passes and six older held-out passes. The shared experimental grammar lacks coverage for established Darija and French operation scopes, product ellipsis, substitutions, constraints and conditional expressions. The final safety gates preserve uncertainty, which also lowers automatic completion. It would be unsafe to advance the line-first decoder on its own given its difficult-case errors.

Train and evaluate the next span-first version on a separate, independently adjudicated development set. Start with named corrections and elliptical format references. Carry multiple segmentation, count and edit-target hypotheses into one constrained projection, retain every unresolved span, and build a reconciliation report before any cart review. For long lists, preserve the line decomposition and add explicit tests for repeated products and corrections with order-wide scope. Keep both holdouts unchanged and compare again after a separately frozen development iteration.

All 90 Python tests passed, including five new controls for exact leading zeros, Arabic count offsets, volume and quantity separation, ambiguity, named edits, repeated and unresolved mentions, cancellation holds and informational requests. The catalogue benchmark, JavaScript syntax check and diff check passed. Live code, frozen scorers, catalogue identity and review safeguards were byte-checked against the checkpoint. All orders remain simulated.

## Targeted AI experiment design

Keep paid access disabled. If independently adjudicated examples become available, compare four separate, blinded tasks on the same examples. Segmentation predicts only source character ranges. Quantity binding links typed numeric spans to supplied product-span IDs. Moroccan expression interpretation returns a bounded gloss for an unfamiliar phrase. Correction targeting links a correction span to supplied mention IDs or abstains. Include product measurements, pack-size numbers, negatives and genuine ambiguity as controls.

Score span precision and recall, exact relation accuracy, overconfident errors and abstention separately. Compare the local line-first and lattice outputs, plus a no-assistance arm. Only the best isolated arm would proceed to a simulated end-to-end replay, using the same catalogue and safety validators. Keep customer identifiers and answers out of model input, and review outputs independently before accepting any reusable knowledge. No provider request or model training was run.
