# Engine V2.4 reliability and generalization

V1 remains live. V2.4 is an offline experiment over V2.3’s lattice and guarded resolution. The [recoverable V2.3 checkpoint](../output/engine-v24/v23-checkpoint.tar.gz) contains the source, migrations, frozen fixtures, prior comparative outputs and reports. The [SHA-256 manifest](../output/engine-v24/checkpoint.sha256) covers the checkpoint and the supplied catalogue export. To restore, extract into a clean directory, import the original SKU/Name export and run the V2.3 evaluation there. The checkpoint excludes databases, customer sessions, credentials and media.

## Transactional corrections

V2.3 parsed “Reviens à deux pour [product]” as an additional unresolved reference. It did not recognize the quantity correction or suspend the earlier selection. V2.4 recognizes supported set, increase, decrease and cancellation constructions, and stages edits before committing them. Exact named targets or one unambiguous active intention are required. V2.3’s validated substitutions still use source-backed product identity. Quantity bounds, catalogue SKU strings, selection status and earlier intention identity are preserved.

A recognized instruction with incomplete syntax, contradictory wording, an invalid count or unresolved scope produces a pending operation with a clarification message. The old quantity and candidate SKUs remain available for recovery. The offline draft refuses final review and confirmation while the correction remains pending, including when its named target matches no prior intention. A retry or an explicit withdrawal restores previous review state, and preserves references added in the same message. Operations and reviews require the current revision. The simulated workflow records cancellation without deleting the original intention.

The experimental session accepts a series of actual turns. It supports explicit candidate selection, confirmed counts, additions, cancellation, replacements, revision-checked review and a final call to the existing simulated confirmation adapter through the offline harness. It is not wired to the live conversation service, and the session itself is in memory. Detection of unsupported edit forms still depends on recognized language signals. An arbitrary unknown construction remains a reliability risk.

## Comparative and historical results

| Frozen metric | V2.3 | V2.4 |
|---|---:|---:|
| Strict complete orders | 452/500 | 452/500 |
| Ordinary French | 93/100 | 93/100 |
| Ordinary Darija | 93/100 | 93/100 |
| Mixed language | 92/100 | 92/100 |
| Complex | 89/100 | 89/100 |
| Difficult | 85/100 | 85/100 |
| Long orders | 35/45 | 35/45 |
| Long-order mentions and quantities | 2,000/2,000 | 2,000/2,000 |
| Automatic selection coverage | 3,214/3,355 | 3,218/3,355 |
| Automatic selection precision observed | 100% | 100% |
| Wrong automatic cases | 0 | 0 |
| Necessary clarification detection | 63/66 | 63/66 |
| Unnecessary clarifications | 31 | 27 |
| Historical development | 120/320 | 123/320 |
| Older held-out | 10/80 | 10/80 |

V1 scored 190/320 and 16/80 historically. The [paired gap audit](../output/engine-v24/historical-gaps.jsonl) contains all 70 development and six older V1-only cases. On those 70 cases, the V2.3 scorer reported 44 expected SKUs absent, 17 retrieved SKUs with missing or incorrect counts, nine orders with too few derived rows and two with compound directives or constraints. Source evidence tags overlap. Sixteen cases contain operation or scope signals, ten contain implicit reference signals, six contain negation, 13 contain pack or shared-scope language, and 26 contain number attachment or separator signals. The older gap includes three missing candidates, one quantity error and one compound directive. The frozen historical scorer handles mechanically gradable SKU/quantity and ambiguity directives, so these tags cannot independently resolve every linguistic or grading cause.

The three recovered cases are single established targets followed by comma-separated Darija quantity edits using “zidhom”, “7yed” or “na9si”. Alias coverage and longer contextual operations still contribute to the historic gap. No historical evaluation compatibility or answer-based exceptions were added.

## All remaining comparative failures

The [reference audit](../output/engine-v24/remaining-failures.jsonl) covers 48 orders with 868 reference annotations and 78 strict reference failures. Categories overlap.

| Baseline diagnosis | References |
|---|---:|
| Expected product mention unaligned | 47 |
| Unnecessary clarification | 31 |
| Expected candidate present but ineligible | 20 |
| Expected candidate absent from the shortlist | 11 |
| Exact-title candidate held | 7 |
| Existing review guard | 7 |
| Singleton held | 6 |
| Duplicate or equivalent titles | 4 |
| Wrong quantity on an aligned row | 4 |
| Necessary clarification missed | 3 |
| Expected candidate ranked below another | 1 |
| Operation present on a failing reference | 1 |

