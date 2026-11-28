# Visual product intelligence

## Import and image coverage

The owner’s `woocommerce-catalogue.csv` was supplied at the workspace root. The planned `data/imports/phase10/` location is supported and takes precedence when present. The supplied file contains SKU, name and image references. Import writes a separate local SQLite layer keyed by export digest and source row. The original catalogue remains the ordering authority. Leading zeros, different SKUs with identical names, and original titles are preserved. Raw descriptions, URLs and extraction results are data. The application neither renders the export’s HTML nor fetches remote URLs during an order.

| Import measurement | Count |
|---|---:|
| Active local catalogue references | 16,159 |
| Export rows | 16,164 |
| Unique exact SKU matches | 16,159 |
| Export rows without active match | 5 |
| Active references without export match | 0 |
| Duplicate SKU groups | 0 |
| Duplicate exported name groups | 50 |
| Rows with referenced images | 12,015 |
| Rows without referenced images | 4,149 |
| Rows with more than one referenced image | 0 |
| Shared URL references / affected associations | 498 / 1,214 |
| Linked titles flagged as conflicting | 5 |
| Rows with description / useful attribute evidence | 0 / 0 |
| Verified local photographs available to the app | 0 |

A URL reference is evidence from the source export. A shared URL cannot establish that different variants have the same physical product. The supplied data has no variant lineage fields. No parent photo is inherited. An older export was separately audited and left unmerged. Its dates and product attributes require separate owner validation. [Import validation](../output/phase10/import-validation.json), [older export audit](../output/phase10/prior-export-audit.json).

## Image handling and knowledge

Prefer a local media backup and a reviewed manifest containing `SKU,File,Reviewer`. Optional `Part,Color,Evidence` columns record a human-observed packaging, label, cap, logo or visible-product color. Run the importer with `--media-root` and `--manifest`. Pillow is optional for the app and needed for import. The importer accepts local PNG, JPEG and WebP, validates the file path, format, 12 MiB size cap and dimensions, and creates stripped, up-to-480-pixel JPEG thumbnails. Asset names use content hashes. Associations bind exact SKU, original title hash, source digest, thumbnail digest, provenance and reviewer. Images can share a thumbnail without sharing SKU mappings or reviewed facts. A catalogue title change makes its old association unavailable pending review.

The offline `acquire_catalogue_media.py` utility is available after explicit authorization. It takes a reviewed URL list and exact HTTPS host allowlist. It runs sequentially, validates DNS and each redirect, pins a public IP for TLS connections, bounds bytes, dimensions, retries and transfer time, deduplicates content, and resumes using a local progress database. Quarantine output cannot render in chat until an exact mapping is separately approved. The utility was tested against mocked public/private DNS and disallowed URLs. No real bulk or live image request ran.

A local center-region HSV pass produces proposed saturated-color evidence per source hash and method version. The prototype ignores low saturation pixels, so a white background does not become a white packaging claim. A coloured background, prop or unrelated logo can still affect the estimate. It does not separate physical parts. Proposed output never ranks products until the reviewer records a labelled part. Verified colors rank within the shortlist only. They cannot authorize an order or remove an uncertain variant solely because one photo lacks that color. Each analysis is versioned by source hash and method. Distinct observations remain separate. The offline `--disable-photo` command records a reviewer and reason and withdraws an exact SKU and thumbnail association on the next application start. The image, other SKU associations, and review history are retained. Employee UI revocation and richer conflict reconciliation remain outstanding.

## Search and clarification

Brand-anchored single-color requests support French, Arabizi and some Arabic-script terms. The recognizer keeps the original term and distinguishes named parts such as `bouchon rose`. Candidate discovery keeps explicit brand and ordinary format text. If there is a verified color match, it can rank an otherwise plausible candidate higher. The absence of a color observation remains uncertainty. Multiword brands, relative size, complex visual combinations, description indexing and OCR text retrieval remain unfinished.

Visual cards show actual catalogue names and verified thumbnails when present. The current app displays text-only cards because there are no approved local photos. A customer can choose a candidate or open manual search with `Aucun de ces produits`. The flow retains quantity, supports correction, and never modifies the cart until explicit add. A stable candidate-set ID pins the list for ordinal references and rejects stale or unrelated choices. Manual search or a later format refinement invalidates the old list. The current feature uses existing text chat and does not receive customer photos.

