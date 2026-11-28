# V2.2 blind product-resolution evaluation

Recruit a reviewer independent of implementation and use the [existing collection protocol](ENGINE_V21_BLIND_EVALUATION.md). Collect authentic anonymized orders with permission. If a necessary stratum is sparse, collect separately authored synthetic challenges and report them separately. Use distinct customers and product families where possible across calibration and blind samples.

Ensure the blind sample includes full catalogue titles, approximate descriptions, duplicate titles, nearby volumes and concentrations, contradictory attributes, promotional packs, and orders of 20, 50 and 100 references. Include both product variants that can be identified and ambiguous requests that require follow-up. Record unknown and unresolved cases without supplying guessed labels.

Use the existing employee review CSV to record provenance. Maintain a sealed JSONL companion with one request per line. Use the frozen customer benchmark schema with an `expected` array containing `expression`, exact string `skus`, `quantity` and boolean `clarify` per reference. Also record original product and quantity offsets, the intended operation target if applicable, and the catalogue digest. For ambiguity, list the independently verified set of acceptable alternatives. Hash and seal the files before exposing the requests to the evaluation operator. Keep the labels away from the resolver and its policy calibration.

Run V2.1 and the selected V2.2 policy on request text only with the frozen catalogue on loopback. Score both projections with the same customer scorer. Report strict completion, measured incorrect automatic choices, selection precision and coverage, required and unnecessary holds, and unresolved references by stratum. Review detached qualifications and display-level duplicate and pack differences explicitly.

For assisted accuracy, have an independent reviewer replay the questions and record explicit choices and corrected quantities against the original references in a separate answer file. Score the final SKU and quantity projection after those choices. Count extra, missing and unresolved references as incomplete. Report the review burden and assisted denominator separately from first-pass accuracy.

This cycle contains synthetic checks and comparative replays. Authentic requests, independent employee labels and assisted transcripts are unavailable, so the blind and assisted score fields remain unmeasured.
