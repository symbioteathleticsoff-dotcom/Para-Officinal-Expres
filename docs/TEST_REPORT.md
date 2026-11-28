# Local verification on 25 November 2026

`python3 -B -m unittest -v` passed all seven tests. Coverage includes all source SKUs and names, numeric and unit boundaries, duplicate names, exact and ambiguous catalogue examples, idempotent import, malformed-row handling, invalid quantities, input lists of 1, 10, 50 and 100 references, stale draft revisions and duplicate confirmation. `node --check web/app.js` passed.

A Chromium browser run exercised desktop at 1440 × 900 and mobile at 390 × 844. It checked keyboard search and quantity focus, persistence after refresh, saving a list, review of bulk candidates, preserving an unresolved line, order confirmation, mobile layout overflow, and isolated order history in a separate browser context. A second flow imported, selected and confirmed 100 distinct catalogue SKUs, then compared the stored snapshot to every requested SKU and quantity. Screenshots are in `output/playwright/`.

With the development server running, run the browser flow using Playwright CLI. Use a fresh browser session and create the screenshot directory first.

```sh
mkdir -p output/playwright
playwright-cli -s=express-test open http://127.0.0.1:8000/
playwright-cli -s=express-test run-code --filename=tests/workstation.browser.js
```

## Mixed French and Darija order entry

Two added regression tests cover mixed Darija/French, French quantity words, Arabic-script input, decimal measurements, absent quantities and unresolved items. All nine automated tests passed. In the browser, the original single-sentence Darija case resolved to SKU 108012 × 10, SKU 630 × 5 and SKU 113651 × 3. Explicit selection produced a draft of 18 units.

The parser uses a finite set of request phrases, quantity words and separators. Unrecognized language may require editing, and customer-language and dictation validation remain open.

## Search measurements

Measured in one warm Python process on the local Mac. Durations cover retrieval and result construction.

| Dataset | Queries | Lexical top 5 | Fuzzy top 1 | Fuzzy top 3 | Fuzzy top 5 | Fuzzy MRR@25 | Fuzzy P95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Exact SKU | 16,159 | 100% | 100% | 100% | 100% | 1.0000 | < 0.01 ms |
| Examples from brief | 6 | 100% | 100% | 100% | 100% | 1.0000 | 3.96 ms |
| Synthetic reordered names | 435 | 99.77% | 99.54% | 99.77% | 99.77% | 0.9966 | 5.54 ms |
| Synthetic single-letter deletion | 415 | 0% | 93.01% | 93.25% | 93.25% | 0.9313 | 11.77 ms |

The typo corpus falls below 95% top-five recall. No approved held-out customer corpus has been supplied. The table does not establish relevance on Moroccan customer queries. Voice accuracy, screen-reader compatibility, accessibility conformance, remote deployment security and the usability time hypotheses remain unverified.

## Moroccan phrase follow-up

The automated suite now runs 12 tests, including a table of 12 phrasing variants and separate checks for uncertain quantities and alternatives. Cases cover compact `zidli`, leading `3afak`, Arabic-script product terms and numerals, French count words, multiplication shorthand, decimal sizes and unresolved lines. Four representative phrases passed through the live interpretation endpoint on both loopback ports 8002 and 8003. These are locally authored regression cases. Native-speaker and microphone validation remain open.

## Conversational ordering

The catalogue import ran before verification. The final Python suite passed 41 tests, and syntax checks passed for `web/app.js` and `web/conversation.js`. The search benchmark retained exact SKU top-1 accuracy of 100% across 16,159 active references.

The Chromium conversation and workstation suites passed. The Phase 6 and Phase 7 Chromium list regressions also passed, including deferred requests on desktop and mobile and a 100-reference review. The conversation and workstation suites cover independent drafts, owner isolation, mixed French and Darija text, manual quantity changes, format clarification, explicit pending-item disposition, 100-reference lists, stale revisions, duplicate submissions, archive and deletion, keyboard input, and desktop and mobile layouts. The conversation test injects a retrieval failure to verify that the composer preserves the unsent text. It also records and plays back a Chromium microphone fixture, exercises unavailable transcription, and uses a fixture transcript to verify editing and submission. These tests measure the workflow only. No live transcription or Moroccan speech accuracy was evaluated.

Run `node tests/conversation.browser.cjs` against the loopback server on port 8017, or set `EXPRESS_URL` to the running loopback address. Set `PLAYWRIGHT_MODULE` if Playwright is installed outside the workspace.
