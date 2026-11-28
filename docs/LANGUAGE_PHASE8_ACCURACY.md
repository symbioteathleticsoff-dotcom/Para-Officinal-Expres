# Phase 8 — Order and product accuracy

## Checkpoint and scope

The recoverable source checkpoint is `output/phase8/source-before-phase8.tar.gz` with SHA-256 `fb88280766948d12b007b4ba23800bae80ebe8756220f5bf9bb0ae9441b6b21e`. Extract it separately and import the original catalogue CSV to reproduce the starting implementation. The checkpoint excludes credentials, workspace data, and benchmark output. The active catalogue has 16,159 references, including original names and zero-prefixed SKUs. Ordering remained deterministic by default. There were zero paid API requests, zero production connections, and zero real orders in this phase.

## Full development benchmark

The unchanged Phase 7 strict scorer ran against all 320 development cases. The baseline and after observations are in `output/phase8/baseline.jsonl` and `output/phase8/after.jsonl`. The supplied fixtures, oracles, and hold-out data were preserved.

| Metric | Phase 7 reproduced | Phase 8 |
|---|---:|---:|
| Strict passes | 183/320 | 186/320 |
| Darija | 66/80 | 68/80 |
| Mixed French–Darija | 44/80 | 44/80 |
| French | 55/80 | 55/80 |
| Advanced | 18/80 | 19/80 |
| Expected SKU in displayed candidates | 279/318 | 282/318 |
| Expected SKU and quantity recovered | 272/318 | 279/318 |
| Explicit ambiguity detected by the scorer | 26/37 | 26/37 |
| Wrong automatic SKU or quantity on comparable plain cases | 0 | 0 |
| Automatic selection on scored information-only cases | 0/13 | 0/13 |
| Plain-case missing-row lower bound | 2 | 2 |
| Warm parser median / P95 | 4.96 / 17.25 ms | 4.19 / 13.19 ms |

Quantity recovery includes product alignment and the expected unknown quantities. The score does not isolate all unambiguous quantities independently of SKU recovery. The plain-case missing-row calculation measures count deficits and cannot establish that the preserved rows correspond to every original product. Timing comes from individual local runs and includes machine load variation. It does not establish a speedup.

The unflagged development subset improved from 177/235 to 180/235. The 85 semantic-review-flagged fixtures remained at 6/85. Strict passes on ambiguity cases stayed at 1/37. The scorer needs exactly the expected ambiguity outcome for a strict pass and marks a broader set as detected ambiguity. The employee-verified and independent blind sets remain unscored because no reviewed judgements or independent reviewed expressions were supplied. Fresh synthetic paraphrases are regression coverage, with no representative-accuracy claim.

## Failure analysis

The full [failure matrix](../output/phase8/failure-matrix.jsonl) contains every baseline nonpass, 137 cases in total. It retains customer wording, strict grade, fixture flags, expected catalogue names and identifiers, parsed spans and counts, explicit numeric attributes, normalized queries, candidates in rank order, and proposed diagnostic actions. Product-level rows flag 39 missing references and seven count or contextual discrepancies where a displayed candidate is present. Case-level labels are the first **observable** divergence or blocker. Multiple stage hypotheses can apply. A candidate appearing under another product's query cannot establish correct segmentation or ranking for that intended product.

| Case-level classification | Cases |
|---|---:|
| Fixture requires semantic review | 79 |
| Intent, constraints or final projection require review | 37 |
| Retrieval or missing query terms | 19 |
| Quantity or contextual scope | 1 |
| Ranking or query repair | 1 |

At the reference level, 4 of the 39 missing entries appeared within depth 20 of the existing lookup on at least one extracted query. The other 35 had evidence only from broader retrieval. Examples illustrate why that distinction matters.

- **D028 and D029** retained the product words but also included the trailing count and pronoun in the search query. A named product followed by an explicit quantity clause now separates those roles.
- **H022** lost the scope of the shared quantity and included `chaque` in the product query. The parser now recognizes a shared count before an explicit colon-delimited list. A conflicting item count or contextual operation prevents applying the shared default.
- **M045 and F009** exposed unsafe discrete counts on directive-bearing fixtures. The former selected 10 from a range and the latter selected exactly 100 from an approximation. Both now keep the product and leave the count open. The strict scores for those cases stay partial. These errors were outside Phase 7's comparable plain-case safety metric.
- **D044, D079, F080** contain elliptical format references to a previous product. Search can surface a 500 ml candidate given a bare format, but that does not establish the correct brand or range. The next evaluation should score linking to the earlier intention explicitly.
- **H020, H037** mix purchase counts with medical supply dimensions or paired concentrations. A broad ranker surfaced expected products despite unresolved operation scope. Replacing the current result with the broad top hit would bypass the count and edit problem.
- **M079 and M080** involve pack conversion and business intent. The preserved quantity can refer to masks rather than boxes. An integer pack conversion or an incomplete pack requires an explicit ordering decision. The catalogue name alone does not provide one.
- **H097 and H098** have compound large-order expectations with grading directives that require human/oracle review. A dedicated size test measures the 100 lines separately. Their original fixtures were preserved.

