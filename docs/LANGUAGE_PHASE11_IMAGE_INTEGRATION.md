# Phase 11 real product image integration

## Acquisition and catalogue reconciliation

Both original manifests and the local acquisition SQLite database were reconciled against the WooCommerce SKU, name and image export. URLs were hashed exactly as the downloader had recorded them. All 10 initial URLs and all 190 follow-up URLs reconciled successfully. The quarantine has 198 distinct WebP files and zero orphaned or missing logged files. Each was decoded and checked against the recorded dimensions and filename content hash. No corrupt or low-information placeholder was detected by the implemented checks.

Each active association is tied to its exact string SKU, unchanged current title hash, original content hash, review provenance and generated thumbnail hash. The 202 associations are retained in the local Phase 11 evidence index, including held rows. **188 distinct active references have a published local thumbnail**, approximately 1.16% of 16,159 active references. Four files represent distinct pairs of SKUs. Their eight associations are held for separate variant confirmation, including size and tint differences. Two other associations were held for mixed-product or unclear-pack images. Four were held for visible artifacts. A held association still has its acquisition record and source image. [Association audit](../output/phase11/image-associations.jsonl) · [acquisition totals](../output/phase11/media-summary.json).

## Ordering and visual knowledge

Nouvelle commande and Commande par liste now show verified local photos. Both can select from photographed candidates. Selection uses the existing quantity and draft path. The review remains explicit and no visual inference chooses or orders an exact variant automatically. A color request retains brand and any explicit numeric format. Bounded catalogue range terms support Bioderma and La Roche-Posay title conventions. `lkbir` alone leaves the exact volume open. On an incomplete shortlist, customers can clarify or search manually.

Local HSV proposals estimate packaging-region, label-region and cap-region colors. A background-sensitive silhouette heuristic proposes several packaging types when the foreground bounds are usable. These proposals are intentionally separate from verified observations. The pilot uses 19 inspected color observations and six inspected packaging-type observations for local matching. Other candidates may be relevant enough to show for clarification and are not marked as visually supported. This pilot did not measure per-pixel segmentation or independently adjudicated attribute accuracy.

Ten probes covered all seven requested visual descriptions plus quantified French, Arabizi and Arabic-script requests. Each put its inspected reference in the shortlist, ranked first to third. Every probe remained review-only. Unquantified requests stayed unquantified and the quantified probes retained 3, 5 and 3 units. Ten probes ran locally in approximately 3.59 ms median, excluding application startup and browser rendering. These are shortlist probes with reviewed examples, not unique identification or an independent customer benchmark. [Visual probes](../output/phase11/visual-requests.jsonl).

Chat visual confirmation continues to be stored as private candidate clarification evidence after explicit add. It creates no global SKU alias, and records no raw message or quantity. Accepted catalogue-level visual observations are independent of the customer and loaded from the local index. The cross-customer browser test uses two isolated sessions with deterministic processing and verifies that the same approved evidence ranks the same photographed candidate. No model or customer history is needed for reuse. Commande par liste uses the same verified evidence and explicit SKU choice. Its selections do not create separate learning events.

## Strict ordering

| Measure | Before | After |
|---|---:|---:|
| Strict development passes | 187/320 | 188/320 |
| Expected SKU candidates | 282/318 | 282/318 |
| Expected SKU and quantity recovery | 279/318 | 279/318 |
| Comparable wrong automatic SKU or quantity selections | 0 | 0 |
| 100-reference requests and units preserved | 100, 690 | 100, 690 |
| 100-reference displayed SKU recall | 88/100 | 88/100 |

The parser attaches a bare rejected number to the preceding positive product instead of creating a second product request. If the customer rejects the same number they just supplied, quantity is left open and clarification is required. The fix recovered M024 without changing its SKU or amount. No automatic selection changed on the full development suite. [Before](../output/phase11/before.jsonl) · [after](../output/phase11/after.jsonl) · [large order](../output/phase11/large-order.json).

## Storage and next acquisition

| Storage | Bytes |
|---|---:|
| Existing 198 source photos, actual | 7,313,938 |
| Published thumbnails, actual | 3,204,327 |
| Remaining sources, projected | 409,986,858 |
| Remaining thumbnails, projected | 189,174,603 |

The estimate applies pilot means to 11,099 remaining unique URLs and projects about **0.60 GB** for remaining source images and thumbnails together, excluding the SQLite index and working files. Full-catalogue image size and deduplication may differ. The current filesystem reports 7.4 MiB for quarantine including progress, 3.4 MiB for thumbnail storage including the revoked pilot artifact, and 6.9 MiB for the shared visual/export database.

[Remaining URL manifest](../output/phase11/remaining-unique-urls.json) excludes successful URL hashes with files present in the local progress database. The existing downloader accepts that manifest, the same quarantine path, and the explicit hostname allowlist. It resumes via its SQLite progress, checks each redirect and public address, uses one connection at a time with at least one second between requests, and accepts at most 200 files per invocation. Downloaded images require mapping validation before publication. No remaining URL was fetched in this phase.

The owner can resolve the 14 held associations with replacement images or explicit per-SKU variant evidence. Further acquisition requires separate authorization for the hostname and next batch size. An employee-reviewed visual benchmark is needed to measure color/part precision and ambiguous selection rates before expanding the use of proposed visual attributes. All orders remain simulated and no paid analysis ran.

## Local verification

The full Python suite passed 71 tests. The catalogue import check, search benchmark, JavaScript syntax and diff checks passed. Chromium loaded and decoded local JPEGs and selected the same exact SKU with five units in both ordering views on desktop and mobile. Neither isolated session changed the cart before explicit add. [Chromium results](../output/phase11/chromium.jsonl). See the [local app](http://127.0.0.1:8017/) and [Phase 10 visual architecture](VISUAL_PRODUCT_INTELLIGENCE.md) for the underlying manifests and provenance model.
