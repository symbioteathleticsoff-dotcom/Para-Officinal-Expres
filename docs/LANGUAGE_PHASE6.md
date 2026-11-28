# Phase 6 product intentions and controlled AI comparison

## Checkpoint and architecture

The Phase 5 checkpoint is `output/phase6/phase5-source.tar.gz`, SHA-256 `f95c084bd091f39e5ea6c427f230daa70af0b821957fcf11a1c6b92ca9373978`. It contains source and fixtures. Extract it separately and reimport the original CSV. SQLite data remains in the existing workspace, outside the archive.

`DraftState` now distinguishes a product intention from an informational or unresolved edit note. Product intentions have stable IDs within a request, retain source phrases, hold unknown or known quantities independently of candidates, and record the scope and result of applied edits. A uniquely targeted unresolved product can receive a quantity change or cancellation. Ambiguous targets, notes, cancelled items and invalid deltas are rejected or held for review. A constraint can attach a condition or invalidate obsolete candidates without creating a selected SKU. Refinement stores the revised description and retains the original and edit source for review.

The browser uses an explicit catalogue choice and valid quantity before posting a draft line. Unknown products remain unselectable. The remaining bulk text now retains correction expressions when a different line enters the draft, so an unresolved quantity can be reconstructed after reload. The server retains its independent SKU and quantity validation. No confirmation or order is triggered by interpretation. In optional hybrid mode, a disagreeing proposal does not replace the local projection. The diagnostic response can retain the alternative separately. Deterministic mode remains the default.

## Replay and exact projection

The replay used all 113 retained structured proposals from the Phase 5 ledger, with the same Phase 4 scoring definitions and catalogue. It made no provider calls. Of 120 historical attempts, 105 completed the AI route and eight additional proposals were retained even though projection fell back. The other seven lacked a replayable proposal.

| Historical fallback | Models replayed | Phase 6 result |
|---|---|---|
| H020, Sterifil dimension and total correction | Sol, Terra, Luna | All preserve the corrected quantity 4. Terra proposed an add with no candidates. Sol and Luna retain clarification. No verified SKU is projected. |
| H027, Novobac shelf and reserve quantities | Sol, Luna | Both preserve 10 units. Sol's description retained shelf prose and has no candidates. Luna retrieves SKU 2102 but the original local condition still prevents selection. |
| H030, CeraVe pack and count | Sol, Terra, Luna | All preserve count 2 on a pending pack intention. No remote SKU is projected. The old deterministic fallback passed this fixture, so losing that fallback is an end-to-end regression in forced-AI mode. |


| Model | Retained proposals | Executed before → after | Quantity/intent passes before → after | Exact order passes before → after |
|---|---:|---:|---:|---:|
| Sol | 38 | 35 → 38 | 29 → 29 | 28 → 27 |
| Terra | 37 | 35 → 37 | 31 → 31 | 28 → 27 |
| Luna | 38 | 35 → 38 | 20 → 19 | 17 → 17 |

The counts above are the replay's actual 113 stored proposals. Eight reproduced fallbacks cease at the execution stage; the other seven historical paid attempts lacked replayable proposals. The Phase 5 report's earlier 9/6 split was incorrect. Eliminating execution errors did not improve exact order accuracy. Current forced-AI replay should not be treated as a release candidate. The source phrases, operations, prior diagnostic, new product intentions and expected resolution are in `output/phase6/replayed-proposals.jsonl`.

## Instructions, schema and retrieval

The original prompt coupled one operation to each presegmented fragment and did not explicitly direct the model to retain count edits on an unknown product. The experimental prompt clarifies code-switching, spoken quantity scope, dimensions, pack counts, brand preservation, questions, and earlier unresolved mentions. Schema v2 adds three validated contextual constraint operations using existing typed fields. It keeps the one-operation-per-fragment rule to preserve coverage. Revised prompt and schema are independent experiment variables and do not change the unconfigured runtime provider contract. Multi-operation fragments and recovery of the seven historically missing provider envelopes remain outside replay.

