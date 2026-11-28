# Phase 4 controlled API evaluation

## Completed locally

The server defaults to GPT-6.2 Sol in remote modes and sends `reasoning.effort=low`. Structured Responses API output contains language proposals only. Catalogue retrieval, quantity and SKU checks, cart operations and simulated confirmation remain local. The request contains numbered customer fragments and a schema, with no catalogue or cart data. Known Moroccan phone numbers are masked. Live evaluation uses the synthetic fixture.

The fixed 40-case set is `tests/fixtures/phase4-40.jsonl`, with ten cases from each language group. It uses selected canonical development expectations, including one information-only request and one duplicated-SKU ambiguity. It is a controlled regression set, not blind or call-center certified. The local run measured **35/40 quantity and intent passes** and **33/40 exact projected order passes**. These scores require full line coverage. Projected order scoring compares the local catalogue result and quantities, and never commits a benchmark order. Model outputs that fall back are reported separately and excluded from genuine model scores.

The Codex process has no OpenAI key. No genuine provider call, provider cost, remote model score or paid comparison was observed in this phase. Unit tests that use a fake response verify accounting and fallback only.

## Start the paid 40-case comparison

Run this from the terminal where the key was exported. If the server is occupying the prompt, press Control+C first. The first leg is Sol low, followed by Terra low and Luna low on the same cases. There are up to **120 first attempts** in the three-model comparison, plus bounded retries on HTTP 429. The runner prints progress per case and appends observations immediately. It stops on authentication or access errors.

```zsh
cd /Users/youssefmahir/Downloads/paraofficinal
export EXPRESS_OPENAI_MODEL=gpt-6.2-sol
export EXPRESS_OPENAI_REASONING_EFFORT=low
EXPRESS_INTERPRETATION_MODE=ai PYTHONPATH=. python3 -B tests/phase4_benchmark.py \
  --live --output "output/phase4/live-40-$(date +%Y%m%d-%H%M%S).jsonl"
```

Leave the key in the shell environment. The benchmark tool does not need the app server running. A restart with a new output filename reuses completed identical requests in this experiment namespace. Review actual costs and misses before enabling the medium follow-up. The runner supports `--sol-medium-from PATH` for at most ten genuine Sol-low misses and `--astra-from PATH` for at most five genuine advanced Sol-low misses. Astra is excluded from the first comparison.

## Accounting and limits

Attempts are stored in the same local SQLite database as drafts, under separate tables. A logical request ID associates throughput, cost and grades with an interpretation session. The dashboard groups by model and effort and shows the latest 50 attempts. Records include input, cached input, cache-write and output counts where the provider reports them, reasoning detail, request latency, retry attempt and estimated spend. Output pricing uses total output tokens once. Grading is available for benchmark sessions with an oracle; ordinary confirmation is not a correctness label. Cost per confirmed order divides current monthly attributed-workflow expenditure by distinct linked simulated orders, with a session attributed only to its first confirmed order.

Standard short-context prices were checked on 26 November 2026. Cache writes use the published 30-minute rates when separately reported. When cache-write details are absent, the estimate prices the remainder at the ordinary input rate. The internal calculation is an estimate, not reconciliation to an invoice. [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol), [Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra)

| Environment variable | Default |
|---|---:|
| `EXPRESS_AI_DAILY_USD` | 5 |
| `EXPRESS_AI_MONTHLY_USD` | 25 |
| `EXPRESS_AI_REQUESTS_PER_MINUTE` | 12 |
| `EXPRESS_AI_MAX_REQUEST_BYTES` | 24000 |
| `EXPRESS_AI_MAX_OUTPUT_TOKENS` | 4000 |

Daily and monthly accounting use UTC and apply across processes sharing this database. Before sending, the ledger reserves a conservative estimate using UTF-8 payload size, schema overhead and the configured output cap. Unknown-cost attempts retain their reservations. Duplicate in-flight requests are blocked and accepted results are reused within their scope. The client retries only HTTP 429, once, inside the overall request budget. It does not automatically resend a request after a timeout or a lost response. The local engine remains available when an API call is blocked or fails. These are app-level controls, separate from provider-side spending limits.

To open the internal dashboard after the run, restart the local app with:

```zsh
EXPRESS_AI_USAGE_DASHBOARD=1 EXPRESS_INTERPRETATION_MODE=hybrid python3 -B server.py --port 8004
```

Then visit [Usage et coûts IA](http://127.0.0.1:8004/internal/ai-usage). It is an opt-in, loopback-only page for this local prototype, without production-grade administrator authentication. It displays no credentials, customer text or workspace tokens. Keep production systems disconnected.