The matrix makes spelling, brand loss, quantity, segmentation, and retrieval evidence independently inspectable. It does not assign a causal diagnosis to every disputed row where the customer's intended referent is unknown. None of the original strict passes regressed. The three new strict passes were D028, D029, and H022.

## Controlled retrieval comparison

Each technique saw the same frozen Phase 7 extracted queries and all 16,159 active names. Candidate scoring uses the best rank of an expected SKU across the queries in its case. This measures case-level catalogue availability. It can credit an accidental cross-line hit, including on elliptical or contradictory requests. It does not measure auto-selection or line-aligned product resolution. Ranking controls were the 151 single-query, single-target cases where the baseline displayed the expected reference alone. A different first rank on this cohort is a noise proxy. It does not establish precision on unresolved requests.

| Technique | R@1 | R@3 | R@5 | R@10 | R@20 | MRR@20 | Other first rank on controls | Median / P95 per query |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase 7 displayed | 277 | 279 | 279 | 279 | 279 | .874 | 0/151 | Recorded in full parser time |
| Existing lexical lookup | 277 | 279 | 279 | 279 | 283 | .874 | 0/151 | 2.406 / 7.577 ms |
| SQLite FTS5 BM25 with token OR | 296 | 316 | 317 | 318 | 318 | .958 | 0/151 | 0.505 / 2.565 ms |
| Character-trigram BM25 | 287 | 314 | 317 | 317 | 317 | .946 | 12/151 | 4.190 / 15.133 ms |
| Lexical, BM25 and trigram rank fusion | 300 | 314 | 318 | 318 | 318 | .967 | 0/151 | 8.134 / 22.883 ms |
| Rank fusion with typed numeric filtering | 297 | 307 | 308 | 308 | 309 | .950 | 0/151 | 8.194 / 22.989 ms |

All recall counts use denominator 318. The complete in-memory catalogue and experimental indexes took 0.533 seconds to construct locally. Fusion adds channel cost. SQLite and the Python retrieval harness run locally with no metered API expense. No concurrency, resident-memory or production-capacity benchmark was performed. The direct-SKU catalogue test returned all 16,159 at rank one. Its separate synthetic deletion experiment found fuzzy lookup improved R@1 from 88.35% to 93.93%, with a P95 of 15.485 ms versus 4.398 ms.

