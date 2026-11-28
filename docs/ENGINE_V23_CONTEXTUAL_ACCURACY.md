# Engine V2.3 contextual accuracy

V1 remains live. V2.3 is an independent, offline interpretation experiment. It reuses the enhanced lattice and V2.2’s guarded literal projection. It does not route entire orders to V1. The resolver, older engines, frozen evaluation definitions, catalogue data and learning store were not edited.

## Checkpoint

The [V2.2 checkpoint](../output/engine-v23/v22-checkpoint.tar.gz) contains the Python sources, tests, migrations, frozen suites and V2.2 reports and replay outputs. Its [SHA-256 manifest](../output/engine-v23/checkpoint.sha256) also records the separate supplied SKU/Name export. Restore by extracting into a clean directory, importing that export into the local catalogue, and running the original V2.1 and V2.2 evaluation scripts. The checkpoint excludes the local database, customer sessions, media and credentials.

## Contextual operations

V2.2 treated “beddel liya b 0.5 ml, nafs lquantité” after a 1 ml syringe request as a separate unresolved phrase, leaving the original syringe automatically selected. V2.3 gives supported French, Darija and Arabic-script edits explicit operation records. The record carries original source spans, the target intention’s initial span, the previously referenced product span, the before and after quantities, and the replacement SKU where applicable.

A named edit needs the same literal prior product wording. An omitted target needs exactly one prior active product intention. An exact replacement requires a unique full catalogue title. An elliptical volume replacement requires a literal previous title with exactly one explicit volume and a unique matching catalogue title after changing that volume alone. Both forms require the customer to explicitly retain the quantity. Duplicate or conflicting variants, missing quantities and ambiguous targets stay pending. Failed edits and substitutions don’t change quantities or product identities. Lattice-native named edits can retain the V2.2 literal selection where the pre-edit evidence proves the target.

The parser also recognizes an intrinsic exclusion in a narrow class of positive, literal catalogue titles, such as “sans parfum”. A full unique title, explicit count, single eligible candidate and absence of another negation or attached qualification are required. An incomplete query or other contextual negation keeps its review status. This gate applies only to the explicitly enumerated intrinsic attributes and keeps the original candidate and count.

The prototype works from a supplied transcript. The experimental evaluation passes only input text into each interpreter. It does not alter the live conversation service or maintain deployed cross-turn state.

## Complete V2.2 failure diagnosis

The [reference-level audit](../output/engine-v23/comparative-failure-audit.jsonl) covers all 78 failed orders, 1,316 expected references, 114 failing references and 26 orders with unaligned output rows. The counts below overlap. Alignment and catalogue evidence can locate failures but cannot establish an unannotated customer’s true correction target.

| Diagnostic | Failing references | Affected orders |
|---|---:|---:|
| Unnecessary clarification | 67 | 57 |
| Candidate present but ineligible | 56 | 47 |
| Expected intention unaligned | 47 | 25 |
| Expected exact title held | 43 | 38 |
| Singleton held for review | 30 | 25 |
| Operation present on a failing reference | 13 | 13 |
| Expected candidate absent from search | 11 | 11 |
| Explicit review guard | 7 | 3 |
| Duplicate or equivalent titles | 4 | 4 |
| Quantity mismatch on aligned reference | 4 | 4 |
| Genuine ambiguity failed strict scoring | 3 | 3 |
| Expected candidate ranked below another | 1 | 1 |

Thirty-two failed orders have multiple failing references. The audit also records unaligned outputs and flags conflicting displayed variants where catalogue metadata demonstrates a contradiction. An operation on a failing reference does not establish a wrong target. The inherited substitution control was independently diagnosed from the previous SKU, operation wording and catalogue volume variant.

The 18 remaining V2.2 long-order failures contain 1,040 references and 24 failing references. The V2.2 projection preserved all counts. Holding alignment and expected ambiguity fixed, the diagnostic oracles recover seven orders by supplying verified singleton selections, five by correcting eligibility, one by correcting ranking and one by restoring an eligible exact title. The combined projection recovers **14 of 18**, a theoretical long-order total of **41/45**. The unresolved Vichy candidate and equivalent Hartmann and Curaprox titles remain outside this projection. These are answer-assisted ceilings. They do not authorize automatic selection of the oracle SKU.

## Blind and assisted protocol

Run the local comparison with `PYTHONPATH=.:tests python3 -B tests/contextual_eval.py`. For a new sealed JSONL written by a custodian, pass `--sealed PATH --sha256 DIGEST`. The runner validates the fingerprint and uses the existing strict scorer. The synthetic transfer fixture was authored separately from comparative alignment labels and sealed before its final evaluation. It deliberately stresses contextual operations, some catalogue families outside the preceding controls, and contradictory or underspecified targets.