The three missed clarifications are unaligned references in mixed prefix/suffix-count clauses. No wrong SKU was automatically selected for them. A more reliable product boundary is needed before clarification can be offered. V2.4 removed four unnecessary clarification holds in complex cases and retained the same complete-order totals.

The answer-assisted alignment-preserving oracle recovers ten of the 48 failures, including six of ten long-order failures. The resulting diagnostic ceilings are 462/500 and 41/45. Eligibility accounts for all ten combined oracle recoveries, with overlapping isolated recoveries from ranking, a verified singleton and exact-title evidence. The aligned oracle does not fix missing spans, quantities or ambiguous correction targets. Those require annotated source interventions and maintain the greatest remaining opportunity. Oracle picks are never runtime selections.

## Synthetic transfer and simulated conversations

| Evidence | V2.3 | V2.4 |
|---|---:|---:|
| Prior contextual synthetic first pass | 8/12 | 9/12 |
| Prior contextual synthetic wrong selections | 1 | 0 |
| New synthetic initial requests, first pass | 12/12 | 12/12 |
| New sequential workflows, assisted final order | — | 12/12 |

The prior contextual replay fixes the known stale quantity and is comparative evidence. The new set and development unit controls are separate. The new set covers French, Arabic script, Arabizi, mixed wording, alternate product families, typo recovery and a 20-reference order. Both versions made 31 correct selections across 32 initial expected references and detected the one necessary first-pass clarification. The sequential V2.4 replay applied ten corrections, required five explicit manual interventions and blocked three attempted confirmations while corrections were pending. Each block produced zero saved orders. Each successful final result was checked against the actual persisted simulated SKU and count snapshot.

Predictions use only the input file. Scoring and scripted follow-up actions use a separate sealed answer file. The new examples were authored locally for this cycle, so they measure synthetic transfer and workflow behavior. They provide no independently staffed or real-world estimate. The prior V2.3 assisted score used a different harness and should not be compared directly with 12/12 here.

## Employee evaluation and learning experiment

Collect at least 50 authentic anonymized requests with permission. A separate employee reviewer verifies each product, quantity, ambiguity and operation target before seeing any predictions. The custodian keeps labels out of the development workspace, records reviewer IDs and provenance, and stores a frozen catalogue digest. Groups should include retained ambiguity, long lists, compound corrections and variants with similar names. Where available, retain verified clarification responses separately for assisted scoring. Use the [earlier collection protocol](ENGINE_V22_BLIND_EVALUATION.md) and the two-process runner.

- Run `PYTHONPATH=.:tests python3 -B tests/transactional_blind.py predict INPUTS INPUT_SHA256 PREDICTIONS` with the input file only.
- Transfer the predictions to the custodian, then run `PYTHONPATH=.:tests python3 -B tests/transactional_blind.py score INPUTS INPUT_SHA256 PREDICTIONS LABELS LABEL_SHA256`. Use `--synthetic` only for a synthetic set. Authentic mode requires 50 records and employee provenance metadata. Metadata is not proof of independent review.

Interpretation receives only request text. No authentic employee-verified sample was supplied. Employee-verified first-pass and assisted accuracy remain unmeasured.

For the knowledge-transfer experiment, collect independently verified failures such as plural scope in “inverse les quantités”, omitted targets in “deux autres du même”, or volume replacement with the Arabic comma in “بدل ب 300 ml، نفس الكمية”. An authorized teacher model would propose a typed operation and source spans. A human verifies the operation, target and language constraints before proposing a declarative rule in the existing review workflow. Replay with the provider disabled using new quantities, unseen brands, changed sentence structures, and adversarial cases with multiple possible targets. Compare isolated customer scopes, require independent evidence for global promotion, disable the candidate and verify rollback. Existing learning tests cover persistence, scope and rollback. The proposed teacher run is unexecuted and no new knowledge was activated.

## Pilot recommendation and reproducing the results

Keep V2.4 offline. The transactional correction is a useful safety improvement. Historical accuracy, segmentation-related clarification misses, unsupported correction intent detection and the absence of authentic independent cases still preclude a customer pilot.

Use `PYTHONPATH=.:tests python3 -B tests/transactional_eval.py` and `PYTHONPATH=.:tests python3 -B tests/transactional_transfer.py` after importing the supplied catalogue. See [comparative metrics](../output/engine-v24/summary.json), [prior contextual replay](../output/engine-v24/prior-transfer-replay.jsonl), and [multi-turn outcomes](../output/engine-v24/transfer-results.jsonl).

The catalogue benchmark, JavaScript syntax check and full 113-test Python regression passed. All work ran on the local supplied catalogue, and final confirmation used isolated simulated orders. No paid AI calls, production changes, image acquisition or audio work occurred.
