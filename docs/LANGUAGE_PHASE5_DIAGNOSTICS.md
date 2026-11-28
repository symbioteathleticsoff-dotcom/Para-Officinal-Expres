# Phase 5 AI diagnostics and hybrid evaluation

## Evidence and scoring

Read 120 recorded attempts from `output/phase4/live-40-20261126-145548.jsonl`, plus the verified 40-case local baseline and the linked SQLite interpretation ledger. The synthetic fixture has 40 unique IDs, and each model attempted the same cases at low effort. No new provider calls were made. The source checkpoint `output/phase5/phase4-source.tar.gz` has SHA-256 `a1ca1cfe817deafc97493cd6cf55f8c52439e63748bf8eb1fc9ad5db81c7b892`. Restore it in an empty directory and import the original CSV. The live log and SQLite evidence were retained separately.

Phase 4 suppressed model scores for deterministic fallbacks. The original model-only totals are therefore conditional on each model clearing validation and projection. They are not directly paired because Sol missed M020 while Terra and Luna missed M013. The common completion set contains 34 cases, excluding M013, M020, F064, H020, H027 and H030.

A genuine AI route still includes local retrieval, execution and the disagreement guard. Its score is a deployed interpretation-pipeline measure rather than an isolated linguistic model score. Quantity and intent scoring tests counts and pending state. Exact projected-order scoring requires the expected SKU/quantity set, or the expected safe outcome on information and ambiguity fixtures. No benchmark order was confirmed.

| Engine | Completion | Own completed cases, quantity/intent · order | Common 34, quantity/intent · order | All 40, quantity/intent · order |
|---|---:|---:|---:|---:|
| Deterministic | 40/40 | 35/40 · 33/40 | 32/34 · 30/34 | 35/40 · 33/40 |
| Sol low | 35/40 | 28/35 · 27/35 | 27/34 · 26/34 | 30/40 · 29/40 |
| Terra low | 35/40 | 30/35 · 27/35 | 29/34 · 26/34 | 32/40 · 29/40 |
| Luna low | 35/40 | 19/35 · 16/35 | 18/34 · 15/34 | 21/40 · 18/40 |

Each model completed 87.5% of cases. On paired exact projections, local scored 88.2%, Sol and Terra both 76.5%, and Luna 44.1%. End-to-end scores include the actual fallback rows. None of those passes is attributed to AI. See `output/phase5/case-matrix.md` for the 40-case comparison and `case-matrix.jsonl` for candidates, local or AI route, fallbacks, expected products, diagnosis, operations where recoverable, and usage.

## Failures and replay

The ledger retained validated structured proposals for nine fallback sessions. Replay reproduced all nine without network access. For the other six, attempts have token usage and latency but no retained proposal or rejection reason. These six cannot be identified as timeouts, refusals, schema failures or truncation from the available evidence. None has a recorded HTTP error status, budget rejection, or second attempt. For accepted sessions the stored proposal is parsed structured output. Raw response envelopes and rejected output were not retained.

| Case | Sol | Terra | Luna |
|---|---|---|---|
| M013 | Completed | Unrecorded provider-response or validation reason | Unrecorded provider-response or validation reason |
| M020 | Unrecorded provider-response or validation reason | Completed | Completed |
| F064 | Unrecorded provider-response or validation reason | Same evidence gap | Same evidence gap |
| H020 | SET targets a pending clarification | SET targets a line with no candidate | SET targets a pending ambiguity |
| H027 | INCREMENT targets a description with no candidates, including the shelf-allocation wording | Unrecorded provider-response or validation reason | INCREMENT targets a line pending under local intent rules |
| H030 | SET count targets a pending pack clarification | Same | Same |

The H020 and H030 proposals show that the models often recognized the intended correction or count. The local executor rejected application to a pending product. H027 Sol found the additive relation but kept non-product prose in the description, which defeated retrieval and left no editable candidate. H027 Luna produced a cleaner description and was blocked by the original fragment's local pending rule. These are not all failures of Moroccan language understanding.

| First observable failure category | Sol | Terra | Luna |
|---|---:|---:|---:|
| Rejection without surviving response | 2 | 3 | 2 |
| Operation execution | 3 | 2 | 3 |
| Pending intent or constraints | 5 | 4 | 5 |
| Catalogue retrieval with no candidate | 3 | 0 | 2 |
| Ambiguity resolution | 0 | 3 | 11 |
| Candidate/projection mismatch | 0 | 1 | 1 |
| Successful exact projection | 27 | 27 | 16 |

