# Phase 12 order interpretation and accuracy

## Checkpoint

The [Phase 11 source checkpoint](../output/phase12/phase11-source.tar.gz) has SHA-256 `306b9baeff0a442b7964783bb4082d2e0bb52cbd37443a435089737c041e7b9e`. The checkpoint excludes local stores, credentials and catalogue exports. Preflight independently verified the 200 pilot URL records against 198 on-disk content hashes. The current catalogue joins on exact string SKUs. Orders remain simulated and deterministic interpretation remains active.

## Architecture comparison

The existing engine normalizes and splits source text, extracts quantities and products and performs contextual edits using stable mentions. It interleaves catalogue candidate lookup with interpretation. That coupling creates false product candidates for clauses such as `pour le rayon`, despite a syntactically clear destination. English/French/Darija names, contextual assignments, and unstructured conditions still complicate generic token separation.

The diagnostic graph records redacted, normalized source spans, supported quantity spans, product expressions, explicit numeric attributes, conditional or negative state and operation targets when recognized. Two fragment spans could not be recovered from the normalized source because they contain transformed fragment text. It is an architectural probe using the existing grammar and operation recognizers, with no statistical training or new remote dependency. The scorer receives the same catalogue and fixtures.

| Architecture on the same 320 rows | Exact strict passes | Changed automatic selections |
|---|---:|---:|
| Phase 11 deterministic path | 188 | 0 |
| Deterministic path with graph-based allocation projection | 189 | 0 |

Only allocation projection was adopted. It preserves redundant allocations as source evidence attached to one named product when two or more distinct destinations sum exactly to the already stated quantity. An unequal sum, a named additional product or a pending constraint preserves the original requests. Both original and projected interpretations stay available in the diagnostic comparison. Median extra trace/projection time was about 0.06 ms in an offline pass. This does not quantify latency under concurrent customer load. [Architecture comparison](../output/phase12/graph-comparison.jsonl) · [summary](../output/phase12/graph-summary.json).

## Full comparable benchmark

| Measure | Before | After |
|---|---:|---:|
| Strict complete development cases | 188/320 | 189/320 |
| Expected reference in displayed candidates | 282/318 | 282/318 |
| SKU and quantity recovered | 279/318 | 279/318 |
| Explicit ambiguity detected | 26/37 | 26/37 |
| Wrong automatic selections on comparable plain cases | 0 | 0 |
| Automatic selections differing across all rows | 0 | 0 |
| Large-order requests / units | 100 / 690 | 100 / 690 |
| Large-order displayed expected SKUs | 88/100 | 88/100 |

The only improvement was H026. Its previously unchanged six units now remain one product intention, with the shelf and reserve clauses retained as evidence. The unchanged strict scorer evaluates exactly the same expected outputs. The new regression verifies a different product, an inconsistent sum, and an independently named product after a quantity clause. [Before](../output/phase12/before.jsonl) · [after](../output/phase12/after.jsonl) · [large order](../output/phase12/large-order.json).

## Oracle follow-up and limitations

Among 131 remaining nonpasses, inherited Phase 10 diagnostics label 79 intent or fixture-review cases, 35 segmentation or context cases, eight ambiguity or projection cases, five retrieval or query cases, three quantity or alignment cases, and one intent/constraint/context case. These are prior evidence classifications, not independently labelled root causes. Phase 10 observed a 15-case lift when supplying a corrected segmentation on 55 mechanically evaluable failures. Candidate availability by itself yielded zero strict wins. The current single-case gain confirms one structural failure class and leaves the wider segmentation, quantity alignment and operation-targeting questions open. A decisive comparison requires manually adjudicated spans and ordering operations. There is no basis to replace the current parser with an unvalidated remote or statistical engine. [Remaining failure evidence](../output/phase12/remaining-failures.jsonl).

The independent benchmark template and validator accept anonymized multi-item cases, exact SKU and quantity, review evidence and clarification status. Store the reviewed CSV outside development fixtures and freeze the evaluation snapshot before exposing any labels to the engine or learning queue. No independent customer expressions were supplied for this phase. The 50-case target remains outstanding. [Collection template](../output/phase12/independent-review-template.csv).

## Verification and preview

The local regression suite, catalogue benchmark, JavaScript syntax checks and diff checks passed. Desktop and mobile Chromium loaded verified catalogue photos in both ordering flows. The review UI denied unauthenticated access and displayed held evidence under the authorized local test key. No employee decision was fabricated. New visual extraction and full catalogue acquisition remain separate tracks. [Review evidence](../output/phase12/chromium-review.jsonl) · [ordering evidence](../output/phase12/chromium-ordering.jsonl).

[Local simulated app](http://127.0.0.1:8018/) · [Protected photo review](http://127.0.0.1:8018/internal/photo-review) · [Visual coverage and acquisition](VISUAL_PRODUCT_INTELLIGENCE.md) · [Targeted learning experiment](CONTINUOUS_LEARNING_ARCHITECTURE.md)

### Running the independent benchmark

Employees can use the collection template for 50 authentic, anonymized and independently checked messages. Repeat a case ID once per distinct expected SKU for multi-item orders. Keep the completed CSV outside the active learning store. The validator rejects malformed records and obvious phone or email identifiers. Employees still need to remove names, addresses and other personal information before recording a case.

```sh
python3 -B independent_review.py /path/to/reviewed.csv output/phase12/independent-sealed.jsonl
python3 -B independent_review.py output/phase12/independent-sealed.jsonl output/phase12/independent-results.jsonl --evaluate --sha256 RECORDED_DIGEST
```

The second command uses the local deterministic interpreter and writes separate strict order, candidate and clarification measures. A request requiring clarification cannot earn a strict order pass. No case enters learning. The collection is still empty, so these commands have no independent accuracy result yet.
