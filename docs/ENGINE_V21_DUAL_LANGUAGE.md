# Engine V2.1 dual-language evaluation

V1 remains live. The offline prototype compares the original V1 and lattice projections using the request and catalogue evidence. No benchmark answers enter runtime routing. The two frozen fixture hashes and original lattice source hash match the previous phase.

## Paired complementarity

| Suite | Both correct | V1 only | Lattice only | Both fail | Whole-order oracle union |
|---|---:|---:|---:|---:|---:|
| Historical development | 120 | 70 | 0 | 130 | 190/320 |
| Older held-out | 10 | 6 | 0 | 64 | 16/80 |
| Annotated transfer | 6 | 0 | 2 | 4 | 8/12 |
| Customer-style regression | 232 | 1 | 83 | 184 | 316/500 |

The oracle chooses a whole engine with knowledge of the answer. Its score bounds perfect whole-engine routing on those frozen outputs. An independently verified hybrid could produce a correct result where both original complete projections fail. That opportunity was not demonstrated here. On the 500 cases, choosing perfectly would add just one pass above the lattice. On the older suites it would select V1 on every strict pass unique to one engine. The complementarity is mainly across request distributions.

| Suite | Agreed on same incorrect full projection | Same nonempty preselection, both orders failed | Different correct ambiguity projections | Different automatic SKU sets | Same automatic SKU, different count |
|---|---:|---:|---:|---:|---:|
| Historical development | 26 | 13 | 0 | 74 | 6 |
| Older held-out | 29 | 17 | 0 | 11 | 1 |
| Transfer | 1 | 1 | 0 | 5 | 0 |
| Customer-style regression | 66 | 106 | 15 | 104 | 26 |

Full agreement compares normalized product query, candidate set, quantity and review status. Agreement on nonempty preselection can mean correct selected rows with errors elsewhere in the order. A different automatic SKU set includes cases where one engine abstains. For 73 customer-style cases both had nonempty sets and the sets differed. For uniquely aligned equal-normalized product queries, 22 customer-style requests contained different bound counts and none had disjoint nonempty candidate sets. These categories overlap. The 15 correct ambiguity variants both passed the frozen rubric despite different projections. See [case-level comparisons](../output/engine-v21/paired-cases.jsonl).

## Runtime experiments

The whole-order router requires independently recoverable original product and count spans, exact explicit catalogue constraints, source coverage, and no loss or conflict with V1 selections. Contextual, negative and shared or uncertain quantity expressions use V1. The intention router accepts a replacement only on a unique product-query alignment, supported count and preserved constraints. It never overrides a V1 pending or ambiguous result. The coverage arm lets lattice retain unresolved rows if the source remains covered and no V1 preselection disappears. The arms use catalogue facts and source spans. They do not read the benchmark, active learning DB, customer history, or image data. Integrating approved alias and visual evidence in a span graph remains an open controlled experiment.

| Arm | Development | Older held-out | Transfer | Customer-style | Customer-style cases with wrong preselection |
|---|---:|---:|---:|---:|---:|
| V1 | 190/320 | 16/80 | 6/12 | 233/500 | 28 |
| Lattice | 120/320 | 10/80 | 8/12 | 315/500 | 0 |
| Whole-order routing, both parsers run directly | 190/320 | 16/80 | 8/12 | 276/500 | 28 |
| Intention reconciliation, paired replay | 190/320 | 16/80 | 6/12 | 233/500 | 28 |
| Coverage-preserving route, paired replay | 187/320 | 15/80 | 8/12 | 278/500 | 28 |

Direct whole-order runtime measured 37.8 ms P50 and 277.3 ms P95 on the 500 requests. The intention gate admitted no safe row replacement on these test suites. An overly permissive coverage rule gained two current cases over whole-order routing but lost four historical or older held-out passes. Because V1 fallback retains V1 wrong selections, neither route qualifies for release. See [direct runtime results](../output/engine-v21/direct-runtime.json) and [paired replay summaries](../output/engine-v21/comparison.json).

### Coverage and clarification

| Arm | Automatic rows / 3,355 intended references | Required clarifications detected / 66 | Clear references held / 3,289 |
|---|---:|---:|---:|
| V1 | 2,775 | 49 | 390 |
| Whole-order routing | 2,819 | 49 | 371 |
| Coverage-preserving routing | 2,839 | 50 | 371 |
| Lattice | 2,892 | 63 | 351 |
| Darija and dimension arm | 2,944 | 63 | 301 |

Automatic row counts can include extra rows. The frozen scorer reports wrong automatic cases separately. Applying stricter gates to the original lattice output retained 2,800 source-grounded rows or 2,741 rows also selected by V1. All retained pairs matched the synthetic oracle, and the full lattice set of 2,892 pairs already matched it too. These stricter gates lowered coverage without improving measured safety on this particular set. They do not establish a calibrated confidence threshold.

