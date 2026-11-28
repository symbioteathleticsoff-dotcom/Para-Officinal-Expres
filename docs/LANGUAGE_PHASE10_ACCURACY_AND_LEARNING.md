# Phase 10 accuracy and learning

## Checkpoint and measured changes

The recoverable Phase 9 source archive is [phase9-checkpoint.tar.gz](../output/phase10/phase9-checkpoint.tar.gz). SHA-256 is `9ed239f23910c5a88203b53ebd4f0fbdf31938ced3c657d695de298f7b22eeb6`. The checkpoint excludes local databases, credentials, browser traces and the separately preserved catalogue exports. Restore the source in a separate directory and import the original CSV. Orders remain simulated, deterministic mode remains the default, and the phase used zero paid provider requests.

| Comparable measurement | Phase 9 reproduced | Phase 10 |
|---|---:|---:|
| Strict development passes | 186/320 | 187/320 |
| Displayed candidate recall | 282/318 | 282/318 |
| SKU and quantity recovery | 279/318 | 279/318 |
| Explicit ambiguity detected | 26/37 | 26/37 |
| Wrong automatic selections on comparable plain cases | 0 | 0 |
| Large-order displayed candidates | 85/100 | 88/100 |
| Large-order quantities preserved | 100/100, 690 units | 100/100, 690 units |
| Local parser median / P95 | 4.09 / 11.85 ms | 4.16 / 12.23 ms |

One strict fixture changed grade, M052. The parser attaches a standalone volume to the preceding product when it agrees with the exact, sole already selected SKU and the line did not contain a volume. It preserves the customer’s wording and parsed attribute. A conflicting format stays unresolved. The chosen SKU and order quantity remained identical in all 320 cases. A separate segmentation fix consumes leading connectors such as `W zid lia` and `Et ajoute-moi`, preventing an extra empty product intention in chat. Duration spacing such as `72h → 72 h` runs only as review-required catalogue query repair and recovered three large-order candidates. [Before results](../output/phase10/before.jsonl), [after results](../output/phase10/after.jsonl), [large-order miss audit](../output/phase10/large-order-audit.jsonl).

## Controlled oracle interventions

All 134 baseline nonpasses were indexed using the Phase 9 evidence and unchanged Phase 10 oracle. Of those, 55 had machine-gradable plain SKU and quantity targets. The other 79 require an intent, constraint, ambiguity, or fixture judgement. They were left unevaluated for the counterfactuals and remain in the overall development denominator. No employee-verified independent sample was available. The experiment is diagnostic and uses fixture values as counterfactual inputs only.

| Intervention | Additional strict passes among 55 |
|---|---:|
| A. Segmentation and span assignment | 15 |
| B. Canonical catalogue description and attribute lookup | 1 |
| C. Correct quantity on a defensibly aligned span | 0 |
| D. Remove blocking contextual state on aligned plain requests | 0 |
| E. Supply the correct candidate while preserving review | 0 |
| F. Rank the eligible expected candidate first while preserving alternatives | 0 |
| G. Select the expected item from existing candidates | 8 |
| A + B | 19 |
| A + G | 37 |
| A + B + C | 37 |
| All seven interventions | 55 |

The alignment uses a unique observed candidate per reference or the single-row/single-target assumption. Segmentation removes unaligned spans and adds unresolved placeholders for absent spans. This is generous where a real system would retain a negative note as evidence. B uses the canonical name as a stronger proxy for a verified description. F measures rank promotion without changing ambiguity or review state. D is a narrow contextual-state intervention. It does not measure verified corrections, conditions or substitutions on directive-bearing examples. Null outcomes in the matrix distinguish excluded experiments from measured failures. Counts are neither additive nor achieved ordering performance. The combined diagnostic would yield 241/320 on these assumptions. [All 134 case records](../output/phase10/oracle-failure-matrix.jsonl), [individual and combined results](../output/phase10/oracle-summary.json).

The strongest next investigation is span scope for exclusions, trailing attribute explanations, allocation notes, and elided products. Preserve those clauses as order evidence while grounding them in a specific intention. Next collect employee-confirmed structured operations and ambiguity labels for the 79 directive-bearing cases. Broader catalogue retrieval remains useful for review candidates. Its Phase 9 Recall@10 of 318/318 on parsed case-level queries and 315/318 on raw messages did not establish first-pass selection accuracy. Phase 10 did not re-run that separate benchmark or change the experimental ranking. Image and metadata coverage for variant-specific requests remains unverified.

## Archived responses and local knowledge

The audit replayed 132 archived genuine operation proposals. For each it records source expression, proposed operations, catalogue projection, quantity agreement when a sole candidate exists, omitted attributes at the text-rewrite stage and fixture verification status. The strict qualification outcomes remained 38 needing a multi-line or richer oracle, 78 with an existing candidate or ambiguity, and 16 with unverified local alignment, context or count. No response qualified as the missing independently confirmed teaching example. This does not establish that all archived proposals were inaccurate. [Per-response archive audit](../output/phase10/archived-learning-audit.jsonl), [summary](../output/phase10/archived-learning-summary.json).

Existing local approval, versioning, rollback and private-customer isolation remain in place. The frozen Phase 8 teaching regression again resolved four exact replays and six changed-wording requests locally without calling a provider, and all 400 frozen projections stayed unchanged under rule activation. Phase 9’s 100 templates remain prior synthetic results. Independent new spelling and transferable brand/visual alias learning were not established. Visual selection evidence is a private candidate clarification, separate from global teaching. See [continuous learning architecture](CONTINUOUS_LEARNING_ARCHITECTURE.md).

A proposed follow-up uses up to 12 GPT-6.1 Terra text calls on employee-reviewed unfamiliar descriptions, with eight scoped teachable cases and four ambiguity/contradiction controls. At 1,200 input and 350 output tokens per request, the estimate is **$0.0354**, assuming Standard rates and no retries. Requested hard limit would be **$0.10**. Keep blind reuse variants separate, activate nothing without independent SKU confirmation and reviewer approval, turn AI off for cross-customer reuse, and test restart and rollback. This experiment requires approved cases and separate paid authorization. [Official model and pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra).

## Verification

The Python suite passed 69 tests. Chromium at 1440 × 900 and 390 × 844 verified a CeraVe color request, brand-only candidate shortlist, manual choice, ordinal choice against the stable list, 5-to-3 correction, adding seven Cystiphane, manual search fallback, and reload. The cart stayed untouched before explicit add. The no-photo workflow was exercised with real catalogue titles and no fabricated images. Image import and provenance were tested separately with isolated synthetic pixel fixtures. Actual photo coverage, visual precision and independent customer-assisted outcomes remain unmeasured.

[Local simulated application](http://127.0.0.1:8014/) · [Visual product intelligence](VISUAL_PRODUCT_INTELLIGENCE.md)
