# Final accuracy optimization

V1 remains live. The frozen V2.5 checkpoint still matches its recorded digest. The new candidate is offline and reuses V2.5's parser, exact catalogue strings, review guards, quantity validation and transactional correction machinery. No interface, catalogue data, production service or paid provider was changed.

## Implementation

- **Second-pass selection.** Reviewed only unresolved rows. A normalized complete catalogue title with an explicit numeric attribute can qualify when the title is unique across the full catalogue, the candidate is already in the shortlist, explicit constraints remain consistent and existing review and operation holds allow it. Genuine ambiguity, duplicate or equivalent titles and unresolved edited rows retain review.
- **Review-only candidate retrieval.** A counted product with no candidates and explicit recognized attributes can use the existing lexical plus catalogue-text retrieval. Contradictory candidates are excluded. Results with unknown metadata stay unknown and all fallback candidates require explicit review. Stable spans and quantities are preserved. No learned alias was newly approved or imported for this evaluation.
- **Named count fields and correction evidence.** Explicit terminal fields such as « quantité : onze » retain the original product and count spans. Complete named edits can reuse exact or intrinsic-attribute title evidence on a single verified target. Ambiguous edit scope remains pending. There is no whole-order routing to V1.
- **Exact titles containing a conjunction.** A complete literal catalogue title with one separately bound count can supersede an incorrect split into a counted item and an uncounted fragment. Competing counted items keep their independent boundaries. This addresses packages and product names containing « et », without treating unknown title fragments as new products.

The exact-title connector issue was first identified on separate catalogue-sampled 20-, 50- and 100-reference lists. Those lists became development controls after the diagnosis. A second disjoint catalogue sample and separately authored wording controls were frozen before their replay against the completed candidate. They are synthetic transfer cases and carry no employee verification.

## Limits and acceptance

Some exact-looking candidates still encode variants, promotional packs or catalogue qualifiers that are absent from the request. An unqualified CeraVe gel and volume do not independently establish which qualified title applies. Equivalent Hartmann packaging titles and reordered Curaprox variants still require explicit product evidence. Review-only recovery of a missing candidate provides a safer shortlist and does not prove a unique SKU. Closing these gaps requires verified catalogue terminology, variant-specific attributes or independently reviewed customer clarifications.

The historical gap also includes attached count syntax, omitted product labels, uncommon Darija request leads, contextual edits and catalogue names with package counts. The candidate transfers explicit quantity-field semantics and safe named edit binding only. The unchanged older held-out suite provides a check against broader regressions. Adopt unfamiliar operation rules only when independently supported and test the scope and all conflicting targets.

Freeze and evaluate the offline candidate alongside V1 and V2.5 using the 50-order supervised procedure. The acceptance commands in the release readiness report support the candidate by adding `--accuracy-candidate` to `release_simulation.py` and `release_evaluation.py`. For assisted scoring add a `candidate` observation alongside `v1` and `v25` for each case. A human custodian must still collect authentic anonymized orders, independently verify their intended references and quantities, and evaluate assisted confirmations without benchmark answers entering interpretation. [Internal acceptance procedure](RELEASE_READINESS.md)

## Measured results

| Measure | Frozen V2.5 | Offline accuracy candidate |
|---|---:|---:|
| Strict comparative accuracy | 475/500 (95.0%) | 478/500 (95.6%) |
| Ordinary French | 98/100 | 98/100 |
| Ordinary Darija | 97/100 | 97/100 |
| Mixed French–Darija | 97/100 | 97/100 |
| Complex | 94/100 | 97/100 |
| Difficult | 89/100 | 89/100 |
| Long orders | 35/45 (77.8%) | 36/45 (80.0%) |
| Long-order mention and count preservation | 2,000/2,000 | 2,000/2,000 |
| Necessary clarifications | 66/66 | 66/66 |
| Unnecessary clarifications | 25 | 22 |
| Unresolved output rows | 92 | 88 |
| Automatic-selection coverage | 3,264/3,355 | 3,267/3,355 |
| Observed automatic-selection precision | 100% | 100% |
| Wrong automatic selection cases | 0 | 0 |
| Retrieved expected references | 3,347/3,355 | 3,355/3,355 |
| Correct quantities | 3,354/3,355 | 3,355/3,355 |
| Historical development | 123/320 | 125/320 |
| Older held-out | 10/80 | 10/80 |

The three recovered strict orders are complex-075, complex-081 and complex-100. The first two use named edits attached to verified titles. The third uses a unique normalized catalogue title with explicit weight. Broader retrieval surfaced all eight previously absent expected references for review, while those orders still required further evidence to auto-select.

## Ten long-order failures reconciled

Each of the ten baseline failures had one failing reference. All other aligned mentions and quantities remain preserved. The unresolved-row total over 45 long orders fell from **16 to 15**, or **0.36 to 0.33 per order**. Six were necessary clarifications in each arm. Unnecessary long-order clarifications fell from ten to nine.

| Cases | Reference | Candidate outcome |
|---|---|---|
| French-099, Mixed-093, Complex-092, Complex-099 | Unqualified CeraVe foaming gel and explicit volume | Qualified alternatives remain. Clarification required. |
| French-100 | Vichy micellar water with compact variant notation | Expected SKU recovered for review. SKU identity still unproven. |
| Darija-099 | Hartmann medium pack | Equivalent titles and a protected hold. |
| Mixed-097, Mixed-099, Difficult-094 | Curaprox reordered terms or typo | Distinct SKUs differ by wording with insufficient variant evidence. |
| Complex-100 | Mustela baby soap with explicit weight | Unique normalized catalogue title. Strict order passes. |

Measured interpretation latency was **30.3/316.3 ms** median/P95 for V2.5 and **30.3/342.8 ms** for the candidate over all 500 cases. On the 45 long orders it was **242.9/1,410.7 ms** and **342.8/1,679.7 ms**, respectively. These are sequential local replays with lazy fallback index construction. They do not measure production response times or staff handling time.

The historical quantity-field cases recovered are M012 and F014. V1 remains ahead at 190/320 and 16/80. The current rules did not restore V1-only unfamiliar product omission or plural correction patterns. No historical evaluator was altered.

## Independent transfer and safety

The disjoint synthetic holdout improved **3/6 to 6/6**. Its 20-, 50- and 100-reference lists each completed with **zero unresolved rows** under the candidate, with 170/170 expected counts bound. Baseline completed one of the three. One independently authored ambiguous dimension request stayed in review. Both arms blocked confirmation after an unbound correction. The separately identified development lists also passed after the exact-title conjunction guard. These tests support catalogue-title handling and explicit count-field transfer. They do not establish real-world generalization or prove arbitrary corrections are safe.

The supplied catalogue imported successfully. **147 regression tests** passed, as did the catalogue benchmark, JavaScript syntax and diff checks. V2.5 source and checkpoint digests match. The benchmark targets of 490/500, 495/500 and 43/45 long orders were not met. Reaching them through wider automatic selection would require independently verified variant and pack evidence for the unresolved cases.

**Recommendation.** Use the offline candidate as the additional arm in supervised simulated acceptance, with frozen V2.5 as the control and V1 live. Require comparison of final assisted results and long-order handling times before selecting a replacement. No employee-reviewed authentic sample was available, so no real-customer accuracy or release approval is claimed.

[Comparative metrics](../output/final-accuracy/summary.json) · [Reference reconciliation](../output/final-accuracy/candidate-residual-reconciliation.jsonl) · [Synthetic holdout](../output/final-accuracy/heldout-transfer.jsonl) · [Regression log](../output/final-accuracy/regression.txt)
