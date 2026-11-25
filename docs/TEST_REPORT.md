# Local verification on 25 November 2026

`python3 -B -m unittest -v` passed all seven tests. Coverage includes all source SKUs and names, numeric and unit boundaries, duplicate names, exact and ambiguous catalogue examples, idempotent import, malformed-row handling, invalid quantities, input lists of 1, 10, 50 and 100 references, stale draft revisions and duplicate confirmation. `node --check web/app.js` passed.

A Chromium browser run exercised desktop at 1440 × 900 and mobile at 390 × 844. It checked keyboard search and quantity focus, persistence after refresh, saving a list, review of bulk candidates, preserving an unresolved line, order confirmation, mobile layout overflow, and isolated order history in a separate browser context. A second flow imported, selected and confirmed 100 distinct catalogue SKUs, then compared the stored snapshot to every requested SKU and quantity. Screenshots are in `output/playwright/`.

With the development server running, run the browser flow using Playwright CLI. Use a fresh browser session and create the screenshot directory first.

```sh
mkdir -p output/playwright
playwright-cli -s=express-test open http://127.0.0.1:8000/
playwright-cli -s=express-test run-code --filename=tests/workstation.browser.js
```

## Search measurements

Measured in one warm Python process on the local Mac. Durations cover retrieval and result construction.

| Dataset | Queries | Lexical top 5 | Fuzzy top 1 | Fuzzy top 3 | Fuzzy top 5 | Fuzzy MRR@25 | Fuzzy P95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Exact SKU | 16,159 | 100% | 100% | 100% | 100% | 1.0000 | < 0.01 ms |
| Examples from brief | 6 | 100% | 100% | 100% | 100% | 1.0000 | 3.96 ms |
| Synthetic reordered names | 435 | 99.77% | 99.54% | 99.77% | 99.77% | 0.9966 | 5.54 ms |
| Synthetic single-letter deletion | 415 | 0% | 93.01% | 93.25% | 93.25% | 0.9313 | 11.77 ms |

The typo corpus falls below 95% top-five recall. No approved held-out customer corpus has been supplied. The table does not establish relevance on Moroccan customer queries. Voice accuracy, screen-reader compatibility, accessibility conformance, remote deployment security and the usability time hypotheses remain unverified.
