# Conversational accuracy recovery

**Decision:** Keep V1 live and V2.5 frozen. Freeze this offline candidate for a new independent evaluation. The supplied 50 orders have informed implementation and are now development diagnostics.

## Preserved structured path

The structured parser and its prior replay artifacts match their checksums. The candidate runs that parser unchanged, using its original decoder. It examines only unresolved outputs from the structured path. An exact-title residual may qualify when the complete literal title occurs uniquely in the active catalogue, a single intrinsic exclusion is part of that title, and the ordered count is independently bound to its original span. The guard never replaces an existing selection or collapses duplicates.

All 528 existing long-order SKU/count selections were preserved. LO09 now binds the explicit suffix count for the Rogé Cavaillès antiperspirant whose full catalogue title contains “sans sel”. LO10 now resolves the uniquely matching mousse-intime title with “sans rinçage” and the original quantity. Initial and final title sources are retained for both. The diagnostic long-order result is **10/10 strict and 530/530 exact pairs**. This includes four 20-reference, three 50-reference and three 100-reference orders.

## Conversational and assisted improvements

- Anchored French, Darija and Arabic-script purchase leads are removed only when an alternative yields source-bound recognized product/count rows. A narrow closing or delivery note does not create a product. Positive and contradictory tests preserve the original count span and keep unresolved constraints visible.
- The conversational path uses unique complete catalogue-token equivalence for explicitly measured products, preserving vocabulary, brand, quantities and variants. It has a small generic wording normalization, for example bébé and BB. It cannot authorize a subset match, duplicate, or existing protected review. Shared-quantity conjunctions can split only when one verified partition accounts for both product spans with the same source count.
- Named total changes, increments, removal and volume replacement operate on one existing intent. A claimed old count must agree. An explicitly preserved other intention must be separately identified. The volume replacement requires one verified catalogue family and the exact old/new volume, preserving the order count. If catalogue titles use terminal PM/GM markers, the direction of that size change must match the volume change, with unique source and destination records. Unsupported or ambiguous edits hold the affected draft and block confirmation.
- The offline draft provides explicit lookup for one addressed unresolved intention. It preserves its quantity, filters catalogue contradictions and keeps confirmation blocked until an explicit SKU/count choice. This path was verified with a local positive control. It is not used as an oracle rescue in the diagnostic replay. Previously resolved quantities stay intact. The browser was not redesigned.

## Before and after

| Diagnostic metric | Recovery baseline | Conversational candidate |
|---|---:|---:|
| Exact first-pass orders | 13/45 | 17/45 |
| Exact SKU and quantity pairs | 563/612 | 569/612 |
| Long orders | 8/10 | 10/10 |
| Long-order exact pairs | 528/530 | 530/530 |
| Ordinary French | 3/10 | 3/10 |
| Ordinary Darija | 2/10 | 2/10 |
| Mixed French–Darija | 0/10 | 0/10 |
| Expected SKUs missing from candidates | 30 | 27 |
| Correction checkpoints | 4/14 | 8/14 |
| Final assisted exact orders | 16/49 | 20/49 |
| Relevant required clarifications | 4/5 | 4/5 |
| Unnecessary clarification burden | 32 | 24 |
| Wrong automatic SKU or quantity cases | 0 observed | 0 observed |
| Wrong simulated confirmations | 0 observed | 0 observed |

The strict denominator excludes the fixed required-clarification cases. Assisted scoring used the same rules and supplied scripts as the prior run. Three exact orders still required a scripted interaction. The incremental assisted gain came from two newly complete long orders and two completed correction scenarios. That gain is not a result of adding human corrections or answer-key selections to the harness.

The 49 baseline pair misses were reconciled individually. Diagnostic categories comprise 23 without a reliably aligned product span, eight variant or eligibility reviews, six unbound counts or contaminated spans, two protected single-candidate holds, five pending operation-scope cases and five references that require later customer clarification. The last five are first-pass pair misses against the final target and do not establish unsafe interpretations. Source alignment uses candidate evidence and token overlap. These classifications are diagnostic and do not replace independent human span verification. Six of the 49 pairs were recovered.

The turn audit records all ten failed baseline correction checkpoints. Four recovered. CO02 completes the scoped volume substitution and following addition. CO03 completes the removal and named total. CO01 still lacks fully resolved initial identities for commonplace variant wording, and CO04 still cannot reliably distinguish the two ordered pack counts from the packs' product contents in the first clause. Their later edits stay blocked. CO05 retains its correct pre-clarification block and exact assisted result. The absence of wrong simulated confirmations is specific to this conservative test path.

The prior 500-case comparative replay remains **478/500**, **66/66 necessary clarifications**, and zero observed wrong automatic selections. **171 local tests passed**, with the catalogue import, catalogue performance benchmark, JavaScript syntax and diff checks. The comparative and diagnostic suites cannot show independent generalization.

## Readiness and independent evaluation

The long-order target was met on development diagnostics. The 99% reference target and 13/14 correction target were not met. Mixed-language strict accuracy remains zero. Main unresolved areas include omitted product or brand terms, adjective/variant compatibility, implicit shared attributes, pack-content language, and unsupported substitution scopes. Preserve ambiguity safeguards and use independently labelled source spans to determine which further grammatical capabilities transfer.

The code bundle is frozen for a new dataset. No independently authored holdout or authentic employee-verified order set was received. Obtain those separately, with a custodian who has not seen the development cases. Freeze inputs and labels independently, include 20-, 50- and 100-reference lists and multiple correction turns, and require literal SKU/count evidence. Separate list and conversational results, first pass, safety holds, and assisted outcomes. Keep labels with the evaluator. The runner captures all input-only predictions before reading the answer file.

```sh
PYTHONPATH=.:tests python3 -B tests/conversational_eval.py \
  --inputs /secure/new-inputs.jsonl --answers /secure/employee-or-custodian-key.jsonl \
  --output /secure/new-replay --compare-structured
```

Do not promote this candidate until new independent results establish conversational reliability, safe correction handling and assisted completion. All orders remain simulated. No paid calls, teacher experiments, audio, media acquisition, or production changes occurred.

[Candidate checkpoint](../output/conversation-recovery/candidate-checkpoint.tar.gz) · [Structured freeze](../output/conversation-recovery/structured-freeze.sha256) · [Pair and correction evidence](../output/conversation-recovery/pair-and-correction-audit.jsonl) · [Diagnostic metrics](../output/conversation-recovery/sealed/summary.json) · [Turn-by-turn results](../output/conversation-recovery/sealed/cases.jsonl)
