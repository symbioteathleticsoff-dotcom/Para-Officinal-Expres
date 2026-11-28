# Commande par liste language QA

Executed on 25 November 2026 against the isolated 16,159-reference customer catalogue. The supplied natural-language JSONL is copied byte-for-byte to `tests/fixtures/natural-language.jsonl`. SHA-256 is `a282c2d111578662877f82b1ffa01d56dbbb578c09c58b70f12530ed5dfd11a0`. The fixture is evaluation data, and no expected descriptions or SKU mappings are sent to the app.

## Method

Chromium opened a fresh browser context and checked for an empty draft per case. It opened **Commande par liste**, pasted the input and clicked **Identifier les références**. The runner captured the interpretation response and rendered rows, candidates, selected options and quantities. It did not click the add button in each benchmark case. Automatic selection metrics use the proposed draft, and latency runs from the identification click to receipt of the response. Browser timing includes UI overhead and contention across four loopback processes.

The 320 development cases ran through the baseline UI before parser edits. The code was then frozen by checksum and the remaining 80 cases ran against the frozen build. Reserved rows were excluded from tuning and development scoring. The earlier specification attached in this conversation exposed some overlapping held-out examples, so the reserved result should not be described as an independent blind validation.

Full passes require exact SKU and quantity behavior for fully machine-readable cases, or a verifiable informational or identical-name ambiguity oracle. Compound oracles and descriptive constraints without a machine-verifiable equivalence remain partial or fail, even if some intended products are identified. Per-case JSONL contains the input, unmodified expected result, browser observation, grade, timing and diagnostic indicators. These are automated observations and categorized findings. They do not establish that every compound directive was manually adjudicated.

## Architecture

`order_language.py` handles Unicode and number words, segmentation, count scope, and intent classification. The catalogue layer resolves lexical candidates with normalization and strict numeric tokens. Bounded in-message edits apply only when their scope and quantity are recognized. The app renders pending or invalid lines separately from selectable lines, and customer confirmation is still required to add or submit a draft. The server masks recognizable Moroccan phone numbers before storing the current bulk input.

A contextual interpretation provider could address cross-line anaphora and conversational corrections. It would need to return source spans, candidate-independent intents, quantities and attribute constraints in a validated schema. Catalogue search and deterministic checks would remain authoritative. No remote provider or model was added. The supplied catalogue has names and SKUs without stock, pricing, packaging images or customer history.

## Reproduce

With the local catalogue imported, run the unit suite. For the browser suite, use four loopback app processes on separate ports for the 320-case development run so normal rate limits remain enabled. Install Playwright and Chromium in the testing environment or provide an existing installation via `PLAYWRIGHT_MODULE`.

```sh
mkdir -p output/language-qa
python3 -B -m unittest -v
node tests/language-ui.cjs development output/language-qa/dev-ui.jsonl http://127.0.0.1:8002 http://127.0.0.1:8003 http://127.0.0.1:8011 http://127.0.0.1:8012
PYTHONPATH=. python3 -B tests/language_qa.py development output/language-qa/dev-scored.jsonl --observations output/language-qa/dev-ui.jsonl
python3 -B tests/language_summary.py output/language-qa/dev-scored.jsonl
```

Run the same two commands with `held_out` only after freezing the runtime. The offline scorer can also run directly without `--observations`. Its `--minimum-pass` flag supplies an automated regression floor for a named split.

## Measured results

All 720 browser observations completed without a blocked case. Reserved cases were evaluated once on the frozen runtime.

| Group | Development baseline | Development after | Reserved after |
|---|---:|---:|---:|
| Darija | 18/80 (22.5%) | 64/80 (80.0%) | 4/20 (20.0%) |
| French–Darija | 17/80 (21.3%) | 42/80 (52.5%) | 6/20 (30.0%) |
| French | 18/80 (22.5%) | 53/80 (66.3%) | 4/20 (20.0%) |
| Advanced | 7/80 (8.8%) | 16/80 (20.0%) | 1/20 (5.0%) |
| Overall | 60/320 (18.8%) | 175/320 (54.7%) | 15/80 (18.8%) |

