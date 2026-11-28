# Persistent learning and visual capability audit

## Persistent learning

| Capability | Status | Evidence |
|---|---|---|
| Approved knowledge in natural-language fallback | **Implemented.** | In isolated tests, an approved private alias resolved in the owning account and an approved global fixture alias resolved in both accounts. Changed quantities and case were preserved. A second product on a separate natural-language line left both intentions intact. |
| Approved product aliases on the shared structured route | **Missing.** | Both endpoints pass a `LearnedIndex`, but the structured decoder calls its lookup with `allow_sku=False`. The wrapper returns the catalogue response before checking learned rules in that mode. The tested approved aliases had no learning hit in either structured surface, alone or beside another product. |
| Capture of customer corrections or selections | **Partial.** | In chat, searching for the correct SKU after a genuine miss and explicitly adding it produced a pending customer-scoped proposal. It had no effect until reviewed. Ordinary choices among ambiguous candidates, quantity edits, and replacements do not automatically publish aliases. Bulk review adds via the workspace route, which does not run the chat learning observer. |
| Scope, persistence, contradictions and rollback | **Implemented on learning-aware paths.** | Active rules survived a new process reading the isolated database. Private knowledge remained invisible to the other account. Conflicting approval was rejected, marking a rule ambiguous suppressed reuse, and disabling active rules removed their effect. Global approval requires independent evidence. |
| Generalization of approved aliases | **Partial.** | The rule matches normalized wording, so case and a different order quantity worked. An unapproved spelling variation, added brand or incompatible volume did not inherit the learned SKU. Separate product entries can coexist with the alias in natural-language fallback. Free-form expansion of the alias text is unsupported. |

The working database had no product learning rules for the current catalogue/interpreter revision. The approval and conflict tests used synthetic evidence in a disposable database. No live customer or employee records were changed. [Learning observations](../output/learning-visual-audit/learning-final.jsonl)

## Visual coverage

The denominator is **16,159 active SKUs**. A usable photograph is a current, non-revoked, exact-SKU association with a local display JPEG. Extraction counts map hypotheses back to the sources of these published photographs and require a nonempty attribute or proposed silhouette. Categories overlap.

| Coverage | Active SKUs |
|---|---:|
| Usable photographs | 10,117 (62.61%) |
| Any extracted visual proposal | 10,069 (62.31%) |
| Any verified visual attribute | 22 (0.14%) |
| No extracted visual attribute | 6,090 |
| No verified visual attribute | 16,137 |
| Any color proposal | 8,411 |
| Packaging / label-region / cap-region color proposals | 7,917 / 7,597 / 5,677 |
| Any verified color | 19 |
| Verified packaging / label / cap colors | 3 / 8 / 8 |
| Silhouette or possible shape/type proposals | 9,690 |
| Verified packaging type | 6 (3 pumps and 3 sticks) |
| Nonempty OCR text proposals | 56 |
| Verified standalone shape or OCR facts | 0 |

**Implemented:** both structured surfaces use the same local current-photo visual index and compatibility checks. **Partial:** visual identification covers the verified facets above; explicit numeric size uses catalogue attributes. **Missing:** reliable catalogue-wide shape or visible-text matching from extracted data. Extraction proposals are review material. A photograph or proposal does not by itself establish a verified visual attribute. [Full coverage breakdown by value and facet](../output/learning-visual-audit/coverage.json)

## Latency and timeout

The original Chromium failure was a nine-second timeout **waiting for the HTTP response**, before checking the review DOM. An independent 20-reference CPU profile showed 12.53 s instrumented wall time. Candidate fallback consumed 7.74 s cumulatively, including 7.51 s building the in-memory retrieval index. Per-request interpreter initialization consumed 4.10 s. Visual enrichment itself consumed 0.35 s in that profile. The fallback total includes the retrieval-index construction time. The chat route runs interpretation inside its draft write transaction, so that work can also hold the transaction open. Concurrent write impact was not measured.

The in-process timing pass took 1.70, 5.24, 6.78, 7.27 and 8.27 s for 1, 5, 20, 50 and 79 descriptions respectively. These were individual observations during the audit, not a latency distribution. [Local profile and timings](../output/learning-visual-audit/profile.txt)

### Chromium timing

Each surface received the same 24 individual structured visual queries and four batch orders on loopback, with an isolated simulated session per probe. The timer ends when the review UI is ready. Photo fetches were disabled during timing to measure interpretation and review. P95 uses nearest rank. The surfaces were tested at desktop chat and mobile list viewports in sequential runs. The figures do not isolate viewport effects.

| Probe | Desktop chat | Mobile list |
|---|---:|---:|
| Individual median | 6.31 s | 5.16 s |
| Individual P95 | 7.49 s | 6.25 s |
| 5 descriptions | 5.17 s | 5.23 s |
| 20 descriptions | 5.48 s | 5.49 s |
| 50 descriptions | 5.98 s | 6.00 s |
| 79 descriptions | 6.37 s | 6.45 s |

Both surfaces returned every expected candidate and preserved every quantity in the timing set. The ordered candidate lists agreed on **28/28** probes. The in-audit browser runs completed under the previous nine-second threshold. The prior timeout and the profiling run demonstrate sensitivity to the cost of catalogue and fallback setup. [Desktop chat timing](../output/learning-visual-audit/desktop-chat.jsonl) · [Mobile list timing](../output/learning-visual-audit/mobile-list.jsonl)

All **186 regression tests** passed, along with the catalogue benchmark and JavaScript syntax checks. The engine and production were not changed. No images were downloaded and no external AI was called. [Regression log](../output/learning-visual-audit/regression.txt)