Run `PYTHONPATH=.:tests python3 -B tests/contextual_assisted.py` to replay scripted responses against an isolated temporary SQLite database. Each first-pass result is scored independently. Explicit candidate selections require that the engine actually displayed the chosen SKU. Counts are validated per reference. A revised request can carry a clarified target or quantity. The runner calls the existing simulated confirmation adapter and verifies the saved SKU and quantity snapshot. It does not score an incomplete draft as assisted success or use the final cart as an input to interpretation. This local harness exercises final confirmation and scripted actions. It does not simulate browser events or obtain employee verification.

Authentic anonymized customer requests reviewed by staff were not available. Consequently employee-verified blind and assisted results are unmeasured. The [knowledge acquisition experiment](ENGINE_V23_KNOWLEDGE_EXPERIMENT.md) defines a review and holdout procedure for remaining constructions.

## Historical gaps and transfer

The paired audit retains the original V1, V2.2 and V2.3 projections for every historical case where V1 passed and V2.2 failed. Seventy development cases and six older cases met that condition. On those 70 development cases, V2.2 missed an expected SKU in 44, missed or misbound a quantity for a retrieved product in 17, produced too few rows in nine, and had two cases marked compound by the original scorer. Those tags overlap. In the six older cases the corresponding counts were three, one, zero and one.

The examples distinguish several capabilities that need different remedies. “Zidhom 2” and “deux autres du même produit” require referent and increment semantics. “Finalement zéro” is removal, and “inverse les quantités” requires two identified targets. Pack counts in “2 boîtes […] 10 unités chacune” must remain distinct from ordering quantity. Count omission and attachment in “2savons”, and Darija tokens such as “Sift lia”, require segmentation and lexical work before a contextual operation can apply. The new verified-target grammar covers only part of this space.

| New sealed synthetic transfer | V2.2 | V2.3 |
|---|---:|---:|
| Strict first pass | 3/12 | 8/12 |
| Final assisted simulated order | 3/12 | 10/12 |
| Correct automatic selections | 2/8 | 8/9 |
| Automatic selection coverage | 8/15 | 9/15 |
| Cases with wrong automatic selection | 6 | 1 |
| Necessary clarifications detected | 5/5 | 5/5 |
| Unnecessary clarifications | 2 | 0 |

The scripted assisted replay includes five interventions across twelve requests. Two are explicit candidate choices, one of which also supplies a missing quantity. Three are revised textual requests, including a target clarification and a spoken-style quantity correction submitted as text. A strict first-pass pass can include a required clarification, whereas assisted completion requires an exact persisted order. The remaining V2.3 wrong automatic choice occurs on “Reviens à deux pour [product]”. The prior quantity remains selected because this construction is unsupported. An Arabic-script contextual replacement with an Arabic comma remains pending safely. See [sealed synthetic scores](../output/engine-v23/sealed-d24470758525-summary.json) and [assisted outcomes](../output/engine-v23/synthetic-assisted.jsonl).

## Comparative results and pilot decision

| Frozen comparative metric | V2.2 | V2.3 |
|---|---:|---:|
| Strict complete-order accuracy | 422/500 | 452/500 |
| Ordinary French | 87/100 | 93/100 |
| Ordinary Darija | 87/100 | 93/100 |
| Mixed French–Darija | 89/100 | 92/100 |
| Complex orders | 75/100 | 89/100 |
| Difficult orders | 84/100 | 85/100 |
| Long-order strict accuracy | 27/45 | 35/45 |
| Long-order quantity binding and mention preservation | 2,000/2,000 | 2,000/2,000 |
| Automatic selection coverage | 3,178/3,355 | 3,214/3,355 |
| Wrong automatic selection cases | 0 | 0 |
| Selection precision on this suite | 100% | 100% |
| Necessary clarifications detected | 63/66 | 63/66 |
| Unnecessary clarifications | 67 | 31 |
| Long-order unnecessary clarifications | 24 | 10 |
| Historical development | 120/320 | 120/320 |
| Older held-out | 10/80 | 10/80 |
| Prior synthetic transfer | 9/12 | 10/12 |
| Prior Darija wording controls | 7/9 | 8/9 |

The comparative customer benchmark is 90.4% strict. Eleven additional passes came from retaining verified exact-title eligibility across named edits. A further nineteen passed with the intrinsic-attribute policy. The original 78 failures fell to 48. The diagnostic long-order ceiling of 41/45 remains above the measured 35/45. Review data or validated candidate evidence is still needed for the remaining cases.

V1 remains ahead on historical development and older cases at 190/320 and 16/80. None of the 76 V1-only historical passes were recovered. The paired data provides the next targets for attached counts, packaging, correction and plural scope.

**Pilot recommendation:** Keep V2.3 offline. The unresolved stale quantity on a synthetic correction, the historical accuracy gap and the absence of independently reviewed customer outcomes preclude a controlled customer pilot at this stage. The 500-case suite has informed development, so its zero observed wrong selections cannot establish safety on unseen requests.

All 106 regression tests, the catalogue benchmark, JavaScript syntax check and diff check passed. The catalogue contains 16,159 active SKU strings. All confirmations in the assisted replay were simulated in a temporary database. No paid calls or production changes occurred.