Candidate recovery now ignores the label “dimensions” when the query supplies two explicit dimensions and the strict lookup fails. Both dimensions remain mandatory, and recovered candidates require manual review. This recovers the intended Sediplast reference in the Luna H003 replay. It did not increase aggregate development recall. The 118 enrichment rows had **zero review decisions**. They remain proposed numeric facts and did not enter ranking.

| Local regression metric | Before | Phase 6 |
|---|---:|---:|
| 40-case quantity/intent · exact projection | 35/40 · 33/40 | 35/40 · 33/40 |
| Development full passes | 181/320 | 181/320 |
| Expected SKU in candidates | 276/318 | 276/318 |
| Expected SKU/quantity recovered | 269/318 | 269/318 |
| Ambiguity detected | 26/37 | 26/37 |
| Wrong SKU / quantity preselection on comparable cases | 0 / 0 | 0 / 0 |

The known name-based local order sizes 1, 5, 10, 20, 50 and 100 preserved all rows and quantities. Positional candidate recall was 1, 5, 9, 19, 45 and 76 respectively. Median local time ranged from 2.42 ms for one line to 606.20 ms for 100. These timings include retrieval. Chromium verified **3 unresolved CeraVe, 7 resolved Cystiphane**, only Cystiphane in the draft, and the CeraVe correction reconstructed after refresh. All 36 automated tests passed, including atomic attempt/budget ceilings and a strict measurement-negative test.

## Human review

The existing 155-case review queue remains intact. The local workflow shows the original request, candidates and prior opinions. It appends attributable decisions with interpretation, explicit or unknown quantity, exact candidate SKUs and reviewer notes. Run `PYTHONPATH=. python3 -B tests/fixture_review.py` for progress and append a case ID to inspect it. Run with `--decision approve|revise|ambiguous|clarify`, `--reviewer`, `--meaning`, `--notes`, and optional `--quantity`, `--quantity-unknown` and repeated `--candidate` to record a decision. No employee decisions were entered during this phase. This is a CLI workflow, not an authenticated employee portal.

## Approved experiment, currently credential-blocked

The frozen six-case matrix contains F064, H020, H027, H030, M013 and a new unresolved CeraVe/Cystiphane request. Five arms produce **30 planned first attempts**, with retries disabled. Terra baseline versus revised Terra low isolates instructions. Terra low versus medium holds instructions and schema fixed. Revised Terra low versus schema v2 isolates schema. Sol low versus Terra low compares models on the same revised instructions. Results distinguish valid model projection, deterministic fallback and exact order. This is diagnostic development work, not a fresh blind evaluation.

At assumed Standard token usage of 600 input / 400 output per low arm, and 600 / 650 for Terra-medium, the planned comparison is approximately **$0.1011**. This is a planning estimate. Concurrency-safe database admission counts all actual attempts and reserves estimated cost against the separately scoped **32-attempt and $0.50** limits as well as the existing daily, monthly and rate limits. Retry count is zero. The runner will stop at an access or admission failure. The implementation and fixture checksums are in `output/phase6/frozen.sha256`.

**Genuine Phase 6 requests: 0. Tokens and expenditure: 0.** Starting the approved runner reached its configuration check and stopped because the Codex environment lacks `OPENAI_API_KEY`. No model or reasoning-effort result was fabricated. The pre-existing Terminal session can start the capped experiment without sharing its key:

```zsh
cd /Users/youssefmahir/Downloads/paraofficinal
shasum -a 256 -c output/phase6/frozen.sha256
EXPRESS_INTERPRETATION_MODE=ai PYTHONPATH=. python3 -B tests/phase6_experiment.py --live
```

Prioritize the paid comparison, review which catalogue constraints are actually supported by source data, and follow with a genuinely blind sample. The local sandbox remains disconnected from production WordPress and Atlascom, and only simulated orders are supported.