| Metric | Development baseline | Development after | Reserved after |
|---|---:|---:|---:|
| Partial / fail | 125 / 135 | 124 / 21 | 56 / 9 |
| Expected SKU present in candidates | 133/318 (41.8%) | 267/318 (84.0%) | 200/266 (75.2%) |
| Expected SKU and quantity recovered | 106/318 (33.3%) | 258/318 (81.1%) | 194/266 (72.9%) |
| Ambiguity detected in oracle-marked cases | 20/37 | 26/37 | 6/8 |
| Full pass on recognizable correction cases | 0/17 | 9/17 | 0/2 |
| Informational intent marked in eligible cases | 0/13 | 6/13 | 2/4 |
| Eligible no-order cases with an automatic selection | 2/13 | 0/13 | 0/4 |
| Unexpected auto-selected SKUs on plain exact-oracle cases | 7/103 | 0/218 | 0/40 |
| Wrong quantity associated with a selected expected SKU on those cases | 17/103 | 2/218 | 2/40 |
| Expected SKU absent from any candidate list | 185 | 51 | 66 |
| Row-count shortfall on plain exact-oracle cases | 11 | 2 | 0 |
| UI identification latency, median / P95 | 133 / 284 ms | 179 / 282 ms | 151 / 363 ms |

The SKU metric measures candidate recall, not selection accuracy. The quantity metric requires retrieval of the expected SKU and agreement with its requested quantity. Wrong-selection counts cover mechanically comparable plain cases only. Row-count shortfall is a lower bound and cannot detect two wrong segments replacing two missing ones. The pass rate is conservative because compound oracles still require review, but these results do not reach the proposed 95% release target.

### Long orders

| Case | Rows preserved | Quantities correct by input position | Requested units | Expected SKU in candidates | Preselected | UI latency |
|---|---:|---:|---:|---:|---:|---:|
| H096 | 20/20 | 20/20 | 128/128 | 19/20 | 19 | 476 ms |
| H097 | 50/50 | 50/50 | 344/344 | 46/50 | 40 | 689 ms |
| H098 | 100/100 | 100/100 | 690/690 | 77/100 | 67 | 754 ms |

Against the textual oracle in input order, the 126 preselected rows across these three cases matched the requested SKU and quantity. The remaining 44 rows require resolution. None of these benchmark drafts were submitted.

### Fixture discrepancies requiring review

H097 and H098 give conflicting SKU sequences in the textual `expected` and structured `expected_items` fields. They disagree on 19 of 50 and 69 of 100 positions respectively. For example, position 32 in both requests says **Sediplast perforé blanc 1m x10cm**. The textual oracle assigns SKU `0453`, which the export names **SEDIPLAST PERFORE 1M X 10 CM BLANC**. The structured oracle assigns `0312`, which the export names **MINOXIDIL 2% SOLUTION SPRAY LE CONDOR**. The table uses the textual oracle. Both supplied fields are preserved. Request owner review before versioning a corrected fixture.

Some exact oracles also have plausible competing catalogue entries. The export contains both `116001` **TEPE BAD COULEUR BLEU SOFT** and `115997` **TEPE BAD COULEUR BLEU FONCE SOFT**. Excluding Extra Soft does not exclude Bleu Foncé, so the app preserves the choice. This is a fixture review question and a clarification opportunity.

### Failure classes and remaining work

- **Counting and segmentation.** Baseline missed compound French and Darija numbers, localized digits, count columns and compact notation. The changes add compositional number vocabularies, protect numeric spans, and separate quantities from recognized volume, concentration and package notation. Nested lists, shared quantities and some compact forms still need clarification.
- **Context and corrections.** Recognized scope supports simple in-message cancellation, count correction, addition and removal, plus confirmed pair operations. Chained corrections and mixed arithmetic can still produce a wrong proposed quantity. H062 retained 10 instead of the final 12, and H063 proposed 3 rather than the net 5. The reserved cases D084 and M096 undercounted an anaphoric addition. This is the clearest remaining safety gap before a pilot.
- **Catalogue retrieval.** Explicit numeric attributes, French morphology and Darija aliases improve recall. Inferred package descriptions, partial brands, bare colours and missing antecedents remain weak. Catalogue ambiguity is kept where candidates survive, and unknown product lines remain available for editing.
- **Intent and information.** Recognized questions, conditions, alternatives and invalid quantities render as pending and cannot be selected from those rows. Intent recognition remains incomplete. No stock, prices, purchase history, or visual attributes were inferred.
- **Privacy and boundaries.** Recognizable Moroccan phone numbers are masked in newly saved bulk input. This is a narrow data-minimization rule, not a general personal-data classifier. Interpretation and draft updates remain local. No external integration or tool-executing language model was introduced.

The next independent quality gate needs a fresh blind corpus, reviewed fixture conflicts, and manual scoring of the compound directives. Native-speaker and voice validation remain open.
