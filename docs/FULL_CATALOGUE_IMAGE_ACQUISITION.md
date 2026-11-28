# Full catalogue image acquisition

[Local simulated ordering](http://127.0.0.1:8025/) uses the Phase 11 photo index. The frozen Phase 12 manifest includes the 11,099 authorized URLs after the 200-URL pilot. SQLite progress is shared with the pilot. Files are retained under their SHA-256 rather than their original filenames, with URL, byte count, format and dimensions recorded separately. Reconciliation joins the original export on exact SKU and URL and retains distinct associations for each product.

## Progress

The [download log](../output/phase12/full-acquisition.jsonl) records every attempt in the resumed run. The [index snapshot](../output/phase12/full-reconciliation.json) reports the most recent publication batch. Download counts can lead publication counts while a batch is in flight.

For an immediate read-only progress report:

```sh
PYTHONPATH=. python3 -B tests/phase12_status.py
```

## Resuming after an interruption

From the repository directory, use the frozen manifest and the same quarantine. Investigate a rate-limit or access-denied stop before restarting.

```sh
python3 -B acquire_catalogue_media.py output/phase12/full-manifest.json \
  --output data/imports/phase11/media/quarantine \
  --allow-domain paraofficinal.store --approved-download \
  --max-files 500 --all-batches --retry-local-format-errors \
  >> output/phase12/full-acquisition.jsonl
```

The downloader permits only HTTPS image upload paths on the approved host. It keeps one request in flight and spaces request starts by at least one second, including redirects. A quarantine lock prevents overlapping workers. It checks available storage before every file and each new batch, stopping early enough to preserve 3 GiB. Access denial, rate limits and repeated server or transport failures stop the run. The format retry applies only to earlier local AVIF or URL-encoding failures. Successful entries with files present are skipped.

Batch publication and index summary use `PYTHONPATH=. python3 -B tests/phase12_full_watch.py --watch`. Photos with an exact active SKU and title, a unique primary source in the export and no hold can be published after local content validation. Shared content, suspect placeholders, unclear primary mappings and packs go to review. All 14 Phase 11 holdings keep their review status. SVG illustrations are quarantined and excluded from the photo index. Catalogue verification establishes source association and technical integrity. It cannot establish that the supplier's image always depicts the exact variant.

## Visual evidence and evaluation

The local pipeline stores packaging-region, label-region and cap-region color hypotheses and silhouette evidence. Offline OCR stores visible-text proposals and confidence. The initial OCR batch extracted text from 19 of 20 photos. Verified attributes are tied to the current photo and exact SKU. These observations can guide deterministic visual search, with explicit selection where candidates remain ambiguous. Unreviewed attributes do not rank products.

All ten reviewed pilot requests surfaced the expected reference in the shortlist. On 25 pilot attributes, the extraction heuristics proposed a value for 21, placed the reviewed value anywhere in 18, and ranked it first in 16. These pilot diagnostics do not establish independent retrieval accuracy for the full catalogue.

Desktop and mobile Chromium loaded real local photos in conversational and list candidate selection, visual search, replacement, the draft and final review. The protected employee queue denied unauthenticated access and displayed a held image after authorization. The test retained the requested five units and left the simulated draft untouched before explicit addition.

## Continuation checks

The acquisition resumes from SQLite after a controlled restart. It preserves already accepted files and keeps prior AVIF decode failures out of the catalogue. The current downloader records an immediate stop when a raster URL yields content without a recognized image signature or an SVG URL yields invalid vector content. A recognizable raster container that the local decoder cannot verify remains an error in the ledger and is never published. Review the stop reason before deciding whether a subsequent acquisition attempt is appropriate.

The [review queue](http://127.0.0.1:8023/internal/photo-review) opens on pending associations, sorted with the original pilot holds first. Employees can filter pending, approved and rejected cases. The reviewer key remains in the local protected file `data/phase12-review.key`.

For unanchored requests such as `Dak tube sghir` and `Dak coffret fih jouj produits`, chat retains the packaging clue and asks for the intended product or format. A count describing the contents cannot become an order quantity. These unresolved descriptions are not eligible for a global SKU alias.

A [50-photo independent review packet](../output/phase12/visual-independent-review-template.csv) is ready. The sample spans six brand or range groups, medical supplies, volume variants, shared photos and questionable or promotional photos. The packet contains no predicted labels, so employees can record observations before seeing extractor output. Keep it separate from the publication queue until accuracy is scored. There are currently zero independent reviews.

[Current local ordering preview](http://127.0.0.1:8023/) · [Read-only continuation snapshot](../output/phase12/continued-status.json)

The continuation status captured 5,700 successful new URLs, 12 AVIF decode failures and 5,387 unattempted URLs. The most recent published index contained 5,186 active references. The 100 latest successful downloads took 101 seconds, which gives about 91 minutes of remaining download time at that observed pace before reconciliation, subject to the stop conditions. A second bounded local OCR pass found text on 37 of 40 photos. Those observations are provisional and are presented to reviewers as extracted text. [OCR diagnostic](../output/phase12/continued-ocr.json).

## Stage closeout and maintenance

The acquisition subsystem is frozen after this catalogue snapshot. The engineering focus returns to natural-language order interpretation. Employee review and authorized incremental image maintenance remain available.

For a future catalogue refresh, import the supplied SKU/name file and reconcile the refreshed WooCommerce image export by exact SKU and source URL. Build a separate manifest containing only newly authorized HTTPS upload URLs on `paraofficinal.store`. Keep the existing quarantine and `progress.sqlite3`. Run one worker with `--max-files 500 --all-batches` as shown above, pointing it at the new manifest. This keeps the 3 GiB reserve, rate limits and skip checks active. A targeted, newly authorized manifest can also include the 12 previously failed AVIF URLs. Add `--retry-local-format-errors` only for that recovery. The frozen acquisition manifest and closeout evidence remain the historical record.

The decoder preserves the original AVIF bytes under their content hash and uses a bounded seekable local file descriptor when the streaming path fails. Display assets are local JPEG thumbnails. No original photo is rewritten. Run `python3 -B photo_review.py --publish-export-verified` after the worker exits. Leave uncertain mappings in the protected review queue and verify actual photos and order confirmation on loopback. Grouped review uses catalogue family cues, image comparisons and title attributes to help employees decide. Each recorded decision applies to one exact SKU and source hash.

The 12 failure diagnostics fetched only the failed URLs using a sequential in-memory probe. All 12 current responses decoded as valid AVIF through the seekable-input fallback and produced valid JPEG thumbnails. Their streaming-only decoder failure was reproduced. The probe left the original ledger statuses unchanged and installed no photos. [AVIF probe evidence](../output/phase12/avif-closeout-probe.jsonl)

### Final reconciled counts

| Measure | Count |
|---|---:|
| Original catalogue URLs attempted, including the pilot | 11,299 |
| Successfully acquired URLs | 11,287 |
| Failed URLs | 12 |
| Unique original files | 11,107 |
| Duplicate-content downloads | 180 |
| Active SKUs with usable photographs | 10,117 of 16,159 (62.61%) |
| Active SKUs without usable photographs | 6,042 |
| Pending SKU-to-image associations | 1,886 |
| Allocated disk space for source files, thumbnails and ledgers | 595.8 MiB |
| Free disk space at closeout | 3.30 GiB |

No source files were missing or orphaned, no ledger entries disagreed with the export and file metadata, and no live thumbnail hashes mismatched. Of the published SKU mappings, 188 had recorded pilot review and 9,929 passed exact export mapping and local file-integrity checks. The protected queue retains all 14 pilot holds. [Full reconciliation](../output/phase12/image-acquisition-closeout.json)

| Primary hold reason | Associations |
|---|---:|
| Shared image across SKUs | 1,529 |
| Pack or promotion | 303 |
| Catalogue title needs verification | 46 |
| Pilot image artifacts | 4 |
| Uncertain pilot product or variant | 2 |
| SVG illustration | 1 |
| Potential placeholder | 1 |

The extraction index has region proposals for 11,106 raster images and silhouette proposals for 10,614. OCR processed 60 images and returned text on 56. The published index has 25 reviewed visual attributes across 22 SKUs. In the pilot evaluation, the expected attribute appeared among the proposals in 18 of 25 observations and ranked first in 16. The expected SKU appeared in all ten pilot shortlists. These are pilot checks. The 50-case independent review set has no completed labels, so catalogue-wide extraction accuracy remains unmeasured. [Final visual evaluation](../output/phase12/final-visual-evaluation.json)

All 83 Python tests, the search benchmark and JavaScript syntax checks passed. Chromium verified review, search, replacement, draft and final review on desktop and mobile. Approval and rejection persisted through page reloads for a synthetic SKU in a separate temporary database. No decisions were added to the catalogue review queue. Orders remain simulated.