## Pilot and cost

The [144-reference pilot plan](../output/phase10/visual-pilot-plan.jsonl) selects catalogue entries across 12 strata, including promo packs and formats. Bioderma and La Roche-Posay range-title candidates require brand confirmation before their photos enter the pilot. With a verified media backup, compare center-region color detection against cropped foreground regions and double-reviewed part/color labels. Test small printed quantities, multiple labels and different resolution tiers separately. Tesseract is installed with English and orientation detection only. French and Arabic packs and an independent label sample are needed before claiming multilingual OCR performance. Exact volume, concentration and SPF require legible labels or verified catalogue evidence. [Tesseract quality and segmentation guidance](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html).

Remote comparison is optional after the local pilot. One candidate is GPT-5.4 mini with 120 owner-approved 768 × 768 images, one image per call, high detail, structured observed-vs-unknown attributes, no retries and a proposed $0.40 cap. At 692 billed image tokens, 450 other input tokens and 350 output tokens per call, the estimate is **$0.292** before taxes or processing surcharges. Its expected benefit is a hypothesis about distinguishing parts and reading small labels. Current API support and indicative rates come from official documentation. Any execution requires separate approval and a validated local image sample. [Official model and rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [image patch calculation](https://developers.openai.com/api/docs/guides/images-vision).

Visual attribute accuracy, image-conditioned recall, actual storage and indexing time, and human-assisted resolution rates remain unmeasured on real product photographs. The synthetic importer test validates file isolation, exact SKU association, deduplication, and the difference between proposed and verified color evidence. Chromium verifies the no-photo fallback only. Independently reviewed visual positives and negatives must precede a claim of visual product accuracy.

## Phase 11 pilot

The first real photos are indexed and displayed in both ordering views. See the [Phase 11 report](LANGUAGE_PHASE11_IMAGE_INTEGRATION.md) for current coverage, hold reasons, visual probes and storage estimates.

## Phase 12 acquisition and review

Preflight found 5.45 GB free and verified the manifest, exact hostname and all pilot files. The roughly 0.60 GB estimate for the remaining images and thumbnails remains provisional. The current locked acquisition path uses HTTPS, the exact `paraofficinal.store` host and upload image paths, one paced downloader, bounded retries, 500-attempt batch boundaries, and a 3 GiB free-space reserve. It records responses and original URL/content provenance and resumes using the SQLite ledger. Access denied, HTTP 429, disallowed redirects, repeated transport or server errors and invalid content stop the job. The acquisition was still running at publication. Its final coverage remains pending. [Preflight](../output/phase12/preflight.json) · [acquisition log](../output/phase12/full-acquisition.jsonl) · [coverage snapshot](../output/phase12/status.json) · [reconciled evidence](../output/phase12/reconciliation.json).

Catalogue-reconciled publishing distinguishes original content, exact export association, active thumbnail and independently reviewed visual facts. Shared photographs, vector illustrations, placeholder-like or inconsistent title evidence and questionable variants remain separate from customer-facing evidence. Automatically source-validated image associations are tracked separately from human-approved packaging facts. The review page prioritizes the 14 pilot holds and exposes exact SKU, original image, shared-reference evidence and reason. An employee can approve or reject with a reason. For replacement images use an already reconciled candidate for the same SKU or import an approved replacement into the local media store. The running preview’s reviewer key is stored locally in `data/phase12-review.key` with permission restricted to the local account. Open the review page and enter it there.

Verified same-origin thumbnails are now available in product search, candidate selection, replacement search, current draft and final review. Missing photographs show an unavailable-image state in product search. The local image proposals retain source hash and method, with colour/shape observations remaining provisional. Of 25 existing pilot observations, the automatic estimate covered 21, included the approved value in 18, and ranked it first in 16. This is an in-pilot diagnostic without independent evaluation. No automated colour or packaging proposal was promoted from that test. A separately reviewed sample remains necessary for broad attribute activation. [Visual attribute probes](../output/phase12/visual-attribute-probes.jsonl).
