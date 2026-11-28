# Structured ordering learning, visual evidence and performance

## Learning and customer isolation

Both entry points now consult the existing approved product rules when structured catalogue lookup has no candidate. Rules are keyed to the product expression, account scope, catalogue revision and interpreter revision. Quantities, delimiters and surrounding order lines are parsed independently. An approved alias can accept a recognized compatible suffix. Explicit volume, concentration, brand and packaging requirements must be supported by the title or eligible verified photo evidence. Unfamiliar expressions can still go through the catalogue’s ordinary spelling recovery. They do not automatically expand a learned alias. A lexical catalogue match retains precedence.

In both browser layouts, a genuine miss followed by manual SKU selection produced a pending private proposal in chat and in list review. Each approved test proposal was then reused by both entry points with changed quantities. Concurrent sessions showed no private rule leakage. A stale list preview was rejected after rollback, and a clean retry stopped using the rule. The new structured regression tests also reopen the learning database and verify global reuse, private isolation, brand/volume/concentration conflicts, package evidence, and a previously unseen spelling variant. Existing review tests cover contradiction handling and rules that have been marked ambiguous. All approvals used isolated synthetic fixtures.

The list rechecks the prior saved source and the actual SKU increase before recording correction evidence. Genuine misses are eligible for this flow. Ordinary choices between ambiguous candidates are excluded. No customer action publishes a global alias.

## Visual evidence

The active catalogue contains 16,159 SKUs. The existing 10,117 usable photos, 10,069 SKUs with extracted proposals and 22 SKUs with independently verified attributes were preserved. The ranking gate surfaced **2,805** SKUs with unverified packaging-color evidence and **2,310** with unverified label-color evidence. The latter is a subset of the former. It requires interior foreground bounds, sufficient foreground area, dominant saturated color, and agreement between central and packaging regions. The stricter label gate also requires agreement with the label region.

Verified matches rank first, then eligible photo proposals, then unknowns. A verified incompatibility still excludes the candidate. A proposal never authorizes automatic selection. The review UI labels the evidence level. The calibration sample has 25 independent reviewed observations. The stricter color gate emitted two comparable label predictions, both matching the reviewed fact. It abstained on all other reviewed attributes. This sample is too small to establish catalogue-wide precision. Backgrounds that survive the stored silhouette heuristics remain a limitation. Cap regions, silhouettes and available OCR remain review evidence. Machine shape, pump, tube and jar guesses do not enter ranking. Verified packaging types and explicit catalogue packaging terms still work.

The existing protected employee review page now has a grouped view of published photos, with comparable family SKUs and available color, silhouette and OCR evidence. Chromium verified that the published photo loads and the attribute review controls are available. No popularity sorting was added because the local simulated-order history cannot establish real product demand.

## Performance and safety

A catalogue-only interpreter is created once per enabled server. The expensive SQLite fallback index builds at first use and is reused. Its FTS access is serialized and rule wrappers and row objects remain per request. Catalogue-derived names and facts are shared within a process. A catalogue import takes effect on restart. Review actions refresh the visual snapshot, with periodic main database and WAL change checks. Customer rules are loaded on each request and revalidated at selection time, so rollback does not depend on refreshing the catalogue cache.

The full structured-format replay covered 110 cases on desktop and 110 on mobile, split across both ordering interfaces. Each layout preserved 3,872/3,872 exact extractions and expected candidates, with 3,500 exact automatic preselections, zero wrong automatic selections, and 110/110 exact simulated orders after explicit review. These counts match the preceding format audit. The test driver restarted isolated servers between groups after it encountered the existing rate limit. The limiter stayed enabled.

All 189 regression tests passed. The catalogue benchmark and JavaScript syntax checks completed, and the frozen V2.5 and offline candidate archive checksums passed. The structured route remains opt-in with `EXPRESS_STRUCTURED_ORDERS=1`. The audit and implementation used the existing local photo and catalogue stores. No new images were downloaded and no paid or production services were contacted.

## Browser timing

The baseline comes from the preceding local Chromium audit. Each warm distribution uses the same 24 individual structured visual queries. The browser metrics run from submission to a rendered review and exclude image fetches. Desktop used chat and mobile used list ordering.

| Probe | Desktop before | Desktop after | Mobile before | Mobile after |
|---|---:|---:|---:|---:|
| Warm individual median | 6.31 s | 107 ms | 5.16 s | 93 ms |
| Warm individual P95 | 7.49 s | 117 ms | 6.25 s | 115 ms |
| 20 visual descriptions | 5.48 s | 0.36 s | 5.49 s | 0.44 s |
| 50 visual descriptions | 5.98 s | 0.73 s | 6.00 s | 0.80 s |
| 79 visual descriptions | 6.37 s | 1.12 s | 6.45 s | 1.28 s |
| 100 visual descriptions | Unmeasured | 1.45 s | Unmeasured | 1.54 s |

The first fallback-bearing visual request after startup took 1.99 s on desktop and 1.85 s on mobile. One process-to-first-HTTP startup observation took 11.20 s while the matrix ran on the same machine. All four warm targets were met in the measured runs. The 100-line timing test extends the 79 distinct prompts with 21 further entries. All expected SKU candidates and exact quantities were present in each visual timing batch. These synthetic local measurements do not establish network or production latency.

[Desktop latency](../output/learning-visual-performance/desktop-final.jsonl) · [Mobile latency](../output/learning-visual-performance/mobile-final.jsonl) · [Startup](../output/learning-visual-performance/startup.json) · [Desktop formats](../output/learning-visual-performance/formats-desktop.jsonl) · [Mobile formats](../output/learning-visual-performance/formats-mobile.jsonl) · [Desktop learning](../output/learning-visual-performance/learning-desktop.jsonl) · [Mobile learning](../output/learning-visual-performance/learning-mobile.jsonl) · [Visual calibration](../output/learning-visual-performance/calibration.json) · [Employee review smoke test](../output/learning-visual-performance/employee-browser.jsonl) · [Regression log](../output/learning-visual-performance/regression.txt)