SQLite FTS5 offers locally maintainable lexical retrieval. Reciprocal rank fusion combines ranked result lists without a shared score scale. Multilingual E5 and BGE-M3 are viable offline research candidates, but the published multilingual scores do not establish accuracy on short Moroccan product phrases, spelling variants or tightly constrained pharmacy catalogue variants. Dense and cross-encoder strategies were researched and left unbenchmarked. [SQLite FTS5 documentation](https://www.sqlite.org/fts5.html), [reciprocal rank fusion paper](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf), [Multilingual E5 technical report](https://arxiv.org/abs/2402.05672), [Arabic–English domain retrieval research](https://aclanthology.org/2025.arabicnlp-main.6/).

On 50 synthetic queries with a volume absent from the entire catalogue, unfiltered BM25, character search, and fusion returned candidates on all 50. Existing lexical lookup and typed-filtered fusion returned none. This control confirms that broad retrieval alone cannot enforce requested attributes.

BM25 is the first candidate for a bounded, review-only retrieval expansion. It gained 38 top-five hits against the already displayed candidate set and was faster than the other measured broad variants. Fusion gained only one more at depth five and cost substantially more per query. Broad retrieval stays offline until review establishes line-aligned precision on ambiguous descriptions, contradictions, and negative controls. The ordering route retains the current ranking and display limits.

## Catalogue knowledge and constraints

The controlled enrichment test used 118 cached, source-hash-checked name extractions from six product groups. Ninety-eight had testable numeric attributes. Each paired query masked the typed values from search terms, then applied the cached values to candidate filtering. At depth five the correct reference was present in 98/98 unfiltered queries and 97/98 constrained queries. Other candidates fell from 392 to 287. The filter removed one expected reference. This estimates the potential to reduce variant confusion on synthetic name-derived queries. It is neither an external enrichment test nor customer-facing accuracy. There are zero approved extraction versions. External manufacturer data, images, colour, ingredients and pack claims were left unverified.

The opt-in fixture review form now stores reviewed aliases, identifying characteristics, and whether clarification was required. Entries are versioned, append-only decisions. An alias can be recorded only against one active reference, with identifying evidence and an explicit decision that clarification was unnecessary. Aliases remain in employee review and are isolated from live search. There are zero employee decisions in the local store. The next publication step needs alias collision checks, source revision binding, and separate approval evidence. Reviewers can compare the original wording and expected SKU with the output and use the existing decisions for ambiguity, catalogue absence, or unclear quantity. Human review is essential for partial names, phonetic variants, packaging appearance, and cases that suggest more than one real catalogue item.

The brand guard improved offline downstream projection on the same archived proposals. Across the 19 retained proposals from the difficult Phase 6 run, quantity/intent passes moved from 11 to 12 and exact projections from 5 to 8. H020 recovered the Sterifil reference in two configurations. M013 recovered Novobac. P601 stayed inexact because a known brand did not establish the intended CeraVe variant. A separate 113-response historical archive moved from 77 to 84 quantity/intent passes and 72 to 79 exact projections. These are archive replays and preserve the original proposal responses. They measure deterministic integration improvement. They do not establish model accuracy on new inputs or change the deterministic default.


## Text interpretation and safety

The quantity grammar supports explicit named-product count clauses, colon-scoped shared quantities, and abstention for ranges or approximate counts. Tests combine Arabic digits, Darija number words, French words, and half-millilitre expressions. `3tini 3 seringues BD noss ml` yields 3 units of a 0.5 ml SKU. Explicit equivalent volume units are normalized for follow-ups. A conversation can refine the same pending Uriage intention using `100 cl`, `1 litre`, or `1000 ml`, retaining the original text, identifier, and quantity. The catalogue reference remains subject to review. A colour inferred from colloquial wording remains unverified.

Known explicit source brand or product-range tokens are carried into provider-rewrite lookup and checked against candidate name tokens. A rewrite from Uriage to Bioderma cannot silently substitute a Bioderma result. This guard covers a bounded registry verified against current catalogue tokens. It does not establish universal manufacturer identity, or normalize every transliteration. Source numeric roles are carried into lookup and validated by the matcher. Typed filtering was evaluated separately because normalization lacks uniform coverage for packs, compound dimensions, and poorly labelled attributes. Approximate source quantities are kept open when replayed add proposals contain a discrete count.

Text conversation applies named changes to existing intention IDs and stores before/after operation evidence. An unscoped addition with multiple possible targets leaves their quantities untouched. Conditions, questions and exclusions cannot be unlocked through a format answer or manual search. A completion message opens the review path. A valid reference and explicit quantity still require the existing customer action before entering the cart and the existing confirmation before a simulated order can be created.

## Automated and Chromium verification

- The local suite passed 48 tests. This includes the earlier regression tests plus new cases for approximate counts, conflicting scopes, source brand grounding, stable text corrections, ambiguity and format clarification, and alias evidence validation.
- Chromium at 1440 × 900 and 390 × 844 sent the separate Darija messages and obtained 8 Novobac and 7 Cystiphane. The ambiguous increment did not change those quantities. Pending entries and identifiers survived reload. On desktop an isolated follow-up of `100 cl` recovered the expected Uriage candidate without adding anything to the cart.
- The archived 100-line natural-name order retained 100 quantities and 690 units both in-process and in Chromium. Chromium recovered all 100 intentions after refresh. Only 77/100 expected SKUs were present in the in-process candidate lists. The measured in-process interpretation took about 615 ms in a single run. This is preservation with unresolved product identification. No simulated confirmation was needed for this test.
- The catalogue import validated every source record. The repository search benchmark, Node syntax checks, and `git diff --check` passed.

Local application at [127.0.0.1:8010](http://127.0.0.1:8010/). Employee fixture review at [127.0.0.1:8010/internal/fixture-review](http://127.0.0.1:8010/internal/fixture-review).

## Next evaluation and limits

No paid experiment is proposed until an employee-reviewed line-aligned set exists. The next local evaluation should label the 39 Phase 7 retrieval misses, record explicit attributes and source spans, and add counterexamples for similar names with incompatible brands, tint, quantities and pack size. Run strict lexical and review-only BM25 on that set before exposing alternatives. Keep independently collected conversations blind until the design is fixed. Score assisted identification separately and measure employee interventions, unresolved lines, and observed preparation time. Then, if studied, compare a targeted AI normalization or clarification proposal against the local approach using the same verified constraints and candidate list. A paid test would require a specific hypothesis, request count, a cost estimate and separate approval.

The development results remain below the acceptance targets. The 99% verified candidate recall and quantity targets, 95% strict first-pass target, and final assisted correctness objective remain unverified. The scorer cannot prove zero dropped lines or zero inappropriate selections across possible future requests. Additional risks are unsupported contextual quantities, mixed-language disfluencies and phonetic aliases, missing product metadata, and documented fixture uncertainty.

## Reproduction

```sh
python3 -B catalogue.py ../wc-product-export-25-11-2026-1795628925859.csv
PYTHONPATH=. python3 -B tests/language_qa.py development output/phase8/after.jsonl --oracle tests/fixtures/natural-language-oracle-v2.jsonl
PYTHONPATH=. python3 -B tests/phase8_accuracy.py output/phase8/baseline.jsonl output/phase8/failure-matrix.jsonl
PYTHONPATH=. python3 -B tests/phase8_enrichment.py
python3 -B -m unittest -v
python3 -B benchmark.py
node --check web/app.js
EXPRESS_INTERPRETATION_MODE=deterministic EXPRESS_FIXTURE_REVIEW=1 python3 -B server.py --port 8010
```

With Playwright installed, run `EXPRESS_URL=http://127.0.0.1:8010 node tests/phase8-text.browser.cjs` in another shell. The Chromium test derives the natural-name list from the first 100 product lines of H098 in the existing oracle. `tests/phase8_replay.py` reads archived structured responses from standard input and uses an in-process replay provider.
