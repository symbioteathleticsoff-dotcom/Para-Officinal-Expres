# Phase 7 intelligent resolution and product accuracy

## Checkpoint and evidence

The Phase 6 source checkpoint is `output/phase7/phase6-source.tar.gz`, SHA-256 `d616f3f3eddd7c7cc55fbc016cad167be73fde4ac88a27affea41d7d45cd2438`. It excludes the local database, logs and secrets. Extract it to a new directory and import the original CSV to recover the old normalization and app code. The catalogue and original fixtures remain unchanged in the current workspace.

The Phase 6 log and its linked SQLite sessions supplied 30 metered attempts. The audit reproduced **9 exact end-to-end passes, 11 fallbacks and $0.054620 estimated spend**. No additional paid request was made in Phase 7. All outcomes are from a deliberately difficult, previously seen set.

| Arm | Quantity and intent, including fallback | Exact, including fallback | Fallback | Genuine exact |
|---|---:|---:|---:|---:|
| Terra control | 2/6 | 2/6 | 2/6 | 1 |
| Terra revised prompt | 4/6 | 2/6 | 3/6 | 1 |
| Terra medium | 3/6 | 2/6 | 3/6 | 1 |
| Terra revised schema | 4/6 | 2/6 | 2/6 | 1 |
| Sol revised prompt | 2/6 | 1/6 | 1/6 | 1 |

The strict evaluator is unchanged. “Exact” includes the projected SKU/quantity set and case-specific safe outcomes. A recognized intent, unresolved product, or deterministic fallback does not count as an AI exact pass. The 19 accepted structured proposals are retained with case evidence and offline replay in `output/phase7/live-audit.jsonl`. The other 11 requests did not retain raw rejected payloads.

## Case-level findings

- **H030:** Every revised arm separated the pack description from the later count, used ADD followed by SET to 2, and retrieved the unique matching mini-dose pack. The control chose CLARIFY and preserved the count but could not project a SKU.
- **H020:** Terra revised low and Terra revised schema preserved the intended count of four. The model description was simply “bande de gaze”. Numeric attributes recovered the 3 m × 7 cm constraint but could not restore the omitted Sterifil brand, leaving two candidates.
- **H027:** Accepted Terra control and Sol proposals recognized 6 + 4. Both recorded shelf/reserve wording as conditions, which made the projected intention non-actionable. Terra included shelf prose in the query and returned no candidate. Sol used generic “savons” and retrieved a broad set. Three other arms hit the ADD validator.
- **F064:** Four schema-v1 arms failed the earlier-target/count rule. Schema v2 expressed the exclusion as a separate operation, but its ADD said only “soin de nuit”, omitting Eucerin and Anti-Pigment. The executor invalidated the original candidate set when applying the exclusion and retained a pending product. That is valid structure with incomplete product identification.
- **M013:** Four arms fell back to a correct local total of five. Sol's accepted ADD and INCREMENT also produced five, but ADD reduced “savon Novobac” to “savon”. Retrieval became broad and the local disagreement guard blocked projection.
- **P601:** Control kept CeraVe and Cystiphane. All revised arms kept the 3/7 quantities but generated generic “gel” and “lotion”. The local disagreement guard held those candidates for review. The loss was product grounding, not count arithmetic.

Seven rejected responses failed `invalid_add_operation` and four failed `edit_requires_an_earlier_target_and_explicit_count`. The archived stage/code is evidence of the rule, but the missing payload cannot establish which alternative in the rule fired. The validator now logs distinct source-indexed reasons for an ADD with a target, an ADD with zero quantity, an edit with no target and an edit with no count. Unknown quantities on genuine product intentions and contextual edits on valid pending intentions remain supported. No validation rule was relaxed.

## Catalogue retrieval

The 42 missing expected SKUs from the pre-change development run are recorded in `output/phase7/retrieval-misses.jsonl` with customer wording, extracted intentions, normalized queries, numeric roles, expected catalogue names, candidates and full current-index ranks. The matrix labels three recovered, five currently discoverable outside the original candidate set, 13 with an unreviewed semantic oracle and no match, and 21 absent from retrieval for the extracted queries. These are evidence categories, not final claims about the customer's intended SKU. A full-rank match outside the original candidate list can also indicate a projection/filter difference. Unreviewed fixtures remain in the overall denominator.

