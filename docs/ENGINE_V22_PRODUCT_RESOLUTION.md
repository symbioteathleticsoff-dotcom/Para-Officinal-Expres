# Engine V2.2 product resolution

V2.2 is an offline projection over the enhanced V2.1 lattice. V1 remains live. V1, the lattice implementations, the experimental router, the catalogue and the benchmark definitions are frozen. The prototype reads no benchmark answers, provider output, account history or mutable employee rules.

## Policies

- **Literal** requires a complete title match after Unicode case and spacing normalization, including unit spacing. The SKU must be present in the existing shortlist, unique across the catalogue under the search normalization, and free of a competing equivalent token multiset. The line must carry both source spans and a valid quantity. Catalogue constraints must have no explicit contradiction.
- **Normalized** accepts the same evidence with the broader search normalization in place of literal equality. That normalization can discard distinctions, so this arm measures the coverage trade-off.
- **Discriminated** additionally requires the full shortlist and explicit contradiction of every rival by catalogue facts. Unknown rival metadata cannot establish exclusion.

All three preserve existing pending states, explicit review guards and operation annotations. Detached qualifications also block promotion of the adjacent reference. A development probe with “50 ml, mais le flacon 100 ml” caught an unsafe selection before this guard. The final policy keeps both rows visible and the previous product unselected. A wrong quantity or contradictory constraint remains a language problem even when there is a catalogue title match.

The mechanism uses existing title-derived evidence for brand, range, category, numeric variants and packaging where represented. Alias and visual data did not provide a separately calibrated proof of SKU identity in this evaluation. This experiment keeps those signals out of automatic promotion. SKU strings and row quantities are preserved exactly. A promotion is a proposed selection, and the existing explicit draft and simulated order confirmation flow remains authoritative.

## Reference-level failure audit

The 44 failed long orders contain 1,980 expected references. The audit includes all of them. Of these, 172 failed the strict reference check. Counts below overlap. The last column counts distinct failed orders containing that cause.

| Diagnosis | Failing references | Affected orders |
|---|---:|---:|
| Candidate present and ineligible | 171 | 44 |
| Expected exact-title candidate held | 163 | 43 |
| Singleton held for review | 12 | 11 |
| Duplicate or equivalent catalogue titles | 3 | 3 |
| Expected candidate ranked below another | 1 | 1 |
| Expected candidate missing | 1 | 1 |
| Existing explicit review guard | 1 | 1 |
| Below display cutoff, expected constraint contradiction, correction scope or quantity error | 0 | 0 |

Six legitimate long-order ambiguities were detected and remained pending. They did not contribute to these 172 strict reference failures. The prior forty-order estimate used original lattice results. This audit uses V2.1’s repaired spans and counts and finds 43 affected orders with an expected exact title held. The dominant gate was the single-result requirement, with no numerical score threshold to lower. The wider audit flags exact titles independently from permission to select.

### Oracle interventions on the 44 failures

Every intervention uses the frozen expected SKU only in evaluation. Each applies independently, with the original alignment, counts, extra rows and intended ambiguities fixed. Eligibility allows an expected shortlist candidate despite the single-result gate where there is no explicit pending marker or equivalent-title conflict. Ranking gives an expected result a promotion when it is below the first displayed candidate or the display cutoff. The review oracle supplies verification to a held singleton. The exact-title oracle applies the title evidence test. Variant discrimination tests whether every rival can be ruled out by verified explicit attributes. The correction intervention tests aligned operation-marked quantity mismatches. All 2,000 quantities were already correct, so there was no supported long-order correction intervention.

| Oracle | Failing references recovered | Failed orders recovered |
|---|---:|---:|
| Eligibility | 156 | 31 |
| Ranking | 1 | 1 |
| Singleton review | 12 | 2 |
| Exact title | 149 | 27 |
| Variant discrimination | 0 | 0 |
| Correction targeting | 0 | 0 |
| Combined | 168 | 40 |

The combined oracle yields a theoretical **41/45**, including the existing pass. Four failures remain beyond these interventions. One expected product is absent for “eau micellaire ps200ml vichy,” one protective hold concerns equivalent Hartmann pack titles, and two involve equivalent Curaprox titles. This ceiling relies on expected answers and does not measure customer-assisted outcomes.

## Offline calibration results

The one frozen customer-style suite is a comparative regression benchmark. Its selection-coverage denominator is 3,355 expected references, including intentional ambiguities. Precision is correct SKU **and** quantity among automatic selections. A pending output row can represent a necessary clarification, an unnecessary hold or an unresolved/extra parser output, so pending counts need not equal the sum of scored clarification counts.

