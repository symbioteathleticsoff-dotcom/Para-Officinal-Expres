# Engine V2.5 source coverage and generalization

V1 remains live. V2.5 is a local, offline interpreter layered over V2.4. No production connections, catalogue or learning-store changes, audio, photos, or external model calls were involved. [Recoverable V2.4 checkpoint](../output/engine-v25/v24-checkpoint.tar.gz) · [Checkpoint checksums](../output/engine-v25/checkpoint.sha256) · [Candidate source fingerprints](../output/engine-v25/candidate.sha256)

## Recovered intentions and correction safety

The three missed necessary clarifications had a common structure. A product with a prefix count was followed by a connector and a product with an explicitly delimited suffix count. The base boundary detector expected a count immediately after the connector. It left the clauses merged, so product lookup lost the individual requests.

V2.5 rechecks unmatched merged rows for a single partition into two independently counted product clauses. It requires explicit count syntax and source spans on both sides, and catalogue evidence for at least one side. It preserves all candidates and review flags. If one separately counted product cannot be resolved, it keeps that source phrase and its quantity pending. Competing partitions retain the original unresolved text. Catalogue-backed single rows, shared-count lists, connectors inside names and ordinary greetings do not create extra references. This is a bounded reconciliation pass. It cannot prove coverage for arbitrary free text, especially when a count or both catalogue anchors are missing.

An operation-signal layer recognizes more French, Darija, Arabizi and Arabic-script expressions of correction, substitution, cancellation, increase, decrease and negation. A plausible unsupported correction enters V2.4’s existing pending transaction, preserving the prior draft and blocking confirmation until an explicit retry or withdrawal. A separately count-qualified addition can proceed with its source spans, without treating an affirmative “je rajoute” as an unresolved quantity edit. The rule is intentionally lexical and cannot recognize every dialectal correction. Neither resolver nor confirmation policy was loosened.

The three named comparative clarification failures now preserve both products and counts, request clarification on the ambiguous product, and pass under the existing strict scorer. Test cases also cover connectors within exact catalogue names, a missing catalogue product with an explicit count, greeting and informational filler, an addition, a contradictory edit and multiple possible correction targets.

## Independent evaluation and learning

The candidate was fingerprinted before synthetic transfer evaluation. The transfer input and answer files are sealed separately. The same report includes comparative regressions and separately authored synthetic results, which carry no employee verification. The synthetic set was locally authored, so it is not a blind employee sample. Authentic orders have not been supplied.

The custodian can use `PYTHONPATH=.:tests python3 -B tests/coverage_blind.py predict INPUTS SHA256 PREDICTIONS` on an input-only file, then `score INPUTS SHA256 PREDICTIONS LABELS LABEL_SHA256` in an independently controlled label workspace under the same command. Authentic scoring requires 50 employee-provenance records. Provenance metadata supports review and does not certify employee independence. Assisted scoring can use the sequential harness with independently written response scripts when they are available.

The separate local synthetic workflows run against the existing simulated confirmation adapter in a temporary database. The positive final carts are checked against persisted exact SKU and quantity snapshots. A case with an absent catalogue product expects confirmation to be blocked. All four unsupported correction probes blocked confirmation before retry or withdrawal. The candidate produced zero wrong automatic selections in these initial synthetic requests and no observed stale correction quantity reached final confirmation in the scripted tests.

Use `PYTHONPATH=.:tests python3 -B tests/coverage_learning_candidates.py` to regenerate the 20 exact-label historical failures for the authorized future teacher run. The teacher packet separates unresolved wording from the SKU/count oracle and approval record. [Learning experiment and cost limits](ENGINE_V25_TEACHER_EXPERIMENT.md) · [Teacher requests](../output/engine-v25/teacher-requests.jsonl) · [Private verification packet](../output/engine-v25/teacher-private-review.jsonl)

## Comparative results

| Frozen metric | V2.4 | V2.5 |
|---|---:|---:|
| Strict complete order | 452/500 | 475/500 |
| Ordinary French | 93/100 | 98/100 |
| Ordinary Darija | 93/100 | 97/100 |
| Mixed French–Darija | 92/100 | 97/100 |
| Complex | 89/100 | 94/100 |
| Difficult | 85/100 | 89/100 |
| Long orders | 35/45 | 35/45 |
| Long-order mentions and quantities | 2,000/2,000 | 2,000/2,000 |
| Unaligned expected intentions | 47 | 0 |
| Correct quantities | 3,304/3,355 | 3,354/3,355 |
| Automatic selection coverage | 3,218/3,355 | 3,264/3,355 |
| Observed automatic selection precision | 100% | 100% |
| Wrong automatic selection cases | 0 | 0 |
| Necessary clarifications | 63/66 | 66/66 |
| Unnecessary clarifications | 27 | 25 |
| Historical development | 123/320 | 123/320 |
| Older held-out | 10/80 | 10/80 |

The comparison used the frozen V1 projection from the prior paired run and live offline replays of V2.4 and V2.5. No original evaluation definition was changed. A late explicit-addition safeguard has no eligible command starts in the frozen suites. Its behavior is covered separately by regression tests.

V1’s historical advantage persists at 190/320 and 16/80. Of the 67 V1-only development cases, 44 miss an expected SKU, 14 have a quantity error on a retrieved SKU, nine produce too few rows, and two have compound directives. These tags overlap. None of these 67 or the six older V1-only cases passed in V2.5. The paired analysis distinguishes missing expected candidates, attached and postposed count syntax, unsupported request leads, plural and contextual edits, pack syntax and compound directives. Missing expected SKUs can originate from token boundaries and aliases as well as retrieval. Exact SKU and quantity fixtures verify the eventual order projection but often lack source-span or intent annotations, so they do not establish a single root cause. V2.5 safely reused explicit count-based list decomposition without bringing V1’s automatic selections into the lattice. This corrected the mixed count customer cases while failing to recover the historical structural gap. The 20 teaching cases prioritize the reusable expressions and operations still failing locally. [Paired historical audit](../output/engine-v25/historical-gaps.jsonl) · [Reference-level audit](../output/engine-v25/remaining-failures.jsonl)

## New synthetic transfer and assisted outcomes

| Measure | V2.4 | V2.5 |
|---|---:|---:|
| First-pass strict | 5/10 | 10/10 |
| Unaligned expected intentions | 8 | 0 |
| Necessary clarification detected | 0/2 | 2/2 |
| Wrong automatic selections | 0 | 0 |
| Assisted scenario success | 2/10 | 10/10 |

The V2.5 assisted result comprises nine confirmed exact simulated orders and one correctly blocked unknown-product case. The four unsupported correction tests required an explicit retry or withdrawal, and the ambiguous catalogue product required one manual choice. Five manual interventions were used in total. A block from an extra unresolved row in V2.4 could prevent confirmation but did not allow the correction-specific recovery path. These are focused local synthetic scenarios, and their high score is not evidence of broad customer coverage. [Synthetic replay](../output/engine-v25/transfer-results.jsonl) · [Separate custodian score](../output/engine-v25/blind-synthetic-score.json)

**Pilot decision:** Keep V2.5 offline and V1 live. The 95% comparative milestone and recovered clarification coverage warrant proceeding to an internally supervised simulated evaluation with independently verified requests. A customer-facing pilot should wait for authentic first-pass and assisted evidence, broader operation safety evaluation and results on the historical gap.

Verification used the supplied local catalogue import, 118 Python regression tests, the catalogue benchmark and JavaScript syntax checks. The teacher packet is prepared for a separately authorized run, with no calls made or knowledge activated.
