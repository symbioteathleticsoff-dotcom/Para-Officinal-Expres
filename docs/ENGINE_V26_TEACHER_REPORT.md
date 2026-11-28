# Engine V2.6 teacher experiment report

**Status on November 27, 2026: blocked before dispatch.** No OpenAI API credential was available in the execution environment or the workspace’s local environment files. The existing remote loader and billing ledger also do not support the approved snapshot. The ledger includes transactional experiment-count and spend reservations for registered models, but the available provider path does not implement the approved teacher prompt and output contract with independently verified token reservations for this snapshot. Budget arithmetic was checked, but reliable enforcement for this run was not established.

V1 remains live. V2.5 was frozen. No V2.6 knowledge or runtime changes were activated. [V2.5 checkpoint](../output/engine-v26/v25-checkpoint.tar.gz) · [Checksum](../output/engine-v26/checkpoint.sha256)

## Preflight and frozen baseline

The approved model is `gpt-5.4-mini-2026-03-17`. Published standard text prices are $0.75 per million input tokens and $4.50 per million output tokens, with a 10% uplift on regional processing endpoints. For 20 calls at 1,200 input and 350 output tokens each, the modeled cost is $0.0495. At the prescribed 2,000 input and 600 output token caps, the reservation would be $0.084 standard or $0.0924 with uplift, below the $0.10 ceiling. Dispatch requires no retries, a unique durable reservation per authorized case before transport, validation of billed token limits including reasoning, and preservation of the full reservation when usage is unknown. This check is arithmetic and configuration evidence, not runtime spend enforcement. [Official model snapshot and prices](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

The local replay verifies that all 20 authorized cases still fail frozen V2.5. The baseline records the original expression, structured local projection, frozen grade, failure reasons, hypothesis and expected exact SKU/count fixture projection. It records null independent employee verification. The supplied historical fixture answers are mechanically checkable against the catalogue, but nobody independently verified the intended readings for this run. Teacher prompts and reviewer evidence remain separate, and neither was transmitted. [Case-level local baseline](../output/engine-v26/teacher-baseline.jsonl) · [Machine-readable preflight](../output/engine-v26/teacher-preflight.json)

| Requested experiment result | Observed |
|---|---:|
| External requests attempted | 0 |
| Actual expenditure | $0.00 |
| Valid teacher interpretations received | 0 |
| Independently verified teacher interpretations | 0 |
| Reusable proposals from teacher output | 0 |
| Approved and activated knowledge | 0 |
| Local failures recovered from learned knowledge | Unmeasured |
| Unseen variations and cross-customer reuse | Unmeasured |
| Contradictory controls against learned knowledge | Unmeasured |
| Calls avoided after learning | Unmeasured |

The 20 prepared review records remain unsubmitted. Provider-off reuse across restart, customer scope and rollback are blocked on real teacher evidence and independent approval. Existing isolation and rollback regressions exercise previously implemented mechanisms and do not demonstrate learning from this experiment.

## Independent customer evaluation

Use the frozen V2.5 checkpoint with an evaluator who holds independently verified anonymized orders and labels outside the interpretation workspace. Collect at least 50 orders. The V2.5 input-only prediction runner can compare them with V2.4, and the simulated confirmation harness can score separately authored follow-up actions. Record first-pass exact order and required clarification, final exact simulated order, wrong automatic quantities or substitutions, blocked confirmations and clarification burden separately. There is no authentic employee-verified set available for this run. A V2.6 arm would require a separately frozen candidate after approved activation. [Blind workflow and instructions](ENGINE_V25_GENERALIZATION.md)

## Frozen replay and accuracy backlog

The catalogue import and all 118 Python regression tests passed, as did the catalogue benchmark and JavaScript syntax check. The synthetic workflow replay scored 10/10 first-pass and 10/10 assisted outcomes, including the expected confirmation block on the unknown reference. These are frozen synthetic controls. The comparative replay retains 475/500 strict, 35/45 long orders, 2,000/2,000 long-order mention and count preservation, 66/66 necessary clarifications and zero observed wrong automatic selections. No V2.6 arm exists to compare because no knowledge was activated.

The 25 remaining comparative failures each have one failing aligned reference. Seventeen expected candidates are present but ineligible, and eight are absent from the shortlist. Diagnostic flags overlap. Five involve duplicate or equivalent titles, four have an explicit review guard, three hold an expected exact title, two hold a singleton, and one has an aligned quantity mismatch and an operation. The ten long failures comprise nine ineligible candidates and one absent candidate. Three of the long cases involve duplicate or equivalent titles. The answer-assisted oracle can recover 11/25 remaining orders and 6/10 remaining long orders. These theoretical gains require evidence unavailable to runtime and therefore do not authorize weaker ambiguity safeguards.

Historical V2.5 remains 123/320 versus V1 at 190/320, with 67 V1-only development passes. The paired audit contains 44 expected-SKU misses, 14 quantity errors on a retrieved SKU, and nine cases with too few rows among those 67. These categories overlap. The teacher packet samples distinct count, segmentation, scope and correction constructions. In particular, “non sam7i” and “jouj khra mno” require verified correction scope, and “machi 500” must distinguish negated volume from ordered units. V2.5’s current correction detection remains lexical. It cannot guarantee that every unfamiliar correction is recognized, and no rule was promoted to close this gap without verification.

[Comparative replay](../output/engine-v26/summary.json) · [V2.5 residual order and reference audit](../output/engine-v26/v25-residual-audit.jsonl) · [Paired historical cases](../output/engine-v26/historical-gaps.jsonl) · [Synthetic workflows](../output/engine-v26/transfer-results.jsonl)
