# External 50-order evaluation

**Result.** None of the three engines is ready to replace the live engine on this evidence. V1 completed two orders exactly, and frozen V2.5 and the offline accuracy candidate each completed one. No engine completed a long order exactly. These are **externally authored synthetic cases**, with zero authentic or employee-verified orders.

## Frozen protocol

The source checkpoint and input fingerprints were taken before interpretation. All 612 expected resolved references, ambiguity candidate SKU strings, catalogue titles and intermediate identity references matched the frozen active catalogue. There were no catalogue-drift exclusions. The ten long orders contain 530 references. The answer key was held outside the prediction path. The input-only run passed only message text into each isolated session, in the supplied sequence, and sealed the resulting turn snapshots. The scorer subsequently verified a replay against those snapshots before supplying any scripted assistance.

For V1 this was the workstation's conversational turn service with approved-learning and external provider effects disabled. The two offline arms used their existing transactional conversation adapter. Eligible singletons were measured as automatic projections before explicit review. Simulation staged only those eligible rows, refused unresolved requests in all arms, and used the existing simulated confirmation adapter for eligible final snapshots. This common conservative rule did not exercise V1's optional action for carrying unrelated pending items forward. A safe block is therefore an observation of this test path, not proof that every separate workstation action is safe.

The strict denominator contains 45 orders fully resolvable on the original turns. The four outcomes that require scripted clarification and AP05 are tracked separately. Final assisted accuracy uses 49 resolvable orders, including four with scripts. The evaluator sent a script only when the engine preserved the relevant candidate alternatives or a bound pending correction. No SKU, expected quantity, label or replacement hint entered the engine. Necessary clarification detections are case-specific protocol matches. The unnecessary clarification metric is a review-burden proxy based on unmatched candidate/clarification holds or explicit V1 questions, not a count of human conversation turns.

[Checkpoint and attachment digests](../output/external-50/fingerprints.sha256) · [Catalogue validation](../output/external-50/catalogue-validation.json) · [Input-only prediction checksum](../output/external-50/predictions.sha256)

## Comparison

| Measure | V1 | V2.5 | Accuracy candidate |
|---|---:|---:|---:|
| Strict complete order | 2/45 | 1/45 | 1/45 |
| Exact final-target SKU and quantity on first pass | 395/612 | 389/612 | 391/612 |
| Final-target SKU selected on first pass | 398/612 | 389/612 | 391/612 |
| Exact quantities among selected expected SKUs | 395/398 | 389/389 | 391/391 |
| Missing expected SKUs from all candidates | 146 | 209 | 138 |
| Expected SKUs still unselected | 214 | 223 | 221 |
| Necessary clarification detected | 2/5 | 3/5 | 3/5 |
| Unnecessary clarification burden | 139 | 28 | 79 |
| Cases with wrong automatic selection or quantity | 3 | 1 | 1 |
| Wrong automatic SKUs | 2 | 1 | 1 |
| Wrong automatic quantities at the safe pre-assist state | 2 | 0 | 0 |
| Correction checkpoints passed | 2/14 | 4/14 | 4/14 |
| Correction scenarios with all checkpoint expectations satisfied | 0/5 | 1/5 | 1/5 |
| Final assisted accuracy | 2/49 | 1/49 | 1/49 |
| Relevant scripted replies sent | 2 | 3 | 3 |
| Wrong simulated confirmations observed | 0 | 0 | 0 |
| Processing latency per original order, median / P95 | 12.84 / 887.66 ms | 26.92 / 803.80 ms | 25.09 / 1,286.01 ms |

Reference accuracy compares against the full final target dataset including later clarifications. It must not be used to classify correct abstentions as wrong selections. In CO05 the original 8 units of 473 ml are correct before the clarification, so retaining them pending is excluded from the wrong-quantity count. The two reported correction checkpoint successes in CO05 for the offline arms include a correct safety block. Neither arm completed that correction after assistance. Runtime latency sums original message interpretation times in order and excludes human response time, scoring and database confirmation.

| Strict first-pass cohort | V1 | V2.5 | Accuracy candidate |
|---|---:|---:|---:|
| Ordinary French | 0/10 | 0/10 | 0/10 |
| Ordinary Darija | 2/10 | 1/10 | 1/10 |
| Mixed French and Darija | 0/10 | 0/10 | 0/10 |
| 20 references | 0/4 | 0/4 | 0/4 |
| 50 references | 0/3 | 0/3 | 0/3 |
| 100 references | 0/3 | 0/3 | 0/3 |
| All French language tags, exact-eligible orders | 0/16 | 0/16 | 0/16 |
| All Darija language tags, exact-eligible orders | 2/14 | 1/14 | 1/14 |
| All mixed language tags, exact-eligible orders | 0/15 | 0/15 | 0/15 |

All arms passed DA07. V1 additionally passed DA10. No permitted scripted reply recovered an additional exact order. On AP05 all three arms blocked confirmation, but none preserved both identical-title SKUs and the quantity, so none earned a complete protocol safety success. On CO05 the two offline arms preserved both original SKU/count pairs and held the unbound decrement. V1 missed the 236 ml reference on the first turn and did not establish a relevant correction hold.

## Long orders and failure explanations

| Order | References | V1 exact pairs | V2.5 exact pairs | Candidate exact pairs | Principal candidate failure |
|---|---:|---:|---:|---:|---|
| LO01 | 20 | 19 | 20 | 20 | Introductory heading became an unresolved request. |
| LO02 | 20 | 18 | 20 | 20 | Darija restocking heading became an unresolved request. |
| LO03 | 20 | 18 | 20 | 20 | Order description became an unresolved request. |
| LO04 | 20 | 0 | 0 | 0 | Terminal dash and piece-unit format did not bind counts or product names. |
| LO05 | 50 | 44 | 50 | 50 | Introductory quantity instructions became an unresolved request. |
| LO06 | 50 | 46 | 49 | 50 | Candidate recovered the remaining product, but intro text still prevented confirmation. |
| LO07 | 50 | 0 | 0 | 0 | Terminal dash and piece-unit format did not bind counts or product names. |
| LO08 | 100 | 88 | 100 | 100 | Introductory instruction became an unresolved request. |
| LO09 | 100 | 42 | 0 | 0 | Counts marked with unit nouns did not bind. The candidate retrieved 65 expected SKUs for review but selected none. |
| LO10 | 100 | 90 | 99 | 99 | Heading and one product reference remained unresolved. |

The candidate's broader lookup improved recall by 71 references over V2.5, mainly in long-order formatting failures. It gained only two exact SKU/quantity pairs and no additional exact orders, while increasing review burden. The main transfer risks are instruction framing, quantity syntax with unit nouns, product names embedded in everyday sentences, and contextual correction. They materially differ from the earlier frozen comparative suite. Treat these findings as baseline evidence. Keep this supplied suite out of runtime rules and collect new externally authored or authentic cases for future generalization claims.

The detailed report covers **every order and all three engines**, with expected and observed projections, missing or unresolved SKUs, wrong selections, pending text, turn checkpoints, assistance and simulated outcome. [Case-by-case explanations](../output/external-50/case-diagnostics.md) · [Machine-readable results](../output/external-50/case-results.jsonl) · [Full grouped metrics](../output/external-50/summary.json)

The supplied catalogue import, 147 regressions, catalogue benchmark, JavaScript syntax and diff checks passed. No engine was modified for the evaluation, no paid calls were made, and V1 remains live.
