# Unified guided structured ordering

## Implementation and local configuration

Use the default `EXPRESS_STRUCTURED_ORDERS=0` for regular local use. Enable the shared path for supervised simulated acceptance testing with:

```sh
EXPRESS_STRUCTURED_ORDERS=1 EXPRESS_INTERPRETATION_MODE=deterministic python3 -B server.py --port 8000
```

Restart with the flag unset or set to `0` to return both routes to V1. The existing frozen V2.5 source fingerprints and offline candidate archive passed checksum verification. The new code wraps the latest offline candidate's structured line decoder, product evidence checks and resolver. It adds source-aligned handling for comma, newline and semicolon boundaries and for supported count markers. Chat runs existing conversational commands and corrections first, and both routes fall back through their existing interpretation flows when structured recognition abstains.

The composer displays the requested tip in an empty conversation and collapses it after sending. **Utiliser cet exemple** adds editable text to the composer without sending it. Existing review screens handle product photos, variants, explicit choice, edits, search, removal and simulated confirmation. The mobile drawer keeps the review controls usable when many references are present. The list has a direct candidate replacement control. Chat uses the existing pending-row search or a replacement message for references already in the cart.

## Method

The test imported the supplied export into isolated loopback databases and used the 16,159 active SKUs. The test used three newly sampled product groups, excluding the prior audit sample, and exact expected SKU strings outside the runtime. Quantities and wording were constructed independently of the engine. The typo set perturbs a title token. The mixed set substitutes selected Darija, Arabizi and Arabic-script product terms into structured entries. All runs used deterministic mode. The V1 baseline represents the current checkout with the feature flag disabled, including catalogue and language changes already present when this implementation started.

Browser tests submitted input through the actual chat and list controls. Results below report **E/C/A/F**, the number of exact source-and-quantity extractions, expected SKU candidates available on the corresponding correctly counted row, exact SKU and quantity preselected in the review UI, and correct SKU/quantity pairs added via the actual review controls after scripted candidate choices. An em dash means unmeasured. The suite separately checks whether complete assisted carts survive explicit simulated confirmation. V1 assisted results were unmeasured. Repeated prefixes across sizes and repeated runs across surfaces are test observations rather than unique products. Automatic precision counts every automatically selected row whose SKU/quantity matches the expectation, independent of the extraction numerator.

Cells list results for **1, 5, 20, 50 and 100 references** in order. Matrix runs suppress image fetches to isolate ordering and avoid loopback rate limits. The workflow controls exercise a decoded catalogue photograph separately.

## Chat format matrix

| Format | V1 desktop E/C/A/F | Shared desktop E/C/A/F | Shared mobile E/C/A/F |
|---|---|---|---|
| Product - Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product-Qty | 0/0/0/— · 0/0/0/— · 0/0/0/— · 0/0/0/— · 0/0/0/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product xQty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product × Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 49/48/47/— · 99/98/96/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product : Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Qty x Product | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| One colon entry per line | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Semicolon-separated × or x entries | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Mixed separators and count placements | 1/1/1/— · 4/4/4/— · 16/15/15/— · 41/40/39/— · 83/82/80/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Misspelled names, semicolon-separated | 1/1/1/— · 5/5/5/— · 20/20/20/— · 50/50/49/— · 100/99/96/— | 1/1/0/1 · 5/5/0/5 · 20/20/0/20 · 50/50/0/50 · 100/100/0/100 | 1/1/0/1 · 5/5/0/5 · 20/20/0/20 · 50/50/0/50 · 100/100/0/100 |
| French–Darija terms, one entry per line | 1/1/1/— · 5/5/5/— · 20/20/19/— · 50/48/47/— · 100/92/90/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/48/50 · 100/100/92/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/48/50 · 100/100/92/100 |

## List format matrix