These stages reflect observable failures under the stored oracle, not independently proven language mistakes. For example, all three express a useful exclusion on D050, but the downstream implementation turns an exclusion field into a generic clarification rather than applying a representable constraint. On F049, Sol preserves Condor and concentration but adds packaging words that make the query miss. Terra omits Condor from the retrieved description and hits an ambiguity; neither case establishes that the correct SKU should be chosen without review. Full-case oracle reviews remain open for borderline pack and negation intent.

Phase 5 adds sanitized diagnostic stages and source/target IDs to future fallback responses and benchmark records. Known provider reasons include HTTP errors, refusal, output-limit truncation and transport failures. Existing validation remains in place. No rejected raw customer text is logged.

## Complementarity and hybrid shadow

The seven local order misses were **F041, F064, H003, H017, H020, H027 and M073**. Sol and Terra both rescued **H003**, extracting two Sediplast units from the trailing count while preserving the 1 m × 10 cm dimensions. Luna identified the count but its query included an extra term and did not retrieve the product. The other six cases were not fully solved by any approach.

- **F041:** local and Sol count correctly but miss the catalogue representation of Arnixx. Terra and Luna return another arnica reference after omitting the brand.
- **F064:** the local output surfaces the intended SKU among alternatives and treats the exclusion as a separate clause. Model-side causes are unavailable.
- **H017:** the main Medisafe pack and 50 sellable units appear correctly in all outputs; the negative wording is represented as an unresolved second line, so the full oracle fails.
- **H020 and H027:** the operation and retrieval issues above prevent a safe exact projection.
- **M073:** Terra retrieves the 1 L Uriage oil and the correct counts; the first 500 ml mention lacks the earlier/later product context, leaving unrelated 500 ml matches.

Local passes lost on genuine AI routes were **5 for Sol, 5 for Terra and 15 for Luna**. Sol lost D050, D056, F049, H013 and H063. Terra lost D050, F049, H002, H013 and H063. Luna's case IDs are listed in the summary artifact. The theoretical best-of-all union is **34/40**, just one above local. This is an oracle upper bound, not measured hybrid accuracy.

An offline Terra shadow rule preserved every local row and emitted only one-to-one, unresolved-source hints with compatible counts and a sole candidate. It produced two oracle-matching hints, H003 and the 1 L line of M073, and one wrong hint, F041. Even that narrow rule cannot safely preselect. Keep deterministic mode as default. Use Terra for targeted experimental suggestions and Sol as the comparator. The model tie on full projections, higher Terra quantity/intent score and lower estimated cost justify that test choice; they do not justify changing production routing.

A future experimental merger should preserve valid local lines, match source spans before considering any correction, keep brand and precise numeric assertions from the original, and isolate unresolved disagreements to affected mentions. Disagreement should trigger review on those lines. Agreement is insufficient evidence for an automatic substitution. Apply edits deterministically and preserve explicit user confirmation.

## Prompt and schema audit

The current prompt explicitly names Moroccan Darija, French, Arabizi and Arabic, includes untrusted-input instructions, specifies non-SKU output and warns about quantities versus sizes, pack counts and gauges. It does not concretely explain compound and spoken quantities, code-switching inside a mention, Arabic digits, same-brand inheritance, mixed numeric roles or how an exclusion differs from a product cancellation. It lacks an explicit dimension example and asks for uncertainty generally without distinguishing unknown quantity from unknown product.

The schema has one operation per pre-segmented fragment, so source coverage is easy to validate. It cannot express multiple product operations within one fragment or bind a standalone exclusion to an earlier mention except through overloaded free-text fields. It conflates catalogue ambiguity and uncertainty about the customer's intent. It also lacks an explicit neutral operation for metadata and a typed product-constraint structure. Those gaps can force a reasonable model to emit a clarification that the executor cannot edit.

The prompt-only revision should describe scoped Arabic/Darija counts, brand inheritance only where explicit, dimensions and pack quantities, negated attributes versus rejected lines, and the difference between explicit uncertainty and inferred shorthand. Preserve source spans and request no SKU. Test this before changing the schema. If needed, trial a small schema revision with covered source ranges and a bounded operation group per fragment, a non-purchasing operation for metadata, and typed exclusions. Keep references backward-only, enforce complete source coverage, validate all integers and keep inferred attributes provisional. Test these revisions separately. No revised production prompt or routing was enabled in Phase 5.

## Usage and cost

