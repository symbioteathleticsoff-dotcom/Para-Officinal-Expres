# Product identification and review

## Changes

The opt-in shared ordering route now evaluates spelling, catalogue identity and verified visual information in both Nouvelle commande and Commande par liste. Enable it locally with:

```sh
EXPRESS_STRUCTURED_ORDERS=1 EXPRESS_INTERPRETATION_MODE=deterministic python3 -B server.py --port 8000
```

Unset the flag or set it to `0` to return to V1. The frozen V2.5 fingerprints and offline candidate archive still pass checksum verification.

Before the change, Chromium reproduced all three symptoms in both screens. “cystifan lotion - 5” produced unrelated lotions and omitted SKU `630`. “cerave khder - 3” showed broad catalogue fallback candidates without consulting the verified color records. “Cystiphane lotion - 5” returned the correct sole candidate but set `review_required`, so the existing UI left its selector blank.

- **Spelling and ranking.** Repairs are anchored to the unchanged terms in the catalogue. The resolver compares characters and phonetic forms, handles one misplaced space, and keeps compatible matches in ranked order. Compatible numeric and product constraints remain in the query. Current normalization also supplies the existing French and Darija terms and aliases. Spelling repairs are review-only.
- **Visual evidence.** The structured route consults the exact-SKU photo evidence available in the existing visual store. It ranks compatible evidence first and excludes a verified contradiction for the relevant facet. Unknown evidence remains labeled separately. Exact volumes and other explicit numeric attributes must match before candidates are shown. Structured chat displays photo cards for a single visual request and both review surfaces label verified clues and unknowns.
- **Automatic preselection.** The existing literal-title gate remains. A shortened exact description is also eligible if it has an exact product type, a distinctive catalogue family term, exactly one compatible active catalogue record under all terms, and a valid source-bound quantity. Duplicate titles, approximate matches and ambiguous or unsupported variants require an explicit choice. The batch add action and final simulated confirmation still require customer approval. Chat shows counted filters for identified, choice required, not found and missing quantity. List review groups entries by the same needs.

## Evaluation method

The Chromium baseline used the earlier structured-enabled implementation. The resolved examples and larger post-change matrix also used the structured flag, with independent simulated sessions. New spelling and exact-title probes each used 50 different catalogue SKUs, disjoint from the earlier format sample. Spelling probes include missing, substituted, repeated and transposed characters and misplaced spaces. The 79 distinct visual prompts were independently derived from existing verified exact-SKU photo observations, covering 21 distinct SKUs. The active store exposed verified visual attributes for 22 SKUs. They include alternate French, Darija, Arabizi and Arabic-script wording. Multiple verified products can satisfy the same prompt, so an intended SKU below rank one is not necessarily a visual mismatch.

The unit controls also exercise verified incompatibility versus unknown evidence, a pump with an explicit volume, duplicate titles, and misleading single-candidate spelling repairs. All orders remain simulated. No credentials, paid requests, production changes or new photographs were used.

## Limitations

Verified image-derived attributes cover a small share of the catalogue. Numeric sizes can be checked against catalogue attributes. Relative size, arbitrary bottle shape, multiple simultaneous visual attributes, and unverified packaging characteristics remain limited. Unknown visual evidence cannot establish compatibility or support automatic selection. Phonetic recovery is bounded to anchored local substitutions and is not a general pronunciation model. The test results are synthetic and do not establish production accuracy. Keep the flag opt-in for supervised acceptance testing.

## Results

| Probe set | Exact quantities | Intended SKU available | Intended SKU ranked first | Exact automatic selection | Assisted result |
|---|---:|---:|---:|---:|---|
| 50 exact, unambiguous titles | 50/50 | 50/50 | 50/50 | 50/50 | 50/50 pairs, confirmed |
| 50 unfamiliar altered descriptions | 50/50 | 50/50 | 50/50 | 0/50 | 50/50 pairs after explicit choice, confirmed |
| 79 distinct visual descriptions | 79/79 | 79/79 | 60/79 | 0/79 | Representative CeraVe case confirmed in all four surface/layout combinations |
| 20-, 50-, and 100-reference compact-dash and mixed-separator orders | 340/340 | 340/340 | 340/340 | 340/340 | Six of six exact orders per surface and layout |

Visual ranking placed verified-compatible products ahead of unknowns. The intended SKU had verified compatible evidence in all 79 local probes. In cases where more than one SKU had matching visual evidence, there was no automatic selection. The CeraVe confirmation probe displayed a real catalogue photograph and preserved the ordered count of three. No wrong automatic selection or silent quantity omission was observed. Zero of the 50 exact-title probes required per-line SKU selection. The 50 typo probes deliberately required selection, even with a unique candidate.

The 79-description visual batch took longer than the initial nine-second browser test timeout. Photo and final confirmation were separately exercised through ordinary-sized representative orders. Large orders with exact catalogue descriptions used a single bulk add action followed by explicit final review and confirmation.

The catalogue benchmark and browser-script syntax checks completed. All 186 regression tests passed. Both desktop and mobile Chromium reproduced the final results through both entry points. No customer-facing default was switched.

- [Before](../output/product-identification/before.jsonl) and [after](../output/product-identification/after.jsonl) reproduction.
- [Local catalogue and visual cases](../output/product-identification/distinct.jsonl), [isolated single-product cases](../output/product-identification/isolated-single.json).
- [Desktop matrix](../output/product-identification/desktop.jsonl), [mobile matrix](../output/product-identification/mobile.jsonl), [final desktop visual matrix](../output/product-identification/visual-final-desktop.jsonl), [final mobile visual matrix](../output/product-identification/visual-final-mobile.jsonl).
- [Desktop photo and confirmation](../output/product-identification/photo-desktop.jsonl), [mobile photo and confirmation](../output/product-identification/photo-mobile.jsonl).
- [Regression suite](../output/product-identification/regression.txt), [catalogue benchmark](../output/product-identification/benchmark.jsonl).
