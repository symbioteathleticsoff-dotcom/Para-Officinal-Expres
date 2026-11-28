# Phase 3 retrieval and AI interpretation

For current pricing, reasoning effort and limits, use the [Phase 4 setup](LANGUAGE_PHASE4.md).

## Checkpoint and setup

The Phase 2 source checkpoint is `output/phase3/phase2-source.tar.gz`. Its SHA-256 is `f41d675ef32847de3eba3b67c86f70cc0cd66ea806bf74fb0be0c3ef9695f7cb`. It contains the source, fixtures and tests before Phase 3 changes, and excludes Git metadata, local database, environment secrets and generated outputs. Extract it to an empty directory and import the supplied CSV to reproduce the prior code.

The existing server still starts without credentials. To run an explicitly authorized provider experiment, configure an OpenAI API project and a model that supports Responses API Structured Outputs. Set the key in the environment of the server process, never a tracked file or a browser setting. The environment is read at startup.

| Variable | Purpose |
|---|---|
| `EXPRESS_INTERPRETATION_MODE` | `deterministic` by default, `ai` for remote proposals, or `hybrid` for requests with unresolved or contextual local output |
| `OPENAI_API_KEY` | Server-side API project key |
| `EXPRESS_OPENAI_MODEL` | Defaults to `gpt-6.2-sol`. Override with a model ID that supports Structured Outputs. |
| `EXPRESS_AI_INPUT_USD_PER_MILLION` | Optional current input token rate |
| `EXPRESS_AI_OUTPUT_USD_PER_MILLION` | Optional current output token rate |

The Responses API request uses a strict JSON schema and `store: false`. This parameter is not a blanket retention guarantee. Only numbered, phone-masked request fragments are sent. No catalogue, internal accounts or cart state are included. Use synthetic or approved redacted inputs in evaluation. The implementation uses a 10-second retry budget, at most one retry for transient failures, and structured validation after the response. Response usage, provider latency and optionally the estimated uncached token cost are recorded in the interpretation response. Set both rates to calculate an estimate, and use provider billing for actual cost. [OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [API pricing](https://platform.openai.com/pricing/)

## Architecture and validation

The optional provider proposes product descriptions and operations by source fragment. It supplies no SKU to the cart. The server checks complete fragment coverage, fields, quantity bounds and backward references. Edits go through the existing state executor with stable mention IDs. Catalogue search independently resolves candidates, retaining explicit numeric product attributes from the original fragment. Provider attributes are provisional. Every remote proposal needs manual SKU selection, and a disagreement with a known local SKU/quantity blocks the remote result for clarification. Invalid, incomplete or failed responses retain the deterministic result. Requests above 30 fragments use the local engine for the complete request. Hybrid routing bases the decision on line coverage, pending or recovered rows, quantity completeness and edits.

There are no configured provider credentials. No live API request ran. AI-only and remote hybrid accuracy, token usage, cost, provider latency and observed API failure rate are unmeasured. Local tests that replace the transport exercise validation, disagreement and failure recovery. They are not provider benchmarks.

## Retrieval experiment

The baseline was the Phase 2 run over the 320 development cases using the versioned oracle. The local pipeline retains exact identifiers, token intersection and bounded fuzzy search. Phase 3 fixes several number and unit normalization errors, uses a conditional second pass to remove limited non-product spans, and evaluated character similarity for one unknown alphabetic term within exact anchors. Recovered candidates are marked for manual review. Unverified attributes such as product images, colors and product packaging are not inferred from suggestions.

| Development metric | Phase 2 | Phase 3 strict only | Phase 3 with recovery |
|---|---:|---:|---:|
| Full-case passes | 177/320 | 180/320 | 181/320 |
| Expected SKU present | 267/318 | 270/318 | 276/318 |
| Expected SKU and quantity recovered | 260/318 | 263/318 | 269/318 |
| Ambiguity cases detected | 26/37 | 26/37 | 26/37 |
| Comparable wrong SKU / quantity preselection | 0 / 0 | 0 / 0 | 0 / 0 |

Phase 3 per-language passes were 66/80 Darija, 43/80 mixed, 54/80 French, and 18/80 advanced. The full candidate recall improvement was nine SKUs, six from query repair. Character recovery returned no extra candidates in this replay. Known remaining misses include referring to earlier formats, requests with numbers after the product name, descriptive catalogue mismatches and uncertain fixture expectations. No fresh blind score exists.

The review queue in `output/phase3/review-queue.jsonl` contains 155 cases. It combines the 127 pending semantic fixtures with development retrieval misses, deduplicated by case ID. It records the original request, typed oracle, current candidate list where measured, missing SKUs, triage category and proposed reviewer action. Of the 47 development cases with a missing SKU in Phase 2, 38 still have one. The queue preserves the structured/textual fixture disagreements. Its triage labels are prompts for review. They do not establish human approval or mark the remaining fixtures invalid.

## Enrichment sample

A deterministic six-category sample selected 120 entries, with 118 unique SKU/name combinations. The tool caches by SKU, extraction version and original-name SHA-256 and commits each batch so a rerun can resume. Source names, extracted numeric roles and human review events are retained separately from the imported catalogue. The rerun added zero new records and reused all 120 sample entries. At least one recognized numeric role was present in 105 of the 118 unique records. All remain proposed. A reviewer can mark a specific source hash with `python3 -B enrichment_sample.py --review SKU SOURCE_HASH approved REVIEWER`; the record is append-only.

The sample cache was not used to alter search results. The measured uplift is from normalization and fallback retrieval, so enrichment-specific recall remains unmeasured. Local extraction made no paid request. An AI enrichment run needs a separately approved, representative token sample before extrapolation: multiply average input and output tokens at the chosen rates by 16,159 references, then include retries and review effort. No full-catalogue AI batch ran.

## Local latency and large orders

Warm median across five runs using prefixes of the known 100-reference natural-language case. Segmentation is timed separately. End-to-end includes parsing, retrieval and assembly.

| Lines | Segmentation | Retrieval | End-to-end | Units preserved |
|---:|---:|---:|---:|---:|
| 1 | 0.02 ms | 1.57 ms | 1.65 ms | 1 |
| 5 | 0.10 ms | 16.21 ms | 16.76 ms | 23 |
| 10 | 0.18 ms | 26.42 ms | 27.64 ms | 65 |
| 20 | 0.35 ms | 62.48 ms | 65.08 ms | 128 |
| 50 | 0.85 ms | 174.11 ms | 178.90 ms | 344 |
| 100 | 1.80 ms | 364.66 ms | 374.37 ms | 690 |

The 320-case local median/P95 was 2.53/7.33 ms. For a repeatable comparison, run the following locally. For a provider comparison after configuring one of the remote modes and authorizing costs, add `--configured-provider`; the scored observations include route, fallbacks and usage.

```sh
python3 -B -m unittest -v
PYTHONPATH=. python3 -B tests/language_qa.py development output/phase3/after.jsonl --oracle tests/fixtures/natural-language-oracle-v2.jsonl
PYTHONPATH=. python3 -B tests/phase3_latency.py
python3 -B enrichment_sample.py
```

Release remains gated on independent data, fixture review, improved catalogue recall, and a real provider comparison. The application remains isolated and can only create simulated orders.