| Format | V1 desktop E/C/A/F | Shared desktop E/C/A/F | Shared mobile E/C/A/F |
|---|---|---|---|
| Product - Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product-Qty | 0/0/0/— · 0/0/0/— · 0/0/0/— · 0/0/0/— · 0/0/0/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product xQty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product × Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 49/48/47/— · 99/98/96/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Product : Qty | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Qty x Product | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| One colon entry per line | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Semicolon-separated × or x entries | 1/1/1/— · 5/5/5/— · 20/19/19/— · 50/49/48/— · 100/99/97/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Mixed separators and count placements | 1/1/1/— · 4/4/4/— · 16/15/15/— · 41/40/39/— · 83/82/80/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/50/50 · 100/100/100/100 |
| Misspelled names, semicolon-separated | 1/1/1/— · 5/5/5/— · 20/20/20/— · 50/50/49/— · 100/99/96/— | 1/1/0/1 · 5/5/0/5 · 20/20/0/20 · 50/50/0/50 · 100/100/0/100 | 1/1/0/1 · 5/5/0/5 · 20/20/0/20 · 50/50/0/50 · 100/100/0/100 |
| French–Darija terms, one entry per line | 1/1/1/— · 5/5/5/— · 20/20/19/— · 50/48/47/— · 100/92/90/— | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/48/50 · 100/100/92/100 | 1/1/1/1 · 5/5/5/5 · 20/20/20/20 · 50/50/48/50 · 100/100/92/100 |

## Aggregate results

| Run | Completed browser probes | Extraction | Candidate availability | Exact preselection | Wrong preselection | Assisted exact pairs | Exact simulated orders |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 desktop | 110/110 | 3454/3872 | 3384/3872 | 3320/3872 | 14 | — | — |
| Shared desktop | 110/110 | 3872/3872 | 3872/3872 | 3500/3872 | 0 | 3872/3872 | 110/110 |
| Shared mobile | 110/110 | 3872/3872 | 3872/3872 | 3500/3872 | 0 | 3872/3872 | 110/110 |

## Desktop and mobile review evidence

- Desktop chat — protectedAttributes, missingAndMalformed, duplicateTitleReview.
- Desktop list — protectedAttributes, missingAndMalformed, duplicateTitleReview.
- Desktop chat — exampleEditableWithoutSend, verifiedPhoto, quantityEdit, refreshRecovery, duplicateSelection, remove, unresolvedConfirmationBlocked, unresolvedReplacementBlocked, explicitReplacement, simulatedConfirmation.
- Desktop list — quantityEdit, refreshRecovery, directListReplacement, duplicateSelection, remove, simulatedConfirmation.
- Mobile chat — protectedAttributes, missingAndMalformed, duplicateTitleReview.
- Mobile list — protectedAttributes, missingAndMalformed, duplicateTitleReview.
- Mobile chat — exampleEditableWithoutSend, verifiedPhoto, quantityEdit, refreshRecovery, duplicateSelection, remove, unresolvedConfirmationBlocked, unresolvedReplacementBlocked, explicitReplacement, simulatedConfirmation.
- Mobile list — quantityEdit, refreshRecovery, directListReplacement, duplicateSelection, remove, simulatedConfirmation.

## Regression, safety and limitations

- All 180 Python tests passed. The catalogue benchmark, JavaScript syntax checks, archived checkpoints and patch whitespace checks passed.
- Counts are bounded to 1–9,999. Catalogue identity is preserved. Missing, invalid and genuinely ambiguous entries remain available for review. Unresolved replacement still blocks simulated confirmation.
- Typo matches require explicit selection. Cases with insufficient variant evidence also require selection. A retrieved candidate is not a confirmed product.
- A comma can be part of a description. An uncertain boundary is preserved as source text for review. Newlines or semicolons provide clearer boundaries when an entry lacks a count. Number-word and unstructured orders still use the existing language interpreter where the shared path abstains.
- These measurements cover synthetic catalogue-based orders and scripted customer actions. The results do not measure accuracy on employee-verified or authentic orders.
- No paid API calls, credentials, production changes or real orders were involved.

Evidence: [V1 baseline](../output/ordering-guidance/before.jsonl), [shared desktop](../output/ordering-guidance/desktop-final.jsonl), [shared mobile](../output/ordering-guidance/mobile-final.jsonl), [desktop workflows](../output/ordering-guidance/edge-desktop.jsonl), [mobile workflows](../output/ordering-guidance/edge-mobile.jsonl), and [regression log](../output/ordering-guidance/regression.txt).