| Measure | V2.1 | Literal | Normalized | Discriminated |
|---|---:|---:|---:|---:|
| Customer-style strict | 329/500 | 422/500 | 423/500 | 329/500 |
| Ordinary French | 71/100 | 87/100 | 87/100 | 71/100 |
| Ordinary Darija | 63/100 | 87/100 | 87/100 | 63/100 |
| Mixed French–Darija | 68/100 | 89/100 | 89/100 | 68/100 |
| Automatic selection coverage | 2,944/3,355 | 3,178/3,355 | 3,179/3,355 | 2,944/3,355 |
| Correct automatic selections | 2,944 | 3,178 | 3,179 | 2,944 |
| Observed selection precision | 100% | 100% | 100% | 100% |
| Wrong automatic selection cases | 0 | 0 | 0 | 0 |
| Necessary clarifications detected | 63/66 | 63/66 | 63/66 | 63/66 |
| Unnecessary clarifications | 301 | 67 | 66 | 301 |
| Pending output references | 390 | 156 | 155 | 390 |
| Long-order strict | 1/45 | 27/45 | 28/45 | 1/45 |
| Long-order mention preservation | 2,000/2,000 | 2,000/2,000 | 2,000/2,000 | 2,000/2,000 |
| Long-order quantity binding | 2,000/2,000 | 2,000/2,000 | 2,000/2,000 | 2,000/2,000 |
| Long-order pending output references | 178 | 30 | 29 | 178 |

The literal policy averaged 0.67 pending references per long order, down from 3.96. It left 21 orders with zero pending references, 18 with one, and six with two. Some orders with pending references pass strict scoring because the pending status is the expected ambiguity behavior. All six required long-order clarifications were detected by each policy. First-pass product candidate recall remained 1,999/2,000 on long orders.

## Historical capabilities and transfer

| Suite | V2.1 | Literal V2.2 | Normalized V2.2 | Discriminated V2.2 |
|---|---:|---:|---:|---:|
| Historical development | 120/320 | 120/320 | 120/320 | 120/320 |
| Older held-out | 10/80 | 10/80 | 10/80 | 10/80 |
| Prior V2 transfer probes | 8/12 | 9/12 | 9/12 | 8/12 |
| Prior Darija wording probes | 7/9 | 7/9 | 7/9 | 7/9 |
| New synthetic resolution controls | 4/8 | 6/8 | 6/8 | 4/8 |

The previous V1 historical scores of 190/320 and 16/80 are still higher. The unchanged historical scorers found zero unexpected automatic SKUs on plain cases and zero automatic selections on no-order cases for these arms. These counters cover the historical scorer’s supported safety cases. Its failure tags overlap. The 200 development failures included 93 cases with an absent expected SKU, 81 with compound intent or directives, 21 with missing or incorrect quantities for retrieved products, and 14 with fewer parsed rows. In the 70 older failures, the corresponding counts were 40, 41, 3 and 3. Exact-title eligibility alone left these gaps. Historic contextual substitution remains a concrete safety gap. All arms retained the existing 1 ml selection after the unhandled “beddel liya b 0.5 ml, nafs lquantité” in the separate wording controls.

The new controls cover a full title, misspelling, exact duplicate titles, a close volume variant, a detached conflicting volume, a promotional pack, dimensions and a 20-reference order. The guarded literal policy gained the full-title and long-order controls. The approximation stayed pending but missed required alternatives. The detached conflict stayed pending but remained incomplete. Zero wrong automatic selections were observed on these eight controls after the guard. The prior transfer set is comparative and the new controls are synthetic. See the [blind and assisted evaluation protocol](ENGINE_V22_BLIND_EVALUATION.md). Blind and final assisted accuracy are unmeasured without independent employee evidence.

## Recommendation and reproduction

Carry forward the **guarded literal policy** as the offline candidate. The broader normalization gained one case on the comparative set and can erase title distinctions. The all-rivals policy left the restrictive coverage in place. Keep duplicate, equivalent and context-dependent choices pending. Before considering live adoption, verify the policy blind and recover context-dependent replacement and correction handling. Test approved aliases and visual evidence separately against labelled source constraints.

Replay locally with `PYTHONPATH=.:tests python3 -B tests/product_resolution_eval.py` and `PYTHONPATH=.:tests python3 -B tests/product_resolution_controls.py`. See [metrics](../output/engine-v22/summary.json), [the per-case policy replay](../output/engine-v22/cases.jsonl), [all 1,980 audited references](../output/engine-v22/long-reference-audit.jsonl) and [the new synthetic controls](../output/engine-v22/synthetic-controls.jsonl).

The supplied SKU/Name import matched the existing catalogue digest and retained 16,159 active SKUs. The full 101-test Python suite, catalogue benchmark, JavaScript syntax check, and diff check passed. The experiment performs read-only local interpretation. It made no paid calls or production changes.