## Historical capability losses

The audit covers all 77 V1-only strict passes across the four suites. Overlapping indicators include a different product description or alias (44), a different active mention count (37), Darija or Arabic wording (34), an ambiguity or review gate (21), correction wording (8), repeat or increment wording (7), ellipsis or contextual reference (6), and negation or conditional wording (4). Five cases remained unisolated under these indicators. These are observable differences, not causal labels. The deterministic replay records no activated private or approved learning rule, so it cannot establish loss of learned knowledge. Keeping the full V1 interpretation for unsupported context recovered all 76 V1-only historical and older held-out passes at the routed architecture level. See [every V1-only case](../output/engine-v21/historical-capability-losses.jsonl).

## Long orders and Darija

All 44 failing long orders and all 34 incorrect bindings were recorded with source text, spans, displayed candidates and V1 evidence. Counts are cases with each overlapping blocker.

| Failure signal | Orders affected | Optimistic recoveries if this were the only blocker on each failed row |
|---|---:|---:|
| Catalogue returned multiple candidates | 42 | 17 |
| Unique exact catalogue title within the shortlist | 40 | 15 |
| Multiple candidates with no proven exact-title distinction | 5 | 1 |
| Correct singleton still held | 12 | 1 |
| Candidate absent even in the expanded lookup | 22 | 0 |
| Expected candidate below the first displayed rank | 1 | 1 |
| Incorrect quantity | 21 | 0 |

The last column is a diagnostic intervention, not authorization to promote a candidate. Exact title matches can coexist with distinct promotions or variants. The audit did not find a source-constraint conflict or an expected SKU below the display cutoff among the expanded missing-candidate lookups. Constraint extraction uses the existing typed facts, which cannot prove that a variant is correct wherever metadata is absent. See [all long-order case records](../output/engine-v21/long-order-failures.jsonl).

The 34 incorrect quantities were 17 occurrences of `temnya`, 15 of `3echra`, and two leading quantities competing with dimensions in a catalogue title. The experimental Darija arm normalizes the two count forms only when the resulting quantity token matches the exact source interval. The terminal-dimensions hypothesis binds the explicit prefix only when the product still contains the complete dimensions and exactly matches a sole catalogue title. The named-set arm supports a uniquely identified earlier line with expressions such as `khli fih jouj` and `خلي فيه ثلاثة`. It leaves competing targets open.

On the comparative regression set this arm improved 315 to **329/500**, ordinary Darija 58 to **63/100**, and mixed language 64 to **68/100**. Long-order quantity binding reached **2,000/2,000** with 1,999 recalled candidates and **1/45 strict**. Zero wrong automatic cases were observed. On nine separately authored Darija and dimension development controls, V1 passed 2/9, original lattice 3/9 and the enhanced arm 7/9. The case-level controls distinguish explicit count, loanword, named edit, Arabic script, ellipsis and substitution. These are synthetic development controls. See [34 quantity diagnoses](../output/engine-v21/long-quantity-bindings.jsonl), [Darija controls](../output/engine-v21/darija-controls.json), and [regression results](../output/engine-v21/darija-summary.json).

## Blind evaluation and next architecture

The existing benchmark is a comparative regression suite. No authentic anonymized orders or independently reviewed answers were supplied, so a fresh blind score and final assisted accuracy are unavailable. Use the [blind evaluation protocol](ENGINE_V21_BLIND_EVALUATION.md) to seal an independent employee set and keep interpretation scoring separate from assisted outcomes. The separately authored controls above measure specific language constructions and have no customer authenticity claim.

Keep V1 live. Use the enriched lattice as the main short-order and large-list research engine. The key unresolved problem is exact product eligibility under competing catalogue variants, particularly when one clear quantity line still needs review. Continue with source-backed count alternatives and correction targets in a single constrained graph. Use the V1 comparison for diagnosis and measure any fallback safety before adoption. A safe router needs to preserve an explicit conflict for review when the engines disagree on a consequential count or SKU. Current routes retain V1's choices on those disagreements. The customer-style 400/500 target and historical 224/320 target remain unmet.

A later targeted provider experiment is justified only on adjudicated Darija ellipsis and correction scope, which remained unresolved after local count improvements. Ask for spans, typed counts and prior-target IDs or abstention. Compare the same sealed requests with local-only results and independently adjudicate deltas. A provider proposal cannot select a SKU or commit an order. Keep paid access disabled and require separate approval and verified evidence before any reusable rule is activated.

The complete local suite passed 96 Python tests, the catalogue benchmark, JavaScript syntax and diff checks. No runtime or production code imports the experiments. No external AI, photo acquisition or UI changes were made. Orders remain simulated.
