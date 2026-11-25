# Search architecture and benchmark

Exact SKU lookup uses the original string. Indexed name tokens handle reordered words, bounded prefix matching, accent and spelling normalization, explicit volume equivalence and selected aliases from the brief. Fuzzy fallback compares missing words with length-bounded catalogue tokens. Explicit normalized numeric measurements are matched as whole tokens. Bare numeric queries can match the exact magnitude of catalogue measures without claiming a unit. Search result clicks and bulk candidate choices are explicit. Identical-name products are preserved and flagged.

The initial alias dictionary is hand-authored and includes limited Arabic and Darija terms. It does not validate speaker comprehension or infer packaging, verified ingredients, compatibility, efficacy or clinical suitability. The catalogue has no supplied price, availability or product imagery.

The benchmark compares lexical retrieval with and without fuzzy fallback on this export. PostgreSQL full text and trigrams would add a managed search index and concurrent DB access for a multi-account pilot. Typesense or Meilisearch would add operational infrastructure for typo tolerance and filtering. Embeddings could improve descriptive queries when reliable attributes and a held-out human query set exist. Those systems have not been benchmarked here. SQLite and in-process search were chosen for the measured first increment.

Run `python3 -B benchmark.py` to print exact SKU, brief-derived cases, synthetic reordered names and synthetic single-letter deletions. Synthetic cases are generated from the catalogue and are not an approved held-out customer set. Timing measures warm Python retrieval, excluding HTTP and browser rendering. See the [test report](TEST_REPORT.md) for results.
