# Catalogue audit

Source verified on 25 November 2026. The CSV is UTF-8 with BOM and has exactly the headers `SKU,Name`. SHA-256 is `c02b25f69a11c3c7de810a68f0255c75fbc0c08fbbc6cb0fbaf192771d99d60c`.

| Check | Observed |
|---|---:|
| Source rows | 16,161 |
| Unique exact SKU strings | 16,161 |
| Missing SKU or name | 0 |
| Leading-zero SKUs | 459 |
| Identical-name groups | 50 |
| Rows in identical-name groups | 105 |
| Searchable references | 16,159 |

`SKU_TEST_1` and `SKU_TEST_1-2` are retained in the audit. The source contains two spaces between `1L` and `URIAGE` in SKU 113651, and two between `JETABLES` and `2.5` in SKU 988. SKU 109902 and 112432 share exactly the same original name.

Source rows live in a private SQLite directory outside the static file allowlist. Import validates the entire file before opening a write transaction and reports malformed or repeated records. Identical-file retries are recognized by content digest. The latest newly imported file defines active membership. Rows missing from that file remain in the database and historical order snapshots. The existing importer accepts only the verified two-column format. Additional fields require a versioned importer and provenance rules.