Two bounded improvements account for the three recovered expectations. Catalogue normalization recognizes French elision corrupted as `L4` or `D4` before a word, seen in four original names including Arnixx. The source names remain unchanged. For a query that has two explicit dimensions and an otherwise unmatched trailing integer, the second pass keeps both dimensions and tests whether the integer is an order count. It retains the proposed quantity and requires manual choice. An incompatible dimension remains a miss.

| Development cases | Before full pass | After full pass |
|---|---:|---:|
| Darija | 66/80 | 66/80 |
| Mixed | 43/80 | 44/80 |
| French | 54/80 | 55/80 |
| Advanced | 18/80 | 18/80 |
| All | 181/320 | 183/320 |

| Safety and retrieval metric | Before | After |
|---|---:|---:|
| Expected SKU retrieved | 276/318 | 279/318 |
| Expected SKU and quantity recovered | 269/318 | 272/318 |
| Explicit ambiguity cases detected | 26/37 | 26/37 |
| Wrong automatic SKU or quantity on comparable cases | 0 | 0 |
| Cases with at least one manual-review indicator | 138/320 | 136/320 |
| Warm in-process median / P95 | 4.33 / 12.37 ms | 4.54 / 17.16 ms |

On the separate known 40-case projection set, exact projected orders improved 33 → 35. The projection scorer evaluates an eligible sole candidate after possible manual choice. The dimension-count recovery is not an automatic preselection or a strict full-case pass. Employee-reviewed fixture score is unavailable because no employee decisions have been entered. Price, stock and verified product imagery were unavailable in the source.

## Targeted assistance

The offline proposal contract includes a stable target ID, nearby original order context, the known quantity and a small set of already retrieved real catalogue candidates. Locally resolved and confirmed lines and parked conditions are outside its scope. The verifier will only offer an existing candidate at the unchanged known quantity and mark the hint for manual review. This deliberately excludes open-ended SKU invention and does not imply that one fragment is enough to resolve a cross-reference.

The Phase 6 archive produced no source-aligned, actionable singleton for unresolved lines under those criteria. This replay is an eligibility test, not a targeted-model benchmark, so it establishes no accuracy uplift. No auto-routing or endpoint that sends this packet to a provider was activated. First review the missing-attribute cases with staff and measure whether the question fixes are useful locally. If review establishes a specific hypothesis, an eight-request Terra experiment at an estimated $0.0168 before retries can compare a focused question with local evidence. The estimate assumes 600 input and 300 output tokens per request at the rates used previously. A paid run requires separate approval.

## Customer resolution and employee review

The order review now groups identified references, requests to clarify, quantities to confirm and missing references. It keeps the original wording visible. The candidate list displays real catalogue names with differing text highlighted, including whatever format details are present in the name. Ambiguity is never auto-selected. Ordinary missing or ambiguous items can be searched and replaced against the local catalogue. Conditions and other blocking safety states still require clarification. Quantity edits, postponed rows, removals and unresolved text are independent of the confirmed lines. Postponed quantities persist in workspace state and survive a refresh. Only an explicit add action with a valid SKU and quantity changes the cart.

The internal fixture page at `/internal/fixture-review` is opt-in via `EXPRESS_FIXTURE_REVIEW=1`. It shows the original case, expected SKU/quantity, current measured interpretation when available, candidates, disagreement notes and decision history. It supports correct/incorrect oracle, multiple acceptable products, insufficient information, quantity clarification and missing catalogue product. Decisions are append-only with an assessment version, identified reviewer and timestamp. Existing historical entries remain readable. Candidate SKUs must match the visible catalogue exactly. The page is intended for trusted loopback access. Reviewer names are self-reported, and the prototype has no production staff authentication. No reviewed case was removed or changed.

## Browser checks and limitations

Chromium at 1440 × 900 and 390 × 844 exercised the same four-line script. It resolved three references for seven units using manual search and direct quantity edits, postponed the fourth, and verified it stayed unselected after reload. The final script took 11 desktop interactions and 12 mobile interactions, including opening the mobile draft drawer, plus three follow-up actions after reload. It also verified the employee review page. The 100-reference order showed all 100 source rows and 690 correct units in the interface.

These are automated workflow measurements. They establish interaction counts, preservation and achievable completion for a known task. They do not measure human task time or the rate of human assistance in real orders. The 136/320 figure measures flags requiring review in the synthetic suite. The app has 41 passing automated tests. It remains a local simulated system and is not ready for production.