All 120 recorded attempts include total input and output usage. None was unpriced, retried or served from the app cache. The provider reported zero cached and cache-write tokens on these calls. This is recorded usage detail, not evidence about invoice adjustments. Reasoning tokens are already included in output totals.

| Model | Mean input / output / reasoning tokens | Median end-to-end | Estimated total | Fallback cost | Cost per attempt | Cost per genuine correct projection |
|---|---:|---:|---:|---:|---:|---:|
| Sol low | 382.38 / 154.40 / 0.00 | 3424.175 ms | $0.092350 | $0.013936 | $0.002309 | $0.003420 |
| Terra low | 333.38 / 166.72 / 51.38 | 4027.115 ms | $0.046680 | $0.007238 | $0.001167 | $0.001729 |
| Luna low | 333.38 / 191.03 / 78.60 | 2132.285 ms | $0.005173 | $0.000919 | $0.000129 | $0.000323 |

The total estimated expenditure is **$0.144203**, including **$0.022093** on fallbacks, with **$0 in retry costs**. Dividing by correct end-to-end projections gives $0.003184 Sol, $0.001610 Terra and $0.000287 Luna, but these denominators include local fallback passes. Repricing the logged usage reproduces all three ledger totals using published short-context Standard rates. Invoice reconciliation was unavailable. The costs describe short synthetic benchmark requests, not customer order unit economics. [Sol pricing](https://developers.openai.com/api/docs/models/gpt-6.2-sol), [Terra pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [Luna pricing](https://developers.openai.com/api/docs/models/gpt-6-luna)

## Proposed paid follow-up, pending approval

Freeze eight cases for the first comparison: **F064, H020, H027, H030, M013, M020, M073 and H063**. These cover shared and model-specific fallback, alternative retrieval context, and locally correct signed arithmetic. Include the deterministic baseline and Terra shadow in all reports. The already recorded Terra-low and Sol-low outputs supply controls, with missing response detail explicitly marked. The official model catalog lists medium effort for both models. [OpenAI model capabilities](https://developers.openai.com/api/docs/models)

1. **Effort only:** 8 Terra-medium and 8 Sol-medium requests with the existing prompt and schema. Reuse the low controls.
2. **Prompt only:** 8 Terra-low requests with revised instructions and the existing schema, after reviewing the effort results.
3. **Schema only:** 8 Terra-low requests at the same prompt and settings as step 2, only if the failure evidence justifies the schema change.

This is **up to 32 new first attempts**. A separate authorized recapture of all 16 low controls would raise the maximum to 48. Estimated Standard cost is **$0.1004** for the 32 calls or about **$0.1376** with recapture, before retries. This planning estimate assumes 450 input and 400 output tokens for medium; 600/400 for prompt and schema trials; 450/220 for low recapture. Actual output can vary. Treat the stages as separate approval checkpoints. Record request IDs, exact diagnostic codes, pre/post-guard projections and full-case outcomes. No paid follow-up was run.

## Order-size preparation

Generated six natural-name fixtures and ran local-only replay. Each fixture is a prefix of the audited 100-line input and uses the corrected textual oracle.

| Lines | Preserved | Correct quantities by line | Expected SKU in candidates by line | Local median |
|---:|---:|---:|---:|---:|
| 1 | 1/1 | 1/1 | 1/1 | 2.47 ms |
| 5 | 5/5 | 5/5 | 5/5 | 25.31 ms |
| 10 | 10/10 | 10/10 | 9/10 | 41.37 ms |
| 20 | 20/20 | 20/20 | 19/20 | 93.05 ms |
| 50 | 50/50 | 50/50 | 45/50 | 291.30 ms |
| 100 | 100/100 | 100/100 | 76/100 | 616.83 ms |

The 50- and 100-line tests confirmed the current remote admission limit returns the complete local result without calling the provider. Remote token usage, truncation and partial-model recovery were not measured. An eventual experiment should start with four single requests of 1/5/10/20 lines. As a separate plan, 50/100 would require an actual resumable batching design with scope-preserving mention IDs; at 20 lines per batch that adds eight requests. At a provisional 1,500 input and 1,600 output tokens each, 12 Terra calls would be about $0.114 before retries. This is an estimate only, with no authorization or execution implied.

## Reproduce locally

```sh
PYTHONPATH=. python3 -B tests/phase5_audit.py
PYTHONPATH=. python3 -B tests/phase5_sizes.py
python3 -B -m unittest -q
```

Keep production disconnected. Do not approve any tested model for production on these results.
